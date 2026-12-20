/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_AIC3206_PICO_H
#define HYOTTOKO_AIC3206_PICO_H
#include "aic3206.h"
#include "hardware/i2c.h"
typedef struct { i2c_inst_t *i2c; unsigned reset_pin; } aic_pico_context;
aic_result aic3206_pico_bind(aic3206 *dev,aic_pico_context *ctx,i2c_inst_t *i2c,
                            unsigned sda,unsigned scl,unsigned reset_pin);
#endif
