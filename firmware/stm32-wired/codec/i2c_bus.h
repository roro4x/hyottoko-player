/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_STM32_I2C_BUS_H
#define HY_STM32_I2C_BUS_H
#include <stdint.h>
#include <stdbool.h>
typedef enum {HY_I2C_ISR,HY_I2C_CR2,HY_I2C_ICR,HY_I2C_TXDR,HY_I2C_RXDR} hy_i2c_reg;
enum {HY_I2C_OK=0,HY_I2C_ARGUMENT,HY_I2C_TIMEOUT,HY_I2C_NACK,HY_I2C_BUS_ERROR,
      HY_I2C_ARBITRATION,HY_I2C_OVERRUN,HY_I2C_EARLY_STOP,HY_I2C_NOT_ALIVE};
enum {HY_I2C_TXIS=2,HY_I2C_RXNE=4,HY_I2C_NACKF=16,HY_I2C_STOPF=32,
      HY_I2C_TC=64,HY_I2C_BERR=256,HY_I2C_ARLO=512,HY_I2C_OVR=1024,HY_I2C_BUSY=32768};
enum {HY_I2C_START=8192,HY_I2C_READ=1024,HY_I2C_AUTOEND=33554432};
typedef struct {
    void *ctx;
    uint32_t (*read)(void *,hy_i2c_reg);
    void (*write)(void *,hy_i2c_reg,uint32_t);
    uint32_t (*now_ms)(void *);
    bool (*alive)(void *);
    /* Emergency hardware reset, not a quiet STOP. Fault remains latched. */
    void (*abort)(void *);
} hy_i2c_io;
typedef struct {hy_i2c_io io;uint32_t error,poll_limit,timeout_ms,start_ms;} hy_i2c_bus;
bool hy_i2c_bind(hy_i2c_bus *,const hy_i2c_io *,uint32_t poll_limit,uint32_t timeout_ms);
/* Single caller, seven-bit address, bounded whole transaction; no retries. */
bool hy_i2c_write(hy_i2c_bus *,uint8_t address,uint8_t reg,uint8_t value);
bool hy_i2c_read(hy_i2c_bus *,uint8_t address,uint8_t reg,uint8_t *value);
#endif
