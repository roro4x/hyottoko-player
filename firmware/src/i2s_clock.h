/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_I2S_CLOCK_H
#define HYOTTOKO_I2S_CLOCK_H
#include <stdbool.h>
#include <stdint.h>
#include "hardware/pio.h"
typedef struct {
    PIO pio;unsigned sm,offset,data_pin,clock_base;
    int dma_channel;
    uint32_t divider_256;
    int32_t nominal_error_ppm;
    bool running;
} i2s_zero_clock;
/* Qualification transport ONLY: outputs zeros continuously using RP2350
 * endless DMA. No interrupt rearming, no PCM queue, no player underrun policy.
 * DATA separate from BCLK and WS=BCLK+1; resources claimed/released here.
 * Clock source must remain unchanged while running. Default probe uses 120MHz.
 */
bool i2s_zero_clock_start(i2s_zero_clock *out,PIO pio,unsigned sm,unsigned data,
                         unsigned bclk,uint32_t fs);
void i2s_zero_clock_stop(i2s_zero_clock *clock);
#endif
