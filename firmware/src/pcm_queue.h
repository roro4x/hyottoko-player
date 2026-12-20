/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_PCM_QUEUE_H
#define HYOTTOKO_PCM_QUEUE_H
#include <stdbool.h>
#include <stdint.h>
#include <stdatomic.h>
#define PCM_BLOCK_FRAMES 512u
#define PCM_WORDS_PER_FRAME 4u
#define PCM_BLOCK_WORDS (PCM_BLOCK_FRAMES * PCM_WORDS_PER_FRAME)
#define PCM_QUEUE_BLOCKS 4u
/* One producer / one consumer. Publish with release only after all words are
 * written. Init/reset requires BOTH endpoints stopped. Place in static SRAM.
 * I2S 64-bit slots: [L16:zero16, zero32, R16:zero16, zero32]. */
typedef struct {
    uint32_t words[PCM_QUEUE_BLOCKS][PCM_BLOCK_WORDS];
    uint16_t frames[PCM_QUEUE_BLOCKS];
    _Atomic(uint32_t) write_index,read_index;
} pcm_queue;
void pcm_queue_init(pcm_queue *q);
/* Copies interleaved signed16 PCM. Mono duplicates to stereo. False on full
 * or invalid input; producer retains ownership and retries, never drops it. */
bool pcm_queue_push(pcm_queue *q,const int16_t *samples,unsigned frames,unsigned channels);
/* Always initializes a full output block. False means all zeros. Only one
 * consumer may call; output must not alias queue storage. */
bool pcm_queue_pop(pcm_queue *q,uint32_t out[PCM_BLOCK_WORDS],unsigned *valid_frames);
#endif
