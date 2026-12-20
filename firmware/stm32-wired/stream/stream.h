/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_STM32_STREAM_H
#define HY_STM32_STREAM_H
#include <stdbool.h>
#include <stdint.h>
#define HY_STREAM_WORDS 1024u /* 512 stereo frames, two DMA halves. */
enum { HY_STREAM_STOPPED=0,HY_STREAM_STARTING=1,HY_STREAM_RUNNING=2,HY_STREAM_FAULT=3 };
enum { HY_STREAM_DMA_DISABLE=1,HY_STREAM_SAI_DISABLE,HY_STREAM_FIFO_TIMEOUT,
       HY_STREAM_DMA_ERROR,HY_STREAM_DMA_LATE,HY_STREAM_UNDERRUN,HY_STREAM_CLOCK_ERROR,HY_STREAM_CPU_ERROR };
typedef struct {uint32_t state,fault,half_events,full_events;} hy_stream_diagnostic;
extern volatile hy_stream_diagnostic hy_stream;
extern volatile int16_t hy_dma_pcm[HY_STREAM_WORDS];
bool hy_stream_start(void);
/* Emergency reset/stop; not a quiet codec power-down sequence. */
void hy_stream_abort(uint32_t reason);
void hy_stream_error_latched(void); /* target hook updates boot diagnostic */
#endif
