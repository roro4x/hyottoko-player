/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_SD_SPI_PICO_H
#define HYOTTOKO_SD_SPI_PICO_H
#include "sd_spi.h"
#include "hardware/spi.h"
typedef struct {spi_inst_t *spi;unsigned cs,detect;uint32_t actual_hz;bool configured;} sd_pico_context;
/* Exclusive SPI bus; call on one core only. Detect switch active low with an
 * external pullup. No interrupt masking during byte/FIFO polling. */
sd_result sd_pico_bind(sd_card *card,sd_pico_context *ctx,spi_inst_t *spi,unsigned sck,unsigned mosi,unsigned miso,unsigned cs,unsigned detect);
#endif
