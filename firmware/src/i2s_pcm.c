/* SPDX-License-Identifier: BSD-3-Clause */
#include "i2s_pcm.h"
#include "aic3206.h"
#include "audio_i2s_64slot.pio.h"
#include "hardware/clocks.h"
#include "hardware/dma.h"
#include "hardware/irq.h"
#include "hardware/sync.h"
#include "pico/stdlib.h"
#include <string.h>
#include <stddef.h>
static i2s_pcm_stream *volatile active;
_Static_assert(PCM_BLOCK_WORDS*sizeof(uint32_t)==8192,"DMA ring/block size mismatch");
_Static_assert(offsetof(i2s_pcm_stream,tx)%8192==0,"DMA ring start must be8KiB aligned");
static uint32_t mask(const i2s_pcm_stream *s){return (1u<<s->dma[0])|(1u<<s->dma[1]);}
static bool stalled(const i2s_pcm_stream *s){return (s->pio->fdebug&(1u<<(PIO_FDEBUG_TXSTALL_LSB+s->sm)))!=0;}
static void latch_fault(i2s_pcm_stream *s) {
    pio_sm_set_enabled(s->pio,s->sm,false);s->fault=true;
    dma_channel_set_irq1_enabled(s->dma[0],false);dma_channel_set_irq1_enabled(s->dma[1],false);
}
static void dma_handler(void) {
    i2s_pcm_stream *s=active;if(!s||!s->running)return;
    uint32_t pending=dma_hw->ints1&mask(s);if(!pending)return;
    dma_hw->ints1=pending;
    if(pending==mask(s)||stalled(s)){latch_fault(s);return;}
    unsigned i=(pending&(1u<<s->dma[0]))?0:1;
    /* Non-triggering CTRL alias: inhibit a chain retrigger while copying. */
    hw_clear_bits(&dma_hw->ch[s->dma[i]].al1_ctrl,DMA_CH0_CTRL_TRIG_EN_BITS);
    if(!dma_channel_is_busy(s->dma[1-i])){latch_fault(s);return;}
    unsigned valid;
    if(!pcm_queue_pop(s->queue,s->tx[i],&valid))s->zero_blocks++;
    /* The other channel owns its separate buffer during this copy. */
    if(!dma_channel_is_busy(s->dma[1-i])||stalled(s)){latch_fault(s);return;}
    dma_channel_set_read_addr(s->dma[i],s->tx[i],false);
    dma_channel_set_trans_count(s->dma[i],PCM_BLOCK_WORDS,false);
    hw_set_bits(&dma_hw->ch[s->dma[i]].al1_ctrl,DMA_CH0_CTRL_TRIG_EN_BITS);
    s->completed_blocks++;
}
bool i2s_pcm_start(i2s_pcm_stream *s,pcm_queue *q,PIO pio,unsigned sm,unsigned data,unsigned bclk,uint32_t fs) {
    aic_clock_plan plan;
    if(!s||!q||active||s->running||sm>=4||data>29||bclk>28||data==bclk||data==bclk+1||!aic3206_plan(fs,&plan))return false;
    uint32_t sys=clock_get_hz(clk_sys),div=(sys+fs/2)/fs;
    if(div<256||div>0xffffff)return false;
    int32_t ppm=(int32_t)(((int64_t)sys-(int64_t)fs*div)*1000000/((int64_t)fs*div));
    if(ppm < -70||ppm>70||pio_sm_is_claimed(pio,sm)||!pio_can_add_program(pio,&audio_i2s_64slot_program))return false;
    int a=dma_claim_unused_channel(false);if(a<0)return false;
    int b=dma_claim_unused_channel(false);if(b<0){dma_channel_unclaim(a);return false;}
    memset(s,0,sizeof(*s));s->pio=pio;s->sm=sm;s->data_pin=data;s->bclk=bclk;s->queue=q;s->dma[0]=a;s->dma[1]=b;s->nominal_error_ppm=ppm;
    s->offset=pio_add_program(pio,&audio_i2s_64slot_program);pio_sm_claim(pio,sm);
    pio_sm_config c=audio_i2s_64slot_program_get_default_config(s->offset);
    sm_config_set_out_pins(&c,data,1);sm_config_set_sideset_pins(&c,bclk);sm_config_set_out_shift(&c,false,true,32);
    sm_config_set_fifo_join(&c,PIO_FIFO_JOIN_TX);sm_config_set_clkdiv_int_frac8(&c,div>>8,div&255);pio_sm_init(pio,sm,s->offset,&c);
    pio_gpio_init(pio,data);pio_gpio_init(pio,bclk);pio_gpio_init(pio,bclk+1);
    uint32_t pins=(1u<<data)|(3u<<bclk);pio_sm_set_pins_with_mask(pio,sm,0,pins);pio_sm_set_pindirs_with_mask(pio,sm,pins,pins);
    pio_sm_put(pio,sm,62);pio_sm_exec(pio,sm,pio_encode_pull(false,true));pio_sm_exec(pio,sm,pio_encode_mov(pio_y,pio_osr));
    pio_sm_exec(pio,sm,pio_encode_mov(pio_osr,pio_null));
    for(unsigned i=0;i<8;i++)pio_sm_put(pio,sm,0);
    pio_sm_exec(pio,sm,pio_encode_jmp(s->offset+audio_i2s_64slot_offset_entry_point));
    pio->fdebug=1u<<(PIO_FDEBUG_TXSTALL_LSB+sm);
    for(unsigned i=0;i<2;i++) {
        unsigned valid;if(!pcm_queue_pop(q,s->tx[i],&valid))s->zero_blocks++;
        dma_channel_config dc=dma_channel_get_default_config(s->dma[i]);
        channel_config_set_transfer_data_size(&dc,DMA_SIZE_32);channel_config_set_read_increment(&dc,true);channel_config_set_write_increment(&dc,false);
        channel_config_set_ring(&dc,false,13);
        channel_config_set_dreq(&dc,pio_get_dreq(pio,sm,true));channel_config_set_chain_to(&dc,s->dma[1-i]);
        dma_channel_configure(s->dma[i],&dc,&pio->txf[sm],s->tx[i],PCM_BLOCK_WORDS,false);
    }
    dma_hw->ints1=mask(s);active=s;s->running=true;
    irq_add_shared_handler(DMA_IRQ_1,dma_handler,PICO_SHARED_IRQ_HANDLER_DEFAULT_ORDER_PRIORITY);
    dma_channel_set_irq1_enabled(a,true);dma_channel_set_irq1_enabled(b,true);irq_set_enabled(DMA_IRQ_1,true);
    dma_start_channel_mask(1u<<a);pio_sm_set_enabled(pio,sm,true);return true;
}
void i2s_pcm_stop(i2s_pcm_stream *s) {
    if(!s||!s->running)return;
    uint32_t state=save_and_disable_interrupts();
    dma_channel_set_irq1_enabled(s->dma[0],false);dma_channel_set_irq1_enabled(s->dma[1],false);
    pio_sm_set_enabled(s->pio,s->sm,false);
    for(unsigned i=0;i<2;i++)hw_clear_bits(&dma_hw->ch[s->dma[i]].al1_ctrl,DMA_CH0_CTRL_TRIG_EN_BITS);
    for(unsigned i=0;i<2;i++)dma_channel_abort(s->dma[i]);
    dma_hw->ints1=mask(s);active=NULL;s->running=false;
    irq_remove_handler(DMA_IRQ_1,dma_handler);
    for(unsigned i=0;i<2;i++)dma_channel_unclaim(s->dma[i]);
    pio_sm_clear_fifos(s->pio,s->sm);pio_sm_unclaim(s->pio,s->sm);pio_remove_program(s->pio,&audio_i2s_64slot_program,s->offset);
    unsigned pins[]={s->data_pin,s->bclk,s->bclk+1};
    for(unsigned i=0;i<3;i++){gpio_init(pins[i]);gpio_put(pins[i],false);gpio_set_dir(pins[i],GPIO_OUT);}
    restore_interrupts(state);
}
