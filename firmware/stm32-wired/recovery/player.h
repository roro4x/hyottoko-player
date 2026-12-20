/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_PLAYER_H
#define HY_PLAYER_H
#include "audio_file.h"
#include "ff.h"
enum {HY_PLAYER_FILLING=1,HY_PLAYER_RUNNING,HY_PLAYER_DRAINING,HY_PLAYER_DONE,HY_PLAYER_ERROR,HY_PLAYER_PAUSING,HY_PLAYER_PAUSED,HY_PLAYER_SWITCHING,HY_PLAYER_MEDIA_WAIT,HY_PLAYER_MEDIA_ERROR};
extern audio_file hy_audio;
extern volatile uint32_t hy_player_state,hy_player_error;
extern char hy_player_path[1024];
bool hy_player_open(void);
void hy_pcm_pump(void);
extern volatile uint32_t hy_user_paused,hy_selected_index,hy_track_generation,hy_tracks_completed;
extern volatile int32_t hy_volume_half_db;
extern volatile uint32_t hy_media_restored,hy_media_restarted;
void hy_player_command(uint32_t mask);
void hy_player_service(void);
#endif
