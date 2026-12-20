/* SPDX-License-Identifier: BSD-3-Clause */
#include "player.h"
#include "stream.h"
#include "codec_target.h"
#include "playlist_fs.h"
#include <string.h>
audio_file hy_audio;
volatile uint32_t hy_player_state,hy_player_error;
volatile uint32_t hy_user_paused,hy_selected_index,hy_track_generation,hy_tracks_completed;
volatile int32_t hy_volume_half_db=-60;
char hy_player_path[1024];
static FATFS filesystem;
static FIL file;
static int applied_volume=-1000;
static bool file_open,started;
static bool read_file(void *ctx,uint8_t *buffer,size_t capacity,size_t *got) {
    (void)ctx;UINT bytes=0;FRESULT result=f_read(&file,buffer,(UINT)capacity,&bytes);
    *got=bytes;return result==FR_OK;
}
static bool emit(void *ctx,const int16_t *samples,unsigned frames) {
    (void)ctx;return hy_pcm_queue_push(&hy_pcm,samples,frames,2);
}
static void fail(uint32_t reason) {
    hy_player_state=HY_PLAYER_ERROR;hy_player_error=reason;
    aic3206_abort(&hy_codec);hy_stream_abort(16);
}
static bool mute(bool wanted) {
    if(hy_codec.state!=AIC_READY_MUTED&&hy_codec.state!=AIC_PLAYING){fail(AF_IO);return false;}
    if((hy_codec.state==AIC_READY_MUTED)==wanted)return true;
    if(wanted&&(hy_pcm_mode==HY_PCM_SILENCE||hy_pcm_mode==HY_PCM_PAUSED)) {
        if(!hy_target_delay_ms(1)){fail(AF_IO);return false;} /* last FIFO words before mute */
    }
    if(aic3206_mute(&hy_codec,wanted)!=AIC_OK){fail(AF_IO);return false;}
    return true;
}
static bool volume(void) {
    if(applied_volume!=hy_volume_half_db) {
        if(aic3206_volume(&hy_codec,hy_volume_half_db)!=AIC_OK){fail(AF_IO);return false;}
        applied_volume=hy_volume_half_db;
    }
    return true;
}
static bool open_selected(void) {
    size_t length=strlen(hy_list.paths[hy_selected_index]);
    memcpy(hy_player_path,hy_list.paths[hy_selected_index],length+1);
    FRESULT result=f_open(&file,hy_player_path,FA_READ);
    if(result!=FR_OK){fail(100u+(uint32_t)result);return false;}
    file_open=true;const af_io io={0,read_file,emit};
    if(!af_init(&hy_audio,&io)){fail(AF_INTERNAL);return false;}
    started=false;hy_track_generation++;hy_player_state=HY_PLAYER_FILLING;return true;
}
bool hy_player_open(void) {
    hy_player_state=HY_PLAYER_FILLING;hy_player_error=0;
    FRESULT result=f_mount(&filesystem,"",1);
    if(result==FR_OK)result=hy_playlist_scan();
    if(result!=FR_OK){fail(100u+(uint32_t)result);return false;}
    hy_selected_index=0;hy_track_generation=0;hy_tracks_completed=0;
    return open_selected();
}
void hy_pcm_pump(void) {
    if(hy_player_state!=HY_PLAYER_FILLING&&hy_player_state!=HY_PLAYER_RUNNING)return;
    if(hy_stream.state!=HY_STREAM_RUNNING){fail(AF_IO);return;}
    while(hy_pcm_queue_count(&hy_pcm)<HY_PCM_BLOCKS) {
        unsigned result=af_step(&hy_audio);
        if(result==AF_ERROR){fail(hy_audio.error);return;}
        if(result==AF_DONE){hy_pcm_end();hy_player_state=HY_PLAYER_DRAINING;return;}
        if(result==AF_BLOCKED)return;
    }
}
void hy_player_command(uint32_t mask) {
    if(mask&1u)hy_user_paused^=1u;
    if((mask&24u)==8u&&hy_volume_half_db<0) {
        hy_volume_half_db+=2;if(hy_volume_half_db>0)hy_volume_half_db=0;
    }
    if((mask&24u)==16u&&hy_volume_half_db> -127) {
        hy_volume_half_db-=2;if(hy_volume_half_db< -127)hy_volume_half_db=-127;
    }
    if(!(mask&1u)&&((mask&6u)==2u||(mask&6u)==4u)&&hy_list.count) {
        hy_selected_index=hy_playlist_step(hy_selected_index,(mask&2u)?-1:1);
        if(hy_player_state!=HY_PLAYER_ERROR)hy_player_state=HY_PLAYER_SWITCHING;
    }
}
static bool activate(void) {
    if(!volume()||!mute(hy_volume_half_db== -127))return false;
    bool ok=hy_pcm_mode==HY_PCM_PAUSED?hy_pcm_resume():hy_pcm_enable();
    if(!ok){fail(AF_INTERNAL);return false;}
    started=true;hy_player_state=hy_audio.finished?HY_PLAYER_DRAINING:HY_PLAYER_RUNNING;return true;
}
void hy_player_service(void) {
    if(hy_player_state==HY_PLAYER_ERROR)return;
    if(hy_player_state==HY_PLAYER_SWITCHING) {
        if(hy_pcm_mode!=HY_PCM_SILENCE&&hy_pcm_mode!=HY_PCM_PAUSED) {(void)hy_pcm_request_silence();return;}
        if(!mute(true))return;
        if(file_open&&f_close(&file)!=FR_OK){fail(AF_IO);return;}
        file_open=false;
        if(!hy_pcm_clear()||!open_selected()){if(hy_player_state!=HY_PLAYER_ERROR)fail(AF_INTERNAL);return;}
        hy_pcm_pump();if(hy_player_state==HY_PLAYER_ERROR)return;
    }
    if(hy_user_paused) {
        if(hy_pcm_mode==HY_PCM_FEED) {(void)hy_pcm_pause();hy_player_state=HY_PLAYER_PAUSING;return;}
        if(hy_pcm_mode==HY_PCM_PAUSING||hy_pcm_mode==HY_PCM_ZERO)return;
        if(hy_pcm_mode==HY_PCM_SILENCE&&!hy_pcm_pause()){fail(AF_INTERNAL);return;}
        if(!volume()||!mute(true))return;
        hy_player_state=HY_PLAYER_PAUSED;return;
    }
    if(hy_pcm_mode==HY_PCM_PAUSING)return;
    if(hy_pcm_mode==HY_PCM_PAUSED||!started) {
        hy_player_state=HY_PLAYER_FILLING;hy_pcm_pump();
        if(hy_player_state==HY_PLAYER_ERROR||!activate())return;
    }
    if(!volume())return;
    if(hy_pcm_mode==HY_PCM_FEED&&!mute(hy_volume_half_db== -127))return;
    hy_pcm_pump();
    if(hy_player_state==HY_PLAYER_DRAINING&&hy_pcm_mode==HY_PCM_SILENCE) {
        if(!mute(true))return;
        hy_tracks_completed++;hy_selected_index=hy_playlist_step(hy_selected_index,1);
        hy_player_state=HY_PLAYER_SWITCHING;
    }
}
