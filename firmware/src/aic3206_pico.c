/* SPDX-License-Identifier: BSD-3-Clause */
#include "aic3206_pico.h"
#include "pico/stdlib.h"
static bool write_reg(void *opaque,uint8_t reg,uint8_t value) {
    aic_pico_context *ctx=opaque;uint8_t bytes[]={reg,value};
    return i2c_write_timeout_us(ctx->i2c,AIC3206_I2C_ADDRESS,bytes,2,false,5000)==2;
}
static bool read_reg(void *opaque,uint8_t reg,uint8_t *value) {
    aic_pico_context *ctx=opaque;
    if(i2c_write_timeout_us(ctx->i2c,AIC3206_I2C_ADDRESS,&reg,1,true,5000)!=1)return false;
    return i2c_read_timeout_us(ctx->i2c,AIC3206_I2C_ADDRESS,value,1,false,5000)==1;
}
static void delay(void *opaque,uint32_t ms){(void)opaque;sleep_ms(ms);}
static uint32_t now_ms(void *opaque){(void)opaque;return (uint32_t)(time_us_64()/1000);}
static void reset(void *opaque,bool release) {
    aic_pico_context *ctx=opaque;gpio_put(ctx->reset_pin,release);
}
aic_result aic3206_pico_bind(aic3206 *dev,aic_pico_context *ctx,i2c_inst_t *i2c,
                            unsigned sda,unsigned scl,unsigned reset_pin) {
    if(!dev||!ctx||(i2c!=i2c0&&i2c!=i2c1)||sda>28||scl!=sda+1||
       (sda&1)||((sda/2)&1)!=(i2c==i2c1?1u:0u)||reset_pin>29||
       reset_pin==sda||reset_pin==scl)return AIC_ARGUMENT;
    ctx->i2c=i2c;ctx->reset_pin=reset_pin;
    gpio_init(reset_pin);gpio_put(reset_pin,false);gpio_set_dir(reset_pin,GPIO_OUT);
    i2c_init(i2c,100000);gpio_set_function(sda,GPIO_FUNC_I2C);gpio_set_function(scl,GPIO_FUNC_I2C);
    /* The schematic provides 4.7k pullups. Do not rely on weak internal pulls. */
    gpio_disable_pulls(sda);gpio_disable_pulls(scl);
    aic_hal h={ctx,write_reg,read_reg,delay,reset,now_ms};
    return aic3206_bind(dev,&h);
}
