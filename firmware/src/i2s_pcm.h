/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_I2S_PCM_H
#define HYOTTOKO_I2S_PCM_H
#include "pcm_queue.h"
#include "hardware/pio.h"
typedef struct {
    PIO pio;unsigned sm,offset,data_pin,bclk;
    int dma[2];pcm_queue *queue;
    uint32_t tx[2][PCM_BLOCK_WORDS] __attribute__((aligned(8192)));
    volatile bool running,fault;
    volatile uint32_t zero_blocks,completed_blocks;
    int32_t nominal_error_ppm;
} i2s_pcm_stream;
/* One active instance; call start/stop on core0 only. Never allocate on stack.
 * IRQ1 services only its two DMA channels; other shared handlers remain valid.
 * Core0 must service DMA IRQ within one block period (10.67ms at48k).
 * Empty queue schedules zeros, clocks continue. Late IRQ/PIO stall latches fault
 * and stops PIO; application must assert codec RESET immediately then stop.
 * Read rings bound each DMA source to8KiB even if an IRQ deadline is missed;
 * a late handler may allow stale samples before fault detection (not silence).
 * No claim of click-free fault shutdown. No sample-rate changes while running.
 */
bool i2s_pcm_start(i2s_pcm_stream *s,pcm_queue *q,PIO pio,unsigned sm,unsigned data,unsigned bclk,uint32_t fs);
void i2s_pcm_stop(i2s_pcm_stream *s);
#endif
