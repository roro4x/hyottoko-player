/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_PCM_STREAM_H
#define HY_PCM_STREAM_H
#include "../stream/stream.h"
#include "pcm_queue.h"
enum {HY_PCM_EVENT_ORDER=10,HY_PCM_STARVED,HY_PCM_DEADLINE,HY_PCM_COPY_BUDGET};
enum {HY_PCM_SILENCE=0,HY_PCM_FEED=1,HY_PCM_ZERO=2,HY_PCM_PAUSING=3,HY_PCM_PAUSED=4};
extern hy_pcm_queue hy_pcm;
extern volatile uint32_t hy_pcm_mode,hy_pcm_filled,hy_pcm_blocks_copied;
void hy_pcm_init(void);
bool hy_pcm_enable(void);
/* Asynchronous: wait for mode SILENCE before codec stop. Keeps BCLK live.
 * Unconsumed queue entries are retained; producer/transport decides resume. */
bool hy_pcm_request_silence(void);
void hy_pcm_half(unsigned half);
/* Foreground MP3/FIR producer, no direct foreground DMA stores. */
void hy_pcm_pump(void);
void hy_pcm_end(void);
bool hy_pcm_pause(void);
bool hy_pcm_resume(void);
bool hy_pcm_clear(void);
#endif
