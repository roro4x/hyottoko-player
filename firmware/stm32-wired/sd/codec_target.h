/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_SD_CODEC_TARGET_H
#define HY_SD_CODEC_TARGET_H
#include "../codec/codec_target.h"
/* Reuse the same clock/accounting and failure checks as codec callbacks. */
uint32_t hy_target_now_ms(void);
bool hy_target_delay_ms(uint32_t ms);
bool hy_target_alive(void);
#endif
