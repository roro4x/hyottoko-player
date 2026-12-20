/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_SD_TARGET_H
#define HY_SD_TARGET_H
#include "sd_spi.h"
extern sd_card hy_sd_card;
extern volatile uint32_t hy_sd_result,hy_sd_spi_error,hy_sd_actual_hz;
extern uint8_t hy_sd_sector[512];
sd_result hy_sd_bind(void);
#endif
