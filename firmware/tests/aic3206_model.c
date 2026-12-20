/* SPDX-License-Identifier: BSD-3-Clause
 * Register/sequence model. Does NOT simulate analog behavior or PLL lock.
 */
#include "aic3206.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

typedef struct {
    uint8_t reg[2][128],page;
    unsigned io,fail_at,cal_reads[2],all_cal_reads[2],unmutes,reset_assertions;
    unsigned pll_started_ms;
    unsigned read_latency_ms;
    uint32_t ms;
    bool released,failed,cal_observed[2],stall_left,stall_right,stall_dac_down;
} model;
static void reset(void *ctx,bool release) {
    model *m=ctx;m->released=release;
    if(!release) {
        m->reset_assertions++;memset(m->reg,0,sizeof m->reg);m->page=0;
        m->reg[0][64]=0x0c;
    }
}
static bool io_ok(model *m) {
    assert(m->released);assert(!m->failed);
    m->io++;
    if(m->fail_at&&m->io==m->fail_at){m->failed=true;return false;}
    return true;
}
static bool write_reg(void *ctx,uint8_t r,uint8_t v) {
    model *m=ctx;if(!io_ok(m))return false;
    assert(r<128);
    if(!r){assert(v<2);m->page=v;return true;}
    uint8_t p=m->page;
    if(p==0&&r==1&&v==1) {
        memset(m->reg,0,sizeof m->reg);m->reg[0][64]=0x0c;m->page=0;return true;
    }
    if(p==0&&r==5) {
        if(v&0x80) {
            assert((m->reg[0][29]&0x04)!=0); /* BCLK buffers alive before DAC */
            assert(m->reg[0][4]==0x07);assert(m->reg[0][7]==0&&m->reg[0][8]==0);
            m->pll_started_ms=m->ms;
        } else if(m->reg[0][5]&0x80) {
            assert(!(m->reg[0][11]&0x80));assert(!(m->reg[0][12]&0x80));
            assert(!(m->reg[0][63]&0xc0));assert(!(m->reg[1][9]&0x30));
        }
    }
    if(p==0&&r==11&&(v&0x80)) {
        assert(m->reg[0][5]&0x80);assert(m->ms-m->pll_started_ms>=20);
    }
    if(p==0&&r==12&&!(v&0x80))assert(!(m->reg[0][63]&0xc0));
    if(p==0&&r==11&&!(v&0x80))assert(!(m->reg[0][12]&0x80));
    if(p==1&&r==9&&(v&0x30)) {
        assert(m->reg[1][1]==0x0a);assert((m->reg[1][125]&0x13)==0x12);
        assert(m->reg[1][12]==8&&m->reg[1][13]==8);
        assert(m->reg[1][16]==0&&m->reg[1][17]==0);
        assert(m->reg[1][11]==0x11);assert((m->reg[1][10]&0x40)!=0);
        assert((m->reg[0][64]&0x0c)==0x0c);assert((m->reg[0][63]&0xc0)==0xc0);
        assert(m->ms>=1500);m->cal_reads[0]=m->cal_reads[1]=0;
    }
    if(p==0&&r==64&&!(v&0x0c)) {
        assert(m->cal_observed[0]&&m->cal_observed[1]);
        assert((m->reg[1][9]&0x30)==0x30);m->unmutes++;
    }
    if(p==1&&r==1&&!(v&2))assert(!(m->reg[1][9]&0x30));
    m->reg[p][r]=v;return true;
}
static bool read_reg(void *ctx,uint8_t r,uint8_t *v) {
    model *m=ctx;if(!io_ok(m))return false;
    m->ms+=m->read_latency_ms;
    if(m->page==0&&r==37) {
        *v=(m->reg[0][63]&0x80?0x80:0)|(m->reg[0][63]&0x40?8:0)|
           (m->reg[1][9]&0x20?0x20:0)|(m->reg[1][9]&0x10?2:0);
        if(m->stall_dac_down&&!(m->reg[0][63]&0xc0))*v|=0x88;
    } else if(m->page==1&&r==2) {
        unsigned ch=(m->reg[1][10]&4)?0:1;
        m->cal_reads[ch]++;m->all_cal_reads[ch]++;
        bool stall=ch==0?m->stall_left:m->stall_right;
        bool done=!stall&&m->cal_reads[ch]>=(ch==0?3u:5u);
        *v=done?4:0;if(done)m->cal_observed[ch]=true;
    } else if(m->page==0&&r==38) *v=0x11;
    else *v=m->reg[m->page][r];
    return true;
}
static void sleep_ms(void *ctx,uint32_t ms){((model*)ctx)->ms+=ms;}
static uint32_t now_ms(void *ctx){return ((model*)ctx)->ms;}
static void bind(aic3206 *d,model *m) {
    aic_hal h={m,write_reg,read_reg,sleep_ms,reset,now_ms};
    assert(aic3206_bind(d,&h)==AIC_OK);
}
static aic_result cycle(aic3206 *d) {
    aic_result e=aic3206_start(d,44100);if(e)return e;
    assert(d->state==AIC_READY_MUTED);
    e=aic3206_volume(d,-40);if(e)return e;
    e=aic3206_mute(d,false);if(e)return e;
    e=aic3206_mute(d,true);if(e)return e;
    e=aic3206_mute(d,false);if(e)return e;
    return aic3206_stop(d);
}
int main(void) {
    assert(AIC3206_I2C_ADDRESS==0x18);
    const uint32_t rates[]={8000,11025,12000,16000,22050,24000,32000,44100,48000};
    for(unsigned i=0;i<sizeof rates/sizeof rates[0];i++) {
        aic_clock_plan p;
        assert(aic3206_plan(rates[i],&p));
        assert(p.p==1&&p.r>=1&&p.r<=4&&p.j>=1&&p.j<=63);
        assert(p.bclk_hz>=512000&&p.bclk_hz<=20000000);
        assert(p.pll_hz>=80000000&&p.pll_hz<=118000000);
        assert(p.pll_hz/p.ndac<=55296000);
        assert(p.pll_hz==(uint32_t)p.ndac*p.mdac*p.dosr*p.sample_hz);
        assert(p.dosr%4==0&&p.dosr*p.sample_hz>2800000&&p.dosr*p.sample_hz<6200000);
        assert((uint32_t)p.mdac*p.dosr>=32u*8u); /* PRB_P8 RC=8 */
        /* +/-100 ppm leaves the nominal clocks inside all selected limits. */
        assert((uint64_t)p.bclk_hz*9999>=512000ull*10000);
        assert((uint64_t)p.pll_hz*10001<=118000000ull*10000);
        model m={0};aic3206 d;bind(&d,&m);
        assert(aic3206_start(&d,rates[i])==AIC_OK);assert(m.unmutes==0);
        assert(m.all_cal_reads[0]==3&&m.all_cal_reads[1]==5);
        assert(aic3206_stop(&d)==AIC_OK);assert(!m.released);
        printf("{\"kind\":\"clock\",\"fs\":%u,\"bclk\":%u,\"pll\":%u,\"p\":%u,\"r\":%u,\"j\":%u,\"ndac\":%u,\"mdac\":%u,\"dosr\":%u}\n",
          p.sample_hz,p.bclk_hz,p.pll_hz,p.p,p.r,p.j,p.ndac,p.mdac,p.dosr);
    }
    aic_clock_plan p;
    assert(!aic3206_plan(0,&p)&&!aic3206_plan(96000,&p)&&!aic3206_plan(48000,NULL));
    model normal={0};aic3206 d;bind(&d,&normal);
    assert(aic3206_volume(&d,0)==AIC_STATE);
    assert(cycle(&d)==AIC_OK);assert(d.state==AIC_OFF&&!normal.released);
    assert(normal.unmutes==2);unsigned operations=normal.io;
    for(unsigned n=1;n<=operations;n++) {
        model m={.fail_at=n};bind(&d,&m);
        assert(cycle(&d)==AIC_IO);assert(d.state==AIC_FAULT);
        assert(d.last_error==AIC_IO&&!m.released&&m.failed&&m.io==n);
        assert(aic3206_mute(&d,false)==AIC_STATE);
        aic3206_abort(&d);assert(d.state==AIC_OFF);
    }
    for(unsigned ch=0;ch<2;ch++) {
        model m={.stall_left=ch==0,.stall_right=ch==1};bind(&d,&m);
        assert(aic3206_start(&d,48000)==AIC_TIMEOUT);
        assert(d.state==AIC_FAULT&&!m.released&&m.unmutes==0&&m.ms<3000);
    }
    model slow={.stall_left=true,.read_latency_ms=3};bind(&d,&slow);
    assert(aic3206_start(&d,48000)==AIC_TIMEOUT);
    assert(slow.all_cal_reads[0]<260&&slow.ms<3000&&!slow.released);
    model m={0};bind(&d,&m);assert(aic3206_start(&d,48000)==AIC_OK);
    unsigned before=m.io;
    assert(aic3206_volume(&d,1)==AIC_ARGUMENT);
    assert(aic3206_volume(&d,-128)==AIC_ARGUMENT);
    assert(aic3206_start(&d,48000)==AIC_STATE);assert(m.io==before);
    assert(aic3206_volume(&d,-127)==AIC_OK);
    assert(aic3206_volume(&d,0)==AIC_OK);
    m.stall_dac_down=true;assert(aic3206_stop(&d)==AIC_TIMEOUT);
    assert(d.state==AIC_FAULT&&!m.released);
    printf("{\"kind\":\"summary\",\"status\":\"PASS\",\"rates\":9,\"injected_io_failures\":%u,\"independent_calibration_timeouts\":2,\"slow_io_deadline\":true,\"dac_shutdown_timeout\":true}\n",operations);
    return 0;
}
