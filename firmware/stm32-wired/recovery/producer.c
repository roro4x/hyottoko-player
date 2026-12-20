/* SPDX-License-Identifier: BSD-3-Clause */
#include "player.h"
#include "stream.h"
#include "codec_target.h"
#include "playlist_fs.h"
#include "sd_target.h"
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
volatile uint32_t hy_media_restored,hy_media_restarted;
typedef struct {uint32_t bytes,head,tail;} media_identity;
static media_identity identity;
static bool identity_valid,media_active,seen_present,retry_locked,io_retry_used;
static uint32_t present_since,read_offset;
static uint8_t signature_bytes[512];
static bool same_path(const char *a,const char *b) {
    while(*a&&*a==*b){a++;b++;}return *a==*b;
}
static bool present(void) {
    return hy_sd_card.hal.present&&hy_sd_card.hal.present(hy_sd_card.hal.ctx);
}
static uint32_t crc32(const uint8_t *p,unsigned n) {
    uint32_t crc=UINT32_MAX;
    for(unsigned i=0;i<n;i++) {
        crc^=p[i];for(unsigned b=0;b<8;b++)crc=(crc>>1)^((0u-(crc&1u))&UINT32_C(0xedb88320));
    }
    return ~crc;
}
/* Sampled identity detects common replacement/edits, not arbitrary changes
 * between head and tail; no authentication or whole-file digest is implied. */
