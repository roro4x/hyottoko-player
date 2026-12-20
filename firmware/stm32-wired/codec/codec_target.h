/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_CODEC_TARGET_H
#define HY_CODEC_TARGET_H
#include "aic3206.h"
extern aic3206 hy_codec;
extern volatile uint32_t hy_codec_result;
aic_result hy_codec_start(void);
void hy_codec_time_tick(void);
#endif
