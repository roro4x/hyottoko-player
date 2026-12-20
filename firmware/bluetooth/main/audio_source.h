/* SPDX-License-Identifier: BSD-3-Clause */
#pragma once
#include <stdbool.h>
#include "bt_pcm.h"
#include "playback_resume.h"
/* Optional boot checkpoint is copied before the task starts. */
bool audio_source_start(bt_pcm_ring *ring,const playback_resume_point *resume);
/* Latest producer snapshot; does not read SD or write NVS. */
bool audio_source_resume_point(playback_resume_point *point);
typedef enum {AUDIO_SOURCE_STARTING,AUDIO_SOURCE_PLAYING,AUDIO_SOURCE_ERROR} audio_source_state;
/* Nonblocking bounded command queue; caller must handle false (not ready/full). */
bool audio_source_skip(int direction);
audio_source_state audio_source_get_state(void);
