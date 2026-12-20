/* SPDX-License-Identifier: BSD-3-Clause
 * Source: TI SLAA463B pp10-13,52-53,68-77,86-88,96-110,122-126,138.
 * GPIO and I2C are injected so the same register sequence is checked on host
 * and compiled for RP2354A. Hardware/audio performance remains unmeasured.
 */
#include "aic3206.h"
#include <stddef.h>
#include <string.h>

bool aic3206_plan(uint32_t fs, aic_clock_plan *out) {
    if (!out) return false;
    /* Integer PLL, D=0; AVDD>=1.65 V, low PLL range. 128fs avoids the
     * 512 kHz boundary of 64fs at 8 kHz, even with clock tolerance.
     * PRB_P8, RC=8, PTM_P2, CM=0.75 V. */
    aic_clock_plan p={.sample_hz=fs,.p=1,.ndac=8,.mdac=4,.r=1};
    switch (fs) {
    case 8000:  p.r=2; p.j=48; p.dosr=384; break;
    case 11025: p.r=2; p.j=32; p.dosr=256; break;
    case 12000: p.r=2; p.j=32; p.dosr=256; break;
    case 16000: p.j=48; p.dosr=192; break;
    case 22050: p.j=32; p.dosr=128; break;
    case 24000: p.j=32; p.dosr=128; break;
    case 32000: p.j=24; p.dosr=96; break;
    case 44100: p.j=16; p.dosr=64; break;
    case 48000: p.j=16; p.dosr=64; break;
    default: return false;
    }
    p.bclk_hz=fs*AIC3206_BCLK_PER_FRAME;
    p.pll_hz=p.bclk_hz*p.r*p.j/p.p;
    *out=p;return true;
}

static aic_result fault(aic3206 *d, aic_result error) {
    d->hal.reset_release(d->hal.ctx,false);
    d->state=AIC_FAULT;d->page=-1;d->last_error=error;
    return error;
}
static aic_result page(aic3206 *d,uint8_t p) {
    if (d->page==p) return AIC_OK;
    if (!d->hal.write(d->hal.ctx,0,p)) return fault(d,AIC_IO);
    d->page=p;return AIC_OK;
}
static aic_result wr(aic3206 *d,uint8_t p,uint8_t r,uint8_t v) {
    aic_result e=page(d,p);if(e!=AIC_OK)return e;
    if (!d->hal.write(d->hal.ctx,r,v)) return fault(d,AIC_IO);
    return AIC_OK;
}
static aic_result poll(aic3206 *d,uint8_t p,uint8_t r,uint8_t mask,
                       uint8_t want,uint32_t limit_ms) {
    aic_result e=page(d,p);if(e!=AIC_OK)return e;
    uint32_t start=d->hal.now_ms(d->hal.ctx);
    for(;;) {
        uint8_t v=0;
        if(!d->hal.read(d->hal.ctx,r,&v))return fault(d,AIC_IO);
        if((v&mask)==want)return AIC_OK;
        if((uint32_t)(d->hal.now_ms(d->hal.ctx)-start)>=limit_ms)return fault(d,AIC_TIMEOUT);
        d->hal.sleep_ms(d->hal.ctx,1);
    }
}
#define TRY(expr) do { aic_result e=(expr);if(e!=AIC_OK)return e; } while(0)

aic_result aic3206_bind(aic3206 *d,const aic_hal *h) {
    if(!d||!h||!h->write||!h->read||!h->sleep_ms||!h->reset_release||!h->now_ms)return AIC_ARGUMENT;
    memset(d,0,sizeof(*d));d->hal=*h;d->page=-1;
    h->reset_release(h->ctx,false);return AIC_OK;
}

