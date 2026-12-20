/* SPDX-License-Identifier: BSD-3-Clause */
#include "sd_spi.h"
#include <string.h>
uint8_t sd_crc7(const uint8_t *p,size_t n) {
    uint8_t crc=0;
    while(n--){uint8_t v=*p++;for(unsigned i=0;i<8;i++){crc=(uint8_t)((crc<<1)^(((crc>>6)^(v>>7))&1?0x09:0));v<<=1;crc&=0x7f;}}
    return crc;
}
uint16_t sd_crc16(const uint8_t *p,size_t n) {
    uint16_t crc=0;
    while(n--){crc^=(uint16_t)*p++<<8;for(unsigned i=0;i<8;i++)crc=(uint16_t)((crc<<1)^((crc&0x8000)?0x1021:0));}
    return crc;
}
static sd_result transfer(sd_card *c,const uint8_t *tx,uint8_t *rx,size_t n) {
    if(!c->hal.present(c->hal.ctx))return SD_NOT_PRESENT;
    if(c->hal.transfer(c->hal.ctx,tx,rx,n,50))return SD_OK;
    return c->hal.present(c->hal.ctx)?SD_IO:SD_NOT_PRESENT;
}
static sd_result release(sd_card *c,sd_result result) {
    c->hal.select(c->hal.ctx,false);
    sd_result end=transfer(c,NULL,NULL,1);
    return result==SD_OK?end:result;
}
static uint32_t now(sd_card *c){return c->hal.now_ms(c->hal.ctx);}
static sd_result wait_byte(sd_card *c,uint8_t wanted,uint32_t timeout,bool token) {
    uint32_t start=now(c);
    do {
        uint8_t value;sd_result e=transfer(c,NULL,&value,1);if(e!=SD_OK)return e;
        if(value==wanted)return SD_OK;
        if(token&&value!=0xff)return SD_PROTOCOL; /* data error token, never payload */
    }while((uint32_t)(now(c)-start)<timeout);
    return SD_TIMEOUT;
}
/* Leaves CS selected for any response tail/data; next command/release closes it. */
static sd_result command(sd_card *c,uint8_t cmd,uint32_t arg,uint8_t *r1) {
    sd_result e=release(c,SD_OK);if(e!=SD_OK)return e;
    c->hal.select(c->hal.ctx,true);
    e=wait_byte(c,0xff,100,false);if(e!=SD_OK)return e;
    uint8_t packet[6]={(uint8_t)(0x40|cmd),(uint8_t)(arg>>24),(uint8_t)(arg>>16),(uint8_t)(arg>>8),(uint8_t)arg,0};
    packet[5]=(uint8_t)((sd_crc7(packet,5)<<1)|1);
    e=transfer(c,packet,NULL,6);if(e!=SD_OK)return e;
    for(unsigned i=0;i<10;i++) {
        e=transfer(c,NULL,r1,1);if(e!=SD_OK)return e;
        if(!(*r1&0x80))return (*r1&8)?SD_CRC:SD_OK;
    }
    return SD_TIMEOUT;
}
static sd_result expect(sd_card *c,uint8_t cmd,uint32_t arg,uint8_t value) {
    uint8_t r;sd_result e=command(c,cmd,arg,&r);return e!=SD_OK?e:r==value?SD_OK:SD_PROTOCOL;
}
static sd_result data(sd_card *c,uint8_t *out,size_t n) {
    sd_result e=wait_byte(c,0xfe,250,true);if(e!=SD_OK)return e;
    if((e=transfer(c,NULL,out,n))!=SD_OK)return e;
    uint8_t crc[2];if((e=transfer(c,NULL,crc,2))!=SD_OK)return e;
    return sd_crc16(out,n)==((uint16_t)crc[0]<<8|crc[1])?SD_OK:SD_CRC;
}
sd_result sd_card_bind(sd_card *c,const sd_hal *h) {
    if(!c||!h||!h->transfer||!h->select||!h->set_hz||!h->present||!h->now_ms||!h->sleep_ms)return SD_ARGUMENT;
    memset(c,0,sizeof(*c));c->hal=*h;c->hal.select(c->hal.ctx,false);return SD_OK;
}
static sd_result initialize(sd_card *c) {
    uint8_t r,tail[4];sd_result e;bool v2;
    if(!c->hal.present(c->hal.ctx))return SD_NOT_PRESENT;
    if(!c->hal.set_hz(c->hal.ctx,400000))return SD_IO;
    c->hal.select(c->hal.ctx,false);c->hal.sleep_ms(c->hal.ctx,10);
    if((e=transfer(c,NULL,NULL,10))!=SD_OK)return e; /*80 clocks, CS/MOSI high */
    if((e=expect(c,0,0,1))!=SD_OK)return e;
    if((e=command(c,8,0x1aa,&r))!=SD_OK)return e;
    if(r==1) {
        if((e=transfer(c,NULL,tail,4))!=SD_OK)return e;
        if(tail[0]||tail[1]||tail[2]!=1||tail[3]!=0xaa)return SD_UNSUPPORTED;
        v2=true;
    }else if(r==5)v2=false;else return SD_PROTOCOL;
    /* Confirm3.3V window before allowing initialization. */
    if((e=expect(c,58,0,1))!=SD_OK)return e;
    if((e=transfer(c,NULL,tail,4))!=SD_OK)return e;
    uint32_t ocr=(uint32_t)tail[0]<<24|(uint32_t)tail[1]<<16|(uint32_t)tail[2]<<8|tail[3];
    if((ocr&0x00300000u)!=0x00300000u)return SD_UNSUPPORTED;
    uint32_t start=now(c);
    do {
        if((e=expect(c,55,0,1))!=SD_OK)return e;
        if((e=command(c,41,v2?0x40000000u:0,&r))!=SD_OK)return e;
        if(r==0)break;
        if(r!=1)return SD_UNSUPPORTED; /* MMC/CMD1 not silently accepted */
        c->hal.sleep_ms(c->hal.ctx,1);
    }while((uint32_t)(now(c)-start)<2000);
    if(r!=0)return SD_TIMEOUT;
    if((e=expect(c,58,0,0))!=SD_OK)return e;
    if((e=transfer(c,NULL,tail,4))!=SD_OK)return e;
    ocr=(uint32_t)tail[0]<<24|(uint32_t)tail[1]<<16|(uint32_t)tail[2]<<8|tail[3];
    if(!(ocr&0x80000000u)||(ocr&0x00300000u)!=0x00300000u)return SD_PROTOCOL;
    c->block_addressed=v2&&(ocr&0x40000000u);
    if(!v2&&(ocr&0x40000000u))return SD_PROTOCOL;
    if(!c->block_addressed&&(e=expect(c,16,512,0))!=SD_OK)return e;
    /* Integrity is required: no fallback to unchecked command/data CRC. */
    if((e=expect(c,59,1,0))!=SD_OK)return e;
    if((e=expect(c,9,0,0))!=SD_OK)return e;
    if((e=data(c,c->csd,16))!=SD_OK)return e;
    static const unsigned values[16]={0,10,12,13,15,20,25,30,35,40,45,50,55,60,70,80};
    static const uint32_t units[4]={100000,1000000,10000000,100000000};
    unsigned speed=c->csd[3],unit=speed&7,value=(speed>>3)&15;
    if((speed&0x80)||unit>=4||!values[value])return SD_UNSUPPORTED;
    uint32_t maximum=(uint32_t)((uint64_t)values[value]*units[unit]/10);
    c->requested_hz=maximum<12000000?maximum:12000000;
    if(c->requested_hz<100000)return SD_UNSUPPORTED;
    unsigned structure=c->csd[0]>>6;
    if(structure==1&&c->block_addressed) {
        uint32_t size=((uint32_t)(c->csd[7]&0x3f)<<16)|((uint32_t)c->csd[8]<<8)|c->csd[9];
        c->sector_count=((uint64_t)size+1)*1024;
    }else if(structure==0&&!c->block_addressed) {
        unsigned len=c->csd[5]&15,mult=((c->csd[9]&3)<<1)|(c->csd[10]>>7);
        if(len<9||len>11)return SD_UNSUPPORTED;
        uint32_t size=((c->csd[6]&3)<<10)|(c->csd[7]<<2)|(c->csd[8]>>6);
        c->sector_count=((uint64_t)size+1)<<(mult+2+len-9);
        if(c->sector_count>0x800000u)return SD_UNSUPPORTED;
    }else return SD_UNSUPPORTED;
    if((e=release(c,SD_OK))!=SD_OK)return e;
    if(!c->hal.set_hz(c->hal.ctx,c->requested_hz))return SD_IO;
    c->ready=true;return SD_OK;
}
sd_result sd_card_initialize(sd_card *c) {
    if(!c||!c->hal.transfer)return SD_ARGUMENT;
    c->ready=false;c->sector_count=0;c->requested_hz=0;c->block_addressed=false;memset(c->csd,0,16);
    sd_result e=initialize(c);e=release(c,e);
    if(e!=SD_OK){c->ready=false;c->sector_count=0;c->requested_hz=0;}
    return e;
}
sd_result sd_card_read(sd_card *c,uint32_t lba,uint8_t out[512]) {
    if(!out)return SD_ARGUMENT;
    memset(out,0,512);
    if(!c||!c->hal.transfer)return SD_ARGUMENT;
    if(!c->hal.present(c->hal.ctx)){c->ready=false;c->sector_count=0;c->requested_hz=0;return SD_NOT_PRESENT;}
    if(!c->ready)return SD_PROTOCOL;
    if((uint64_t)lba>=c->sector_count||(!c->block_addressed&&lba>UINT32_MAX/512))return SD_RANGE;
    sd_result e=expect(c,17,c->block_addressed?lba:lba*512,0);
    if(e==SD_OK)e=data(c,out,512);
    e=release(c,e);
    if(e!=SD_OK){memset(out,0,512);c->ready=false;c->sector_count=0;c->requested_hz=0;}
    return e;
}
