/* SPDX-License-Identifier: BSD-3-Clause */
#include "i2c_bus.h"
static bool fail(hy_i2c_bus *b,uint32_t error) {
    b->error=error;b->io.abort(b->io.ctx);return false;
}
bool hy_i2c_bind(hy_i2c_bus *b,const hy_i2c_io *io,uint32_t polls,uint32_t ms) {
    if(!b||!io||!io->read||!io->write||!io->now_ms||!io->alive||!io->abort||
       !polls||!ms||ms>=0x80000000u)return false;
    b->io=*io;b->error=0;b->poll_limit=polls;b->timeout_ms=ms;b->start_ms=0;return true;
}
static bool wait(hy_i2c_bus *b,uint32_t mask,bool set) {
    for(uint32_t n=0;n<b->poll_limit;n++) {
        if(!b->io.alive(b->io.ctx))return fail(b,HY_I2C_NOT_ALIVE);
        uint32_t s=b->io.read(b->io.ctx,HY_I2C_ISR);
        if(s&HY_I2C_ARLO)return fail(b,HY_I2C_ARBITRATION);
        if(s&HY_I2C_BERR)return fail(b,HY_I2C_BUS_ERROR);
        if(s&HY_I2C_OVR)return fail(b,HY_I2C_OVERRUN);
        if(s&HY_I2C_NACKF)return fail(b,HY_I2C_NACK);
        if((uint32_t)(b->io.now_ms(b->io.ctx)-b->start_ms)>=b->timeout_ms)
            return fail(b,HY_I2C_TIMEOUT);
        if((s&HY_I2C_STOPF)&&mask!=HY_I2C_STOPF&&mask!=HY_I2C_RXNE)
            return fail(b,HY_I2C_EARLY_STOP);
        /* RXNE and STOPF can coexist for the final received byte. */
        if((s&mask)==(set?mask:0u))return true;
        if(s&HY_I2C_STOPF)return fail(b,HY_I2C_EARLY_STOP);
    }
    return fail(b,HY_I2C_TIMEOUT); /* also bounded if timebase stops */
}
static bool begin(hy_i2c_bus *b,uint8_t address) {
    if(!b||!b->io.read||b->error)return false;
    if(address>0x7f)return fail(b,HY_I2C_ARGUMENT);
    b->start_ms=b->io.now_ms(b->io.ctx);
    /* Prior completed transfer clears STOP; init resets stale hardware flags. */
    return wait(b,HY_I2C_BUSY,false);
}
static void start(hy_i2c_bus *b,uint8_t address,uint32_t count,uint32_t options) {
    b->io.write(b->io.ctx,HY_I2C_CR2,((uint32_t)address<<1)|(count<<16)|options|HY_I2C_START);
}
static bool finish(hy_i2c_bus *b) {
    if(!wait(b,HY_I2C_STOPF,true))return false;
    b->io.write(b->io.ctx,HY_I2C_ICR,HY_I2C_STOPF);
    b->io.write(b->io.ctx,HY_I2C_CR2,0);return true;
}
bool hy_i2c_write(hy_i2c_bus *b,uint8_t address,uint8_t reg,uint8_t value) {
    if(!begin(b,address))return false;
    start(b,address,2,HY_I2C_AUTOEND);
    if(!wait(b,HY_I2C_TXIS,true))return false;
    b->io.write(b->io.ctx,HY_I2C_TXDR,reg);
    if(!wait(b,HY_I2C_TXIS,true))return false;
    b->io.write(b->io.ctx,HY_I2C_TXDR,value);
    return finish(b);
}
bool hy_i2c_read(hy_i2c_bus *b,uint8_t address,uint8_t reg,uint8_t *value) {
    if(!value)return false;
    if(!begin(b,address))return false;
    start(b,address,1,0);
    if(!wait(b,HY_I2C_TXIS,true))return false;
    b->io.write(b->io.ctx,HY_I2C_TXDR,reg);
    if(!wait(b,HY_I2C_TC,true))return false;
    start(b,address,1,HY_I2C_READ|HY_I2C_AUTOEND);
    if(!wait(b,HY_I2C_RXNE,true))return false;
    uint8_t result=(uint8_t)b->io.read(b->io.ctx,HY_I2C_RXDR);
    if(!finish(b))return false;
    *value=result;return true;
}