aic_result aic3206_start(aic3206 *d,uint32_t fs) {
    if(!d||!d->hal.write)return AIC_ARGUMENT;
    aic_clock_plan plan;
    if(!aic3206_plan(fs,&plan))return AIC_ARGUMENT;
    if(d->state!=AIC_OFF)return AIC_STATE;
    d->clock=plan;d->state=AIC_STARTING;d->last_error=AIC_OK;d->page=-1;
    d->hal.reset_release(d->hal.ctx,false);d->hal.sleep_ms(d->hal.ctx,2);
    d->hal.reset_release(d->hal.ctx,true);d->hal.sleep_ms(d->hal.ctx,2);
    TRY(wr(d,0,1,1));d->page=-1;d->hal.sleep_ms(d->hal.ctx,2);
    TRY(wr(d,0,64,0x0c)); /* digital mute stays set through calibration */
    TRY(wr(d,0,65,0xc4));TRY(wr(d,0,66,0xc4)); /* -30 dB */
    TRY(wr(d,1,1,0x08)); /* external AVDD; CP still off */
    TRY(wr(d,1,2,0x00)); /* analog master on */
    TRY(wr(d,1,123,0x07)); /* force REF, fast charge setting 120 ms */
    TRY(wr(d,1,10,0x40)); /* common mode 0.75 V */
    TRY(wr(d,1,3,0x24));TRY(wr(d,1,4,0x24)); /* PTM_P2, normal performance */
    /* Conservative settle allowance for selected nominal 10u REF. Must be
     * confirmed on the board; timing alone cannot measure analog settling. */
    d->hal.sleep_ms(d->hal.ctx,1500);
    TRY(wr(d,0,27,0)); /* 16-bit I2S, both clocks inputs */
    TRY(wr(d,0,28,0)); /* native one-bit I2S delay, no EXTRA offset */
    TRY(wr(d,0,29,0x04)); /* input clock buffers run while DAC powered down */
    TRY(wr(d,0,4,0x07)); /* BCLK -> PLL; PLL -> CODEC_CLKIN; low PLL range */
    TRY(wr(d,0,5,(uint8_t)(0x10|plan.r))); /* P=1, PLL off */
    TRY(wr(d,0,6,plan.j));
    TRY(wr(d,0,7,0));TRY(wr(d,0,8,0)); /* D=0, MSB then LSB */
    TRY(wr(d,0,13,(uint8_t)(plan.dosr>>8)));
    TRY(wr(d,0,14,(uint8_t)plan.dosr));
    TRY(wr(d,0,60,8)); /* PRB_P8: filter B, stereo, RC=8; DRC stays off */
    TRY(wr(d,0,5,(uint8_t)(0x90|plan.r)));
    d->hal.sleep_ms(d->hal.ctx,20); /* TI typical PLL acquisition is 10 ms */
    TRY(wr(d,0,11,(uint8_t)(0x80|plan.ndac)));
    TRY(wr(d,0,12,(uint8_t)(0x80|plan.mdac)));
    TRY(wr(d,1,124,0x04)); /* full CP sizing, 8 MHz/(4*4)=500 kHz nominal */
    TRY(wr(d,1,1,0x0a)); /* power up charge pump */
    TRY(wr(d,1,125,0x12)); /* ground centered; calibrate selected routes */
    TRY(wr(d,1,11,0x11)); /* preserve reserved D4; shut HP down on overcurrent */
    TRY(wr(d,1,12,0x08));TRY(wr(d,1,13,0x08)); /* LDAC->L, RDAC->R */
    TRY(wr(d,1,16,0));TRY(wr(d,1,17,0)); /* 0 dB HP, unmute BEFORE powerup */
    TRY(wr(d,0,63,0xd5)); /* stereo DAC up, 2-frame digital soft-step */
    TRY(poll(d,0,37,0x88,0x88,200));
    TRY(wr(d,1,9,0x30)); /* HPL and HPR power up, other outputs off */
    /* P1/R2 D2 is multiplexed. Check BOTH channel completions. */
    TRY(wr(d,1,10,0x44));TRY(poll(d,1,2,0x04,0x04,1000));
    TRY(wr(d,1,10,0x40));TRY(poll(d,1,2,0x04,0x04,1000));
    TRY(poll(d,0,37,0x22,0x22,200));
    d->state=AIC_READY_MUTED;return AIC_OK;
}

aic_result aic3206_volume(aic3206 *d,int half_db) {
    if(!d||!d->hal.write||half_db < -127||half_db>0)return AIC_ARGUMENT;
    if(d->state!=AIC_READY_MUTED&&d->state!=AIC_PLAYING)return AIC_STATE;
    TRY(wr(d,0,65,(uint8_t)half_db));TRY(wr(d,0,66,(uint8_t)half_db));
    TRY(poll(d,0,38,0x11,0x11,100));
    return AIC_OK;
}
aic_result aic3206_mute(aic3206 *d,bool mute) {
    if(!d||!d->hal.write)return AIC_ARGUMENT;
    if(d->state!=AIC_READY_MUTED&&d->state!=AIC_PLAYING)return AIC_STATE;
    TRY(wr(d,0,64,mute?0x0c:0));
    /* At 8 kHz, 127 half-dB steps * 2 frames <32 ms. Confirm mute
     * behavior/timing on hardware; host must also feed zero PCM on stop. */
    if(mute)d->hal.sleep_ms(d->hal.ctx,40);
    d->state=mute?AIC_READY_MUTED:AIC_PLAYING;return AIC_OK;
}
aic_result aic3206_stop(aic3206 *d) {
    if(!d||!d->hal.write)return AIC_ARGUMENT;
    if(d->state==AIC_OFF)return AIC_OK;
    if(d->state!=AIC_READY_MUTED&&d->state!=AIC_PLAYING)return AIC_STATE;
    TRY(aic3206_mute(d,true));
    TRY(wr(d,1,9,0));TRY(poll(d,0,37,0x22,0,1000)); /* HP off, clocks still live */
    TRY(wr(d,0,63,0x15));TRY(poll(d,0,37,0x88,0,200)); /* DAC off */
    TRY(wr(d,0,12,d->clock.mdac)); /* children before parent */
    TRY(wr(d,0,11,d->clock.ndac));
    TRY(wr(d,0,5,(uint8_t)(0x10|d->clock.r))); /* PLL off last in clock tree */
    TRY(wr(d,1,125,0));TRY(wr(d,1,1,0x08)); /* CP off after HP */
    TRY(wr(d,1,123,0));TRY(wr(d,1,2,0x08));
    d->hal.reset_release(d->hal.ctx,false);d->page=-1;d->state=AIC_OFF;
    return AIC_OK;
}
void aic3206_abort(aic3206 *d) {
    if(!d||!d->hal.reset_release)return;
    d->hal.reset_release(d->hal.ctx,false);d->page=-1;
    d->state=AIC_OFF;d->last_error=AIC_OK;
}
