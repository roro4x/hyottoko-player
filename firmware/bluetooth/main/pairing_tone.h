/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_PAIRING_TONE_H
#define HYOTTOKO_PAIRING_TONE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <stdatomic.h>
/* UI owns request; only the audio callback owns frame/observed and publishes
 * completed. Odd request generations are active; epochs fence stale callbacks. */
typedef struct {_Atomic(uint32_t) request,completed;uint32_t observed,frame;} pairing_tone;
void pairing_tone_init(pairing_tone *tone);
void pairing_tone_set_active(pairing_tone *tone,bool active);
void pairing_tone_flush(pairing_tone *tone);
/* Both pulses supplied to callback for this activation; not proof of hearing. */
bool pairing_tone_ready(const pairing_tone *tone);
/* True means the complete buffer was filled; no MP3 ring reads are performed. */
bool pairing_tone_render(pairing_tone *tone,uint8_t *data,size_t frames);
#endif
