/* SPDX-License-Identifier: BSD-3-Clause */
#include "player.h"
#include "stream.h"
#include "codec_target.h"
audio_file hy_audio;
volatile uint32_t hy_player_state,hy_player_error;
char hy_player_path[1024]="/TRACK.MP3";
static FATFS filesystem;
static FIL file;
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
bool hy_player_open(void) {
    hy_player_state=HY_PLAYER_FILLING;hy_player_error=0;
    FRESULT result=f_mount(&filesystem,"",1);
    if(result==FR_OK)result=f_open(&file,hy_player_path,FA_READ);
    if(result!=FR_OK){fail(100u+(uint32_t)result);return false;}
    const af_io io={0,read_file,emit};
    if(!af_init(&hy_audio,&io)){fail(AF_INTERNAL);return false;}
    return true;
}
void hy_pcm_pump(void) {
    if(hy_player_state==HY_PLAYER_DRAINING||hy_player_state==HY_PLAYER_DONE||hy_player_state==HY_PLAYER_ERROR)return;
    if(hy_stream.state!=HY_STREAM_RUNNING){fail(AF_IO);return;}
    while(hy_pcm_queue_count(&hy_pcm)<HY_PCM_BLOCKS) {
        unsigned result=af_step(&hy_audio);
        if(result==AF_ERROR){fail(hy_audio.error);return;}
        if(result==AF_DONE){hy_pcm_end();hy_player_state=HY_PLAYER_DRAINING;return;}
        if(result==AF_BLOCKED)return;
    }
}
bool hy_player_finish(void) {
    if(hy_player_state!=HY_PLAYER_DRAINING||hy_pcm_mode!=HY_PCM_SILENCE)return false;
    FRESULT close=f_close(&file);
    if(close!=FR_OK){fail(100u+(uint32_t)close);return false;}
    if(aic3206_stop(&hy_codec)!=AIC_OK){fail(AF_IO);return false;}
    hy_stream_abort(0);hy_stream.state=HY_STREAM_STOPPED;
    hy_player_state=HY_PLAYER_DONE;return true;
}
