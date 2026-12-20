/* SPDX-License-Identifier: BSD-3-Clause */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "bt_pcm.h"
#include "playlist.h"
#define PLAYBACK_RESUME_BYTES (24u + PLAYLIST_PATH_BYTES)
#define PLAYBACK_RESUME_ANCHORS 128u
#define PLAYBACK_RESUME_REPLAY_FRAMES (2u * 44100u)
typedef struct {
    uint32_t file_bytes,head_crc,tail_crc,offset;
    char path[PLAYLIST_PATH_BYTES];
} playback_resume_point;
/* Portable versioned blob. CRC detects damage, not malicious modification.
 * File identity uses length and sampled head/tail CRCs, not a whole-file hash. */
uint32_t playback_resume_crc(const void *data,size_t size);
bool playback_resume_encode(const playback_resume_point *point,uint8_t blob[PLAYBACK_RESUME_BYTES]);
bool playback_resume_decode(playback_resume_point *point,const uint8_t *blob,size_t size);
bool playback_resume_same_file(const playback_resume_point *a,const playback_resume_point *b);
typedef struct {
    playback_resume_point safe;
    struct {uint32_t offset,end;} anchors[PLAYBACK_RESUME_ANCHORS];
    unsigned head,count;
    uint32_t flush_version,last_read,last_report;
    bool reported;
} playback_resume_tracker;
/* One producer-task owner. Consumer only touches bt_pcm's atomics.
 * Anchors refer to the compressed frame start and end of its published PCM. */
void playback_resume_begin(playback_resume_tracker *t,const playback_resume_point *point,const bt_pcm_ring *q);
void playback_resume_anchor(playback_resume_tracker *t,uint32_t offset,uint32_t end);
bool playback_resume_poll(playback_resume_tracker *t,const bt_pcm_ring *q,playback_resume_point *point);
typedef struct {
    uint8_t saved[PLAYBACK_RESUME_BYTES],pending[PLAYBACK_RESUME_BYTES];
    uint32_t due_at;
    bool dirty,error;
} playback_resume_store;
/* App-task owner. Caller writes pending as ONE NVS blob and reports the
 * combined set_blob/commit result. No NVS calls in the producer or callback. */
void playback_resume_store_init(playback_resume_store *s,const uint8_t *saved,size_t size,uint32_t now);
void playback_resume_store_offer(playback_resume_store *s,const playback_resume_point *p,uint32_t now);
void playback_resume_store_soon(playback_resume_store *s,uint32_t now);/* user pause/track action */
bool playback_resume_store_due(const playback_resume_store *s,uint32_t now);
void playback_resume_store_result(playback_resume_store *s,bool success,uint32_t now);
