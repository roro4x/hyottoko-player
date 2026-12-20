/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_PCM_QUEUE_H
#define HY_PCM_QUEUE_H
#include <stdint.h>
#include <stdbool.h>
#include <stdatomic.h>
#define HY_PCM_FRAMES 256u
#define HY_PCM_WORDS (2u*HY_PCM_FRAMES)
#define HY_PCM_BLOCKS 64u
typedef struct {
    int16_t samples[HY_PCM_BLOCKS][HY_PCM_WORDS];
    uint16_t frames[HY_PCM_BLOCKS];
    _Atomic(uint32_t) written,read;
} hy_pcm_queue;
/* One main-context producer, one IRQ consumer. Reset only with both stopped.
 * Queue storage never aliases DMA. No allocation; indices wrap modulo2^32. */
void hy_pcm_queue_init(hy_pcm_queue *);
bool hy_pcm_queue_push(hy_pcm_queue *,const int16_t *,unsigned frames,unsigned channels);
unsigned hy_pcm_queue_count(hy_pcm_queue *);
/* Consumer lease remains valid until release. Single consumer only. */
const int16_t *hy_pcm_queue_front(hy_pcm_queue *,unsigned *frames);
bool hy_pcm_queue_release(hy_pcm_queue *);
#endif