static FRESULT identify(media_identity *out,uint32_t position) {
    out->bytes=(uint32_t)f_size(&file);UINT got=0;
    UINT count=out->bytes<512u?out->bytes:512u;
    FRESULT r=f_lseek(&file,0);
    if(r==FR_OK)r=f_read(&file,signature_bytes,count,&got);
    if(r!=FR_OK||got!=count)return r==FR_OK?FR_INT_ERR:r;
    out->head=crc32(signature_bytes,got);
    r=f_lseek(&file,out->bytes-count);
    if(r==FR_OK)r=f_read(&file,signature_bytes,count,&got);
    if(r!=FR_OK||got!=count)return r==FR_OK?FR_INT_ERR:r;
    out->tail=crc32(signature_bytes,got);
    if(position>out->bytes)return FR_INT_ERR;
    r=f_lseek(&file,position);
    return r==FR_OK&&f_tell(&file)!=position?FR_INT_ERR:r;
}
static void media_lost(uint32_t reason) {
    bool lock=reason==AF_IO&&io_retry_used;
    if(reason==AF_IO)io_retry_used=true;
    /* Unmount invalidates old FIL even if physical removal makes close fail.
     * No filesystem object from the old mount is used again. */
    (void)f_mount(0,"",0);file_open=false;media_active=false;
    seen_present=false;retry_locked=lock;hy_list.count=0;
    hy_player_error=reason;hy_player_state=lock?HY_PLAYER_MEDIA_ERROR:HY_PLAYER_MEDIA_WAIT;
}
static bool read_file(void *ctx,uint8_t *buffer,size_t capacity,size_t *got) {
    (void)ctx;UINT bytes=0;FRESULT result=f_read(&file,buffer,(UINT)capacity,&bytes);
    *got=bytes;
    if(result==FR_OK){read_offset=(uint32_t)f_tell(&file);io_retry_used=false;}
    return result==FR_OK;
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
static void select_path(void) {
    identity_valid=false;
    size_t length=strlen(hy_list.paths[hy_selected_index]);
    memcpy(hy_player_path,hy_list.paths[hy_selected_index],length+1);
}
static bool open_selected(void) {
    select_path();
    FRESULT result=f_open(&file,hy_player_path,FA_READ);
    if(result!=FR_OK){media_lost(100u+(uint32_t)result);return false;}
    file_open=true;result=identify(&identity,0);
    if(result!=FR_OK){media_lost(100u+(uint32_t)result);return false;}
    identity_valid=true;read_offset=0;io_retry_used=false;
    const af_io io={0,read_file,emit};
    if(!af_init(&hy_audio,&io)){fail(AF_INTERNAL);return false;}
    started=false;hy_track_generation++;hy_player_state=HY_PLAYER_FILLING;return true;
}
bool hy_player_open(void) {
    hy_player_state=HY_PLAYER_MEDIA_WAIT;hy_player_error=0;
    media_active=false;seen_present=false;retry_locked=false;identity_valid=false;io_retry_used=false;
    file_open=false;started=false;hy_list.count=0;
    hy_selected_index=0;hy_track_generation=0;hy_tracks_completed=0;
    hy_media_restored=0;hy_media_restarted=0;return true;
}
void hy_pcm_pump(void) {
    if(hy_player_state!=HY_PLAYER_FILLING&&hy_player_state!=HY_PLAYER_RUNNING)return;
    if(hy_stream.state!=HY_STREAM_RUNNING){fail(AF_IO);return;}
    while(hy_pcm_queue_count(&hy_pcm)<HY_PCM_BLOCKS) {
        if(!present()){media_lost(100u+FR_NOT_READY);return;}
        unsigned result=af_step(&hy_audio);
        if(result==AF_ERROR){if(hy_audio.error==AF_IO)media_lost(AF_IO);else fail(hy_audio.error);return;}
        if(result==AF_DONE){hy_pcm_end();hy_player_state=HY_PLAYER_DRAINING;return;}
        if(result==AF_BLOCKED)return;
    }
}
void hy_player_command(uint32_t mask) {
    if(mask&1u) {
        if(retry_locked){retry_locked=false;io_retry_used=false;seen_present=false;hy_player_state=HY_PLAYER_MEDIA_WAIT;}
        else hy_user_paused^=1u;
    }
    if((mask&24u)==8u&&hy_volume_half_db<0) {
        hy_volume_half_db+=2;if(hy_volume_half_db>0)hy_volume_half_db=0;
    }
    if((mask&24u)==16u&&hy_volume_half_db> -127) {
        hy_volume_half_db-=2;if(hy_volume_half_db< -127)hy_volume_half_db=-127;
    }
    if(media_active&&!(mask&1u)&&((mask&6u)==2u||(mask&6u)==4u)&&hy_list.count) {
        hy_selected_index=hy_playlist_step(hy_selected_index,(mask&2u)?-1:1);
        select_path(); /* commit the explicit choice before old-file close */
        if(hy_player_state!=HY_PLAYER_ERROR)hy_player_state=HY_PLAYER_SWITCHING;
    }
}
/* Returns true only when the current mount/file may be used. */
static bool media_service(void) {
    if(!present()) {
        if(media_active)media_lost(100u+FR_NOT_READY);
        seen_present=false;retry_locked=false;io_retry_used=false;hy_player_state=HY_PLAYER_MEDIA_WAIT;
    } else if(media_active)return true;
    if(hy_pcm_mode!=HY_PCM_SILENCE&&hy_pcm_mode!=HY_PCM_PAUSED) {
        (void)hy_pcm_pause();return false;
    }
    if(!volume()||!mute(true))return false;
    if(!present()||retry_locked)return false;
    uint32_t now=hy_target_now_ms();
    if(!seen_present){present_since=now;seen_present=true;return false;}
    if((uint32_t)(now-present_since)<250u)return false;
    (void)f_mount(0,"",0);file_open=false;
    FRESULT r=hy_sd_bind()==SD_OK?f_mount(&filesystem,"",1):FR_DISK_ERR;
    if(r==FR_OK)r=hy_playlist_scan();
    if(r!=FR_OK) {
        (void)f_mount(0,"",0);hy_list.count=0;
        hy_player_error=100u+(uint32_t)r;hy_player_state=HY_PLAYER_MEDIA_ERROR;retry_locked=true;return false;
    }
    unsigned selected=0;bool found_path=false;
    for(unsigned i=0;i<hy_list.count;i++)if(same_path(hy_list.paths[i],hy_player_path)){selected=i;found_path=true;break;}
    hy_selected_index=selected;
    if(identity_valid&&found_path) {
        media_identity candidate;
        r=f_open(&file,hy_player_path,FA_READ);file_open=r==FR_OK;
        if(r==FR_OK)r=identify(&candidate,0);
        if(r==FR_OK&&candidate.bytes==identity.bytes&&candidate.head==identity.head&&candidate.tail==identity.tail) {
            r=f_lseek(&file,read_offset);
            if(r!=FR_OK||f_tell(&file)!=read_offset) {
                media_lost(100u+(r==FR_OK?FR_INT_ERR:(uint32_t)r));
                hy_player_state=HY_PLAYER_MEDIA_ERROR;retry_locked=true;return false;
            }
            /* A failed read only wrote beyond audio.have; no bytes from it
             * were accepted. Seek to the last successful read and retry. */
            hy_audio.error=0;media_active=true;hy_media_restored++;
            hy_player_error=0;hy_player_state=hy_audio.finished?HY_PLAYER_DRAINING:HY_PLAYER_FILLING;return true;
        }
        if(file_open)(void)f_close(&file);
        file_open=false;
        if(r!=FR_OK) {
            (void)f_mount(0,"",0);hy_list.count=0;
            hy_player_error=100u+(uint32_t)r;hy_player_state=HY_PLAYER_MEDIA_ERROR;retry_locked=true;return false;
        }
    }
    if(!hy_pcm_clear()){fail(AF_INTERNAL);return false;}
    if(!open_selected()) {
        if(hy_player_state!=HY_PLAYER_ERROR){hy_player_state=HY_PLAYER_MEDIA_ERROR;retry_locked=true;}
        return false;
    }
    media_active=true;hy_media_restarted++;hy_player_error=0;return true;
}
static bool activate(void) {
    if(!volume()||!mute(hy_volume_half_db== -127))return false;
    bool ok=hy_pcm_mode==HY_PCM_PAUSED?hy_pcm_resume():hy_pcm_enable();
    if(!ok){fail(AF_INTERNAL);return false;}
    started=true;hy_player_state=hy_audio.finished?HY_PLAYER_DRAINING:HY_PLAYER_RUNNING;return true;
}
void hy_player_service(void) {
    if(hy_player_state==HY_PLAYER_ERROR)return;
    if(hy_stream.state!=HY_STREAM_RUNNING){fail(AF_IO);return;}
    if(!media_service())return;
    if(hy_player_state==HY_PLAYER_SWITCHING) {
        if(hy_pcm_mode!=HY_PCM_SILENCE&&hy_pcm_mode!=HY_PCM_PAUSED) {(void)hy_pcm_request_silence();return;}
        if(!mute(true))return;
        if(file_open) {
            FRESULT r=f_close(&file);
            if(r!=FR_OK){media_lost(100u+(uint32_t)r);return;}
        }
        file_open=false;
        if(!hy_pcm_clear()){fail(AF_INTERNAL);return;}
        if(!open_selected())return;
        hy_pcm_pump();if(!media_active||hy_player_state==HY_PLAYER_ERROR)return;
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
        if(!media_active||hy_player_state==HY_PLAYER_ERROR||!activate())return;
    }
    if(!volume())return;
    if(hy_pcm_mode==HY_PCM_FEED&&!mute(hy_volume_half_db== -127))return;
    hy_pcm_pump();
    if(hy_player_state==HY_PLAYER_DRAINING&&hy_pcm_mode==HY_PCM_SILENCE) {
        if(!mute(true))return;
        hy_tracks_completed++;hy_selected_index=hy_playlist_step(hy_selected_index,1);
        select_path();
        hy_player_state=HY_PLAYER_SWITCHING;
    }
}
