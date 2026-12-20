/* SPDX-License-Identifier: BSD-3-Clause
 * TLV320AIC3206 RSB playback driver, SLAA463B. No allocation; one caller only.
 */
#ifndef HYOTTOKO_AIC3206_H
#define HYOTTOKO_AIC3206_H
#include <stdbool.h>
#include <stdint.h>

#define AIC3206_I2C_ADDRESS 0x18u /* Seven-bit address, NOT the TI script byte 0x30. */
#define AIC3206_BCLK_PER_FRAME 128u
typedef enum { AIC_OK=0, AIC_ARGUMENT, AIC_STATE, AIC_IO, AIC_TIMEOUT } aic_result;
typedef enum { AIC_OFF=0, AIC_STARTING, AIC_READY_MUTED, AIC_PLAYING, AIC_FAULT } aic_state;
typedef struct {
    void *ctx;
    /* Each I/O operation must itself have a bounded timeout. */
    bool (*write)(void *ctx, uint8_t reg, uint8_t value);
    bool (*read)(void *ctx, uint8_t reg, uint8_t *value);
    void (*sleep_ms)(void *ctx, uint32_t ms);
    void (*reset_release)(void *ctx, bool release); /* false actively drives RESET low */
    uint32_t (*now_ms)(void *ctx); /* monotonic modulo-2^32 millisecond time */
} aic_hal;
typedef struct {
    uint32_t sample_hz, bclk_hz, pll_hz;
    uint16_t dosr;
    uint8_t p, r, j, ndac, mdac;
} aic_clock_plan;
typedef struct {
    aic_hal hal;
    aic_clock_plan clock;
    aic_state state;
    aic_result last_error;
    int page;
} aic3206;

bool aic3206_plan(uint32_t sample_hz, aic_clock_plan *out);
aic_result aic3206_bind(aic3206 *dev, const aic_hal *hal);
/* Requires stable rails, continuous zero PCM at BCLK=128*fs, 64-bit slots,
 * 16-bit I2S MSB first with one-bit delay. Leaves DAC digitally MUTED.
 * Start takes ~1.5 s plus bounded power-up polls; not an interrupt API.
 */
aic_result aic3206_start(aic3206 *dev, uint32_t sample_hz);
/* Half-dB units, -127..0: no positive gain. Default is -60 (-30 dB). */
aic_result aic3206_volume(aic3206 *dev, int half_db);
aic_result aic3206_mute(aic3206 *dev, bool mute);
/* Keep BCLK running until stop returns, including the power-down polls. */
aic_result aic3206_stop(aic3206 *dev);
/* Emergency fault/recovery path: may cause a pop. Host must silence PCM first
 * when possible. This is not the normal quiet power-down procedure.
 */
void aic3206_abort(aic3206 *dev);
#endif
