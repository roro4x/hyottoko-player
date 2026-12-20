/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_AUDIO_OUTPUT_H
#define HYOTTOKO_AUDIO_OUTPUT_H
#include <stdbool.h>
#include "bt_pcm.h"
#include "pairing_tone.h"
typedef struct {
 bt_pcm_ring *ring;
 _Atomic(uint32_t) requested_gain;
 _Atomic(bool) paused,online;
 uint32_t current_gain;/* callback owner only */
 pairing_tone probe;
} audio_output;
void audio_output_init(audio_output *o,bt_pcm_ring *ring);
void audio_output_volume(audio_output *o,unsigned level);/* 0..8, default5 */
void audio_output_pause(audio_output *o,bool paused);
void audio_output_online(audio_output *o,bool online);
void audio_output_probe(audio_output *o,bool active);/* bypasses music and pause */
bool audio_output_probe_ready(const audio_output *o);
void audio_output_flush(audio_output *o);/* callback owner only */
/* Return missing frames, excludes intentional silence while offline/paused. */
size_t audio_output_render(audio_output *o,uint8_t *dst,size_t frames);
#endif
