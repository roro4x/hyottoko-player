/* SPDX-License-Identifier: BSD-3-Clause */
#include "sd_spi.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
    bool selected,inserted,idle,v2,hc,app,crc;
    uint32_t ms,hz,reads,init_polls,clocks_high,last_lba,calls,fail_at,remove_at;
    unsigned packet_n,used,position,command_count[64];
    uint8_t packet[6],response[600];
    bool bad_echo,bad_crc,data_error,forever_idle,busy,no_response,bad_csd,no_crc_mode,bad_voltage,partial_io,slow_clock,missing_token,command_crc_error,max_capacity;
} model;
static uint16_t crc16(const uint8_t *p,size_t n) {
    uint32_t crc=0;
    for(size_t i=0;i<n;i++)for(int bit=7;bit>=0;bit--){uint32_t carry=crc&0x8000;crc=(crc<<1)|((p[i]>>bit)&1);if(carry)crc^=0x1021;}
    for(int i=0;i<16;i++){uint32_t carry=crc&0x8000;crc<<=1;if(carry)crc^=0x1021;}
    return (uint16_t)crc;
}
static uint8_t crc7(const uint8_t *p) {
    uint32_t rem=0;
    for(unsigned i=0;i<40;i++){rem=(rem<<1)|((p[i/8]>>(7-i%8))&1);if(rem&0x80)rem^=0x89;}
    for(unsigned i=0;i<7;i++){rem<<=1;if(rem&0x80)rem^=0x89;}
    return (uint8_t)((rem<<1)|1);
}
static void put(model *m,uint8_t v){assert(m->used<sizeof m->response);m->response[m->used++]=v;}
static void block(model *m,const uint8_t *p,size_t n) {
    if(m->missing_token){put(m,0xff);return;}
    put(m,0xff);put(m,0xff);put(m,m->data_error?0x09:0xfe);
    for(size_t i=0;i<n;i++)put(m,p[i]);
    uint16_t crc=crc16(p,n);put(m,(uint8_t)(crc>>8));put(m,(uint8_t)(crc^(m->bad_crc?1:0)));
}
static void respond(model *m) {
    uint8_t *p=m->packet;unsigned cmd=p[0]&63;
    uint32_t arg=(uint32_t)p[1]<<24|(uint32_t)p[2]<<16|(uint32_t)p[3]<<8|p[4];
    assert((p[0]&0xc0)==0x40);assert(p[5]==crc7(p));m->command_count[cmd]++;
    bool app=m->app;m->app=false;m->position=0;m->used=0;
    if(m->no_response)return;
    switch(cmd) {
    case 0:assert(m->hz<=400000&&m->clocks_high>=80);m->idle=true;m->crc=false;m->init_polls=0;put(m,1);break;
    case 8:assert(m->idle&&arg==0x1aa);put(m,m->v2?1:5);if(m->v2){put(m,0);put(m,0);put(m,1);put(m,m->bad_echo?0xab:0xaa);}break;
    case 58:{uint32_t ocr=m->bad_voltage?0x00008000:0x00ff8000;
        if(!m->idle)ocr|=0x80000000u|(m->hc?0x40000000u:0);
        put(m,m->idle?1:0);put(m,(uint8_t)(ocr>>24));put(m,(uint8_t)(ocr>>16));put(m,(uint8_t)(ocr>>8));put(m,(uint8_t)ocr);break;}
    case 55:m->app=true;put(m,m->idle?1:0);break;
    case 41:assert(app);assert(arg==(m->v2?0x40000000u:0));m->init_polls++;if(m->init_polls>=3&&!m->forever_idle)m->idle=false;put(m,m->idle?1:0);break;
    case 16:assert(!m->idle&&!m->hc&&arg==512);put(m,0);break;
    case 59:assert(!m->idle&&arg==1);m->crc=!m->no_crc_mode;put(m,m->no_crc_mode?4:0);break;
    case 9:{assert(!m->idle&&m->crc);uint8_t csd[16]={0};
        csd[3]=m->slow_clock?0x79:0x32;
        if(m->hc){csd[0]=0x40;csd[5]=9;csd[7]=m->max_capacity?0x3f:0;csd[8]=255;csd[9]=255;}
        else {csd[5]=9;csd[6]=0;csd[7]=255;csd[8]=0xc0;csd[9]=3;csd[10]=0x80;}
        if(m->bad_csd)csd[0]=0x80;
        put(m,0);block(m,csd,16);break;}
    case 17:{assert(!m->idle&&m->crc);uint8_t data[512];m->last_lba=arg;m->reads++;
        if(m->command_crc_error){put(m,8);break;}
        uint32_t lba=m->hc?arg:arg/512;
        for(unsigned i=0;i<512;i++)data[i]=(uint8_t)(lba+37*i);
        put(m,0);block(m,data,512);break;}
    default:assert(!"Unexpected or WRITE command; read-only contract violated");
    }
}
static bool exchange(void *opaque,const uint8_t *tx,uint8_t *rx,size_t n,uint32_t timeout) {
    model *m=opaque;assert(timeout&&timeout<=50);m->calls++;m->ms++;
    if(m->calls==m->remove_at){m->inserted=false;return false;}
    if(m->calls==m->fail_at)return false;
    if(m->partial_io&&n==512){if(rx)memset(rx,0x73,256);return false;}
    for(size_t i=0;i<n;i++) {
        uint8_t in=0xff,out=tx?tx[i]:0xff;
        if(!m->selected){assert(out==0xff);m->clocks_high+=8;}
        else if(m->busy)in=0;
        else {
            if(m->position<m->used)in=m->response[m->position++];
            if(m->packet_n||(out&0xc0)==0x40){m->packet[m->packet_n++]=out;if(m->packet_n==6){m->packet_n=0;respond(m);}}
        }
        if(rx)rx[i]=in;
    }
    return true;
}
static void select_card(void *opaque,bool selected) {
    model *m=opaque;m->selected=selected;
    if(!selected){m->packet_n=0;m->used=0;m->position=0;}
}
static bool rate(void *opaque,uint32_t hz){model *m=opaque;assert(!m->selected);assert(hz==400000||hz==12000000||(m->slow_clock&&hz==8000000));m->hz=hz;return true;}
static bool present(void *opaque){return ((model *)opaque)->inserted;}
static uint32_t now(void *opaque){return ((model *)opaque)->ms;}
static void sleep_card(void *opaque,uint32_t ms){((model *)opaque)->ms+=ms;}
static void setup(sd_card *c,model *m,bool v2,bool hc) {
    *m=(model){.inserted=true,.idle=true,.v2=v2,.hc=hc};
    sd_hal h={m,exchange,select_card,rate,present,now,sleep_card};assert(sd_card_bind(c,&h)==SD_OK);
}
static void cleared(const uint8_t *p){for(unsigned i=0;i<512;i++)assert(!p[i]);}
int main(void) {
    const uint8_t cmd0[]={0x40,0,0,0,0},cmd8[]={0x48,0,0,1,0xaa};
    assert(((sd_crc7(cmd0,5)<<1)|1)==0x95&&((sd_crc7(cmd8,5)<<1)|1)==0x87);
    assert(sd_crc16((const uint8_t *)"123456789",9)==0x31c3);
    uint8_t ff[512];memset(ff,255,512);assert(sd_crc16(ff,512)==0x7fa1);
    assert(crc16((const uint8_t *)"123456789",9)==0x31c3);
    sd_card c;model m;uint8_t out[512];unsigned init_calls=0,read_calls=0;
    for(unsigned mode=0;mode<3;mode++) {
        setup(&c,&m,mode!=0,mode==2);m.ms=UINT32_MAX-50;
        assert(sd_card_initialize(&c)==SD_OK&&!m.selected&&c.ready);
        assert(c.sector_count==(mode==2?67108864u:524288u));
        assert(c.block_addressed==(mode==2)&&m.hz==12000000);
        if(mode==2)init_calls=m.calls;
        unsigned before=m.calls;
        assert(sd_card_read(&c,7,out)==SD_OK&&!m.selected&&c.ready);
        assert(m.last_lba==(mode==2?7u:7u*512));
        for(unsigned i=0;i<512;i++)assert(out[i]==(uint8_t)(7+37*i));
        if(mode==2)read_calls=m.calls-before;
        before=m.calls;assert(sd_card_read(&c,(uint32_t)c.sector_count,out)==SD_RANGE);assert(before==m.calls&&c.ready);cleared(out);
        assert(sd_card_read(&c,(uint32_t)c.sector_count-1,out)==SD_OK);
    }
    /* Inject transport failure at EVERY initialization/read callback. */
    for(unsigned i=1;i<=init_calls;i++) {
        setup(&c,&m,true,true);m.fail_at=i;assert(sd_card_initialize(&c)!=SD_OK);assert(!c.ready&&!c.sector_count&&!m.selected);
    }
    for(unsigned i=1;i<=read_calls;i++) {
        setup(&c,&m,true,true);assert(sd_card_initialize(&c)==SD_OK);m.fail_at=m.calls+i;memset(out,0x5a,512);
        assert(sd_card_read(&c,7,out)!=SD_OK);assert(!c.ready&&!m.selected);cleared(out);
    }
    for(unsigned fault=0;fault<8;fault++) {
        setup(&c,&m,true,true);
        switch(fault){case 0:m.bad_echo=true;break;case 1:m.bad_crc=true;break;case 2:m.forever_idle=true;break;case 3:m.busy=true;break;case 4:m.no_response=true;break;case 5:m.bad_csd=true;break;case 6:m.no_crc_mode=true;break;case 7:m.bad_voltage=true;break;}
        uint32_t start=m.ms;assert(sd_card_initialize(&c)!=SD_OK);assert(!c.ready&&!m.selected&&(uint32_t)(m.ms-start)<3000);
    }
    for(unsigned fault=0;fault<6;fault++) {
        setup(&c,&m,true,true);assert(sd_card_initialize(&c)==SD_OK);
        if(fault==0)m.bad_crc=true;else if(fault==1)m.data_error=true;else if(fault==2)m.partial_io=true;else if(fault==3)m.remove_at=m.calls+4;else if(fault==4)m.missing_token=true;else m.command_crc_error=true;
        uint32_t start=m.ms;sd_result result=sd_card_read(&c,7,out);assert(result!=SD_OK);
        if(fault==4)assert(result==SD_TIMEOUT&&(uint32_t)(m.ms-start)<300);
        if(fault==5)assert(result==SD_CRC);
        assert(!c.ready&&!c.sector_count&&!m.selected);cleared(out);
    }
    setup(&c,&m,true,true);m.inserted=false;assert(sd_card_initialize(&c)==SD_NOT_PRESENT&&!m.selected);
    assert(sd_card_read(&c,0,out)==SD_NOT_PRESENT);cleared(out);
    setup(&c,&m,true,true);m.slow_clock=true;assert(sd_card_initialize(&c)==SD_OK&&m.hz==8000000&&c.requested_hz==8000000);
    setup(&c,&m,true,true);m.max_capacity=true;assert(sd_card_initialize(&c)==SD_OK&&c.sector_count==UINT64_C(4294967296));assert(sd_card_read(&c,UINT32_MAX,out)==SD_OK&&m.last_lba==UINT32_MAX);
    printf("{\"status\":\"PASS\",\"card_modes\":3,\"init_io_injections\":%u,\"read_io_injections\":%u,\"protocol_faults\":8,\"read_faults\":6,\"csd_clock_8mhz\":true,\"capacity_2tib_boundary\":true,\"write_commands\":0}\n",init_calls,read_calls);
}
