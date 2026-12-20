/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_BT_PCM_H
#define HYOTTOKO_BT_PCM_H
#include <stdint.h>
#include <stddef.h>
#include <stdatomic.h>
#define BT_PCM_FRAMES 8192u
/* Exactly one producer and one consumer. Flush belongs to consumer only. */
typedef struct {
    _Atomic(uint32_t) write,read,discard_request,discard_ack,flush_version;
    int16_t samples[BT_PCM_FRAMES][2];
} bt_pcm_ring;
void bt_pcm_init(bt_pcm_ring *q);
size_t bt_pcm_push(bt_pcm_ring *q,const int16_t *src,size_t frames,unsigned channels);
/* Stereo signed 16-bit little-endian PCM; always clears missing samples. */
size_t bt_pcm_read(bt_pcm_ring *q,uint8_t *dst,size_t frames);
void bt_pcm_flush(bt_pcm_ring *q);
/* Producer must stop publishing before requesting, and wait for acknowledgement
 * before publishing the next track. Consumer keeps sole ownership of read. */
void bt_pcm_request_discard(bt_pcm_ring *q);
int bt_pcm_discard_pending(bt_pcm_ring *q);
int bt_pcm_service_discard(bt_pcm_ring *q);
#endif
