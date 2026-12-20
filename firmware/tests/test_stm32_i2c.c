/* SPDX-License-Identifier: BSD-3-Clause */
#include "i2c_bus.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {
    uint32_t status[8],n,index,starts[3],start_count,tx[3],tx_count,clears,aborts;
    uint32_t fail_at,inject,now,step,reads,stall_at;
    bool dead,frozen;
} fake;
static uint32_t rd(void *ctx,hy_i2c_reg reg) {
    fake *f=ctx;
    if(reg==HY_I2C_RXDR)return 0xa7;
    assert(reg==HY_I2C_ISR);assert(f->index<f->n);f->reads++;
    uint32_t i=f->index;
    if(!f->frozen&&f->index!=f->stall_at)f->index++;
    return f->status[i]|(i==f->fail_at?f->inject:0);
}
static void wr(void *ctx,hy_i2c_reg reg,uint32_t value) {
    fake *f=ctx;
    if(reg==HY_I2C_CR2&&value) {assert(f->start_count<3);f->starts[f->start_count++]=value;}
    else if(reg==HY_I2C_TXDR) {assert(f->tx_count<3);f->tx[f->tx_count++]=value;}
    else if(reg==HY_I2C_ICR){assert(value==HY_I2C_STOPF);f->clears++;}
    else assert(reg==HY_I2C_CR2&&value==0);
}
static uint32_t now(void *ctx) {fake *f=ctx;uint32_t n=f->now;f->now+=f->step;return n;}
static bool alive(void *ctx) {return !((fake *)ctx)->dead;}
static void abort_bus(void *ctx) {((fake *)ctx)->aborts++;}
static hy_i2c_bus setup(fake *f,bool read) {
    memset(f,0,sizeof(*f));f->fail_at=99;f->stall_at=99;
    uint32_t w[]={0,HY_I2C_BUSY|HY_I2C_TXIS,HY_I2C_BUSY|HY_I2C_TXIS,HY_I2C_STOPF};
    uint32_t r[]={0,HY_I2C_BUSY|HY_I2C_TXIS,HY_I2C_BUSY|HY_I2C_TC,HY_I2C_RXNE|HY_I2C_STOPF,HY_I2C_STOPF};
    f->n=read?5:4;memcpy(f->status,read?r:w,f->n*sizeof(uint32_t));
    hy_i2c_io io={f,rd,wr,now,alive,abort_bus};hy_i2c_bus b={0};
    assert(hy_i2c_bind(&b,&io,17,10));return b;
}
int main(void) {
    unsigned cases=0;fake f;uint8_t value=0;
    hy_i2c_bus b=setup(&f,false);
    assert(hy_i2c_write(&b,0x18,37,0x88));assert(f.tx_count==2&&f.tx[0]==37&&f.tx[1]==0x88);
    assert(f.start_count==1&&f.starts[0]==0x02022030&&f.clears==1&&!f.aborts);cases++;
    b=setup(&f,true);assert(hy_i2c_read(&b,0x18,37,&value)&&value==0xa7);
    assert(f.start_count==2&&f.starts[0]==0x00012030&&f.starts[1]==0x02012430);
    assert(f.tx_count==1&&f.tx[0]==37&&f.clears==1&&!f.aborts);cases++;
    const uint32_t flags[]={HY_I2C_NACKF,HY_I2C_BERR,HY_I2C_ARLO,HY_I2C_OVR};
    const uint32_t errors[]={HY_I2C_NACK,HY_I2C_BUS_ERROR,HY_I2C_ARBITRATION,HY_I2C_OVERRUN};
    for(unsigned read=0;read<2;read++)for(unsigned phase=0;phase<(read?5u:4u);phase++)
    for(unsigned error=0;error<4;error++) {
        b=setup(&f,read);f.fail_at=phase;f.inject=flags[error];value=0x55;
        assert(!(read?hy_i2c_read(&b,0x18,37,&value):hy_i2c_write(&b,0x18,37,0x88)));
        assert(b.error==errors[error]&&f.aborts==1&&value==0x55);
        uint32_t reads=f.reads;assert(!hy_i2c_write(&b,0x18,37,0));assert(f.reads==reads&&f.aborts==1);cases++;
    }
    for(unsigned read=0;read<2;read++)for(unsigned phase=0;phase<(read?5u:4u);phase++) {
        b=setup(&f,read);f.status[phase]=phase?0:HY_I2C_BUSY;f.n=phase+1;
        f.stall_at=phase;
        assert(!(read?hy_i2c_read(&b,0x18,37,&value):hy_i2c_write(&b,0x18,37,0)));
        assert(b.error==HY_I2C_TIMEOUT&&f.reads==phase+17&&f.aborts==1);cases++;
    }
    b=setup(&f,false);f.now=UINT32_MAX-3;f.step=3;f.status[0]=HY_I2C_BUSY;f.frozen=true;
    assert(!hy_i2c_write(&b,0x18,0,0)&&b.error==HY_I2C_TIMEOUT&&f.reads==4);cases++;
    b=setup(&f,false);f.dead=true;assert(!hy_i2c_write(&b,0x18,0,0));
    assert(b.error==HY_I2C_NOT_ALIVE&&!f.reads&&f.aborts==1);cases++;
    b=setup(&f,true);f.status[2]=HY_I2C_STOPF;
    assert(!hy_i2c_read(&b,0x18,37,&value)&&b.error==HY_I2C_EARLY_STOP);cases++;
    b=setup(&f,false);assert(!hy_i2c_write(&b,0x80,0,0)&&b.error==HY_I2C_ARGUMENT&&!f.reads);cases++;
    b=setup(&f,true);assert(!hy_i2c_read(&b,0x18,0,0)&&!f.reads&&!f.aborts);cases++;
    assert(!hy_i2c_bind(0,&b.io,1,10)&&!hy_i2c_bind(&b,0,1,10));
    assert(!hy_i2c_bind(&b,&b.io,0,10)&&!hy_i2c_bind(&b,&b.io,1,0));cases++;
    printf("%u I2C host scenarios PASS\n",cases);return 0;
}
