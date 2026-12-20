/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_SD_SPI_H
#define HYOTTOKO_SD_SPI_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef enum {SD_OK,SD_ARGUMENT,SD_NOT_PRESENT,SD_IO,SD_TIMEOUT,SD_PROTOCOL,SD_CRC,SD_UNSUPPORTED,SD_RANGE} sd_result;
typedef struct {
    void *ctx;
    /* Full duplex mode0/MSB-first. NULL tx clocksFF; NULL rx discards. Must
     * return within timeout_ms and leave interrupts enabled. Bus exclusive. */
    bool (*transfer)(void *,const uint8_t *,uint8_t *,size_t,uint32_t timeout_ms);
    void (*select)(void *,bool selected);
    bool (*set_hz)(void *,uint32_t requested_hz);
    bool (*present)(void *);
    uint32_t (*now_ms)(void *);
    void (*sleep_ms)(void *,uint32_t);
} sd_hal;
typedef struct {sd_hal hal;uint64_t sector_count;uint32_t requested_hz;bool ready,block_addressed;uint8_t csd[16];} sd_card;
sd_result sd_card_bind(sd_card *card,const sd_hal *hal);
sd_result sd_card_initialize(sd_card *card);
/* Only reads. Caller owns512bytes. Any failed read clears output so partial
 * data cannot be treated as valid. Bus/card error invalidates initialization.
 * Single caller only; no filesystem or hot-removal recovery policy here. */
sd_result sd_card_read(sd_card *card,uint32_t lba,uint8_t out[512]);
uint8_t sd_crc7(const uint8_t *bytes,size_t count);
uint16_t sd_crc16(const uint8_t *bytes,size_t count);
#endif
