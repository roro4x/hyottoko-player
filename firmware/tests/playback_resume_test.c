/* SPDX-License-Identifier: BSD-3-Clause */
#include "playback_resume.h"
#include "audio_output.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>
static playback_resume_point example(void){
    playback_resume_point p={.file_bytes=1000000,.head_crc=123,.tail_crc=456,.offset=0};
    strcpy(p.path,"/sdcard/music/日本語/B.mp3");return p;
}
static void reseal(uint8_t *blob){
    uint32_t crc=playback_resume_crc(blob,PLAYBACK_RESUME_BYTES-4);
    for(unsigned i=0;i<4;i++)blob[PLAYBACK_RESUME_BYTES-4+i]=(uint8_t)(crc>>(8*i));
}
static void encoding(void){
    assert(playback_resume_crc("123456789",9)==0xcbf43926u);
    playback_resume_point p=example(),decoded;uint8_t blob[PLAYBACK_RESUME_BYTES];
    p.offset=12345;assert(playback_resume_encode(&p,blob));assert(playback_resume_decode(&decoded,blob,sizeof(blob)));
    assert(playback_resume_same_file(&p,&decoded)&&decoded.offset==12345);
    for(unsigned i=0;i<sizeof(blob);i++){
        blob[i]^=1;assert(!playback_resume_decode(&decoded,blob,sizeof(blob)));blob[i]^=1;
    }
    assert(!playback_resume_decode(&decoded,blob,sizeof(blob)-1));
    uint8_t invalid[PLAYBACK_RESUME_BYTES];memcpy(invalid,blob,sizeof(invalid));
    memset(invalid+20,'x',PLAYLIST_PATH_BYTES);reseal(invalid);assert(!playback_resume_decode(&decoded,invalid,sizeof(invalid)));
    memcpy(invalid,blob,sizeof(invalid));invalid[20]='x';reseal(invalid);assert(!playback_resume_decode(&decoded,invalid,sizeof(invalid)));
    memcpy(invalid,blob,sizeof(invalid));memset(invalid+4,0,4);reseal(invalid);assert(!playback_resume_decode(&decoded,invalid,sizeof(invalid)));
    memcpy(invalid,blob,sizeof(invalid));memset(invalid+16,0xff,4);reseal(invalid);assert(!playback_resume_decode(&decoded,invalid,sizeof(invalid)));
    memset(p.path,'x',sizeof(p.path));assert(!playback_resume_encode(&p,blob));
    p=example();p.offset=p.file_bytes;assert(!playback_resume_encode(&p,blob));
    p=example();p.path[0]='x';assert(!playback_resume_encode(&p,blob));
    p=example();decoded=p;decoded.head_crc++;assert(!playback_resume_same_file(&p,&decoded));
    decoded=p;decoded.tail_crc++;assert(!playback_resume_same_file(&p,&decoded));
    decoded=p;decoded.file_bytes++;assert(!playback_resume_same_file(&p,&decoded));
    decoded=p;decoded.path[5]='X';assert(!playback_resume_same_file(&p,&decoded));
}
static void consumer_progress(bool wrap){
    bt_pcm_ring q;bt_pcm_init(&q);
    uint32_t origin=wrap?UINT32_MAX-1000u:0;
    atomic_store(&q.read,origin);atomic_store(&q.write,origin);
    playback_resume_point p=example(),out;playback_resume_tracker t;playback_resume_begin(&t,&p,&q);
    int16_t pcm[1152*2]={0};uint8_t bytes[1152*4];
    assert(bt_pcm_push(&q,pcm,1152,2)==1152);playback_resume_anchor(&t,100,atomic_load(&q.write));
    assert(!playback_resume_poll(&t,&q,&out));/* predecoded is not consumed */
    assert(bt_pcm_read(&q,bytes,1152)==1152);assert(playback_resume_poll(&t,&q,&out)&&out.offset==0);
    uint32_t delivered=1152;
    for(unsigned i=1;i<150;i++){
        assert(bt_pcm_push(&q,pcm,1152,2)==1152);
        playback_resume_anchor(&t,delivered,atomic_load(&q.write));
        assert(bt_pcm_read(&q,bytes,1152)==1152);delivered+=1152;
        if(playback_resume_poll(&t,&q,&out)&&out.offset)assert(out.offset+1152u+PLAYBACK_RESUME_REPLAY_FRAMES<=delivered);
    }
    assert(out.offset>0);uint32_t safe=t.safe.offset;
    /* A flushed queue cursor jumps, but that is not output consumption. */
    for(unsigned i=0;i<6;i++)assert(bt_pcm_push(&q,pcm,1152,2)==1152);
    bt_pcm_flush(&q);assert(!playback_resume_poll(&t,&q,&out));assert(t.safe.offset==safe&&t.count==0);
    assert(!playback_resume_poll(&t,&q,&out));
    assert(bt_pcm_push(&q,pcm,1152,2)==1152);assert(bt_pcm_read(&q,bytes,1152)==1152);
    assert(playback_resume_poll(&t,&q,&out)&&out.offset==safe);
    /* During the odd phase of a flush, no snapshot may be published. */
    atomic_fetch_add(&q.flush_version,1);atomic_fetch_add(&q.read,10);
    assert(!playback_resume_poll(&t,&q,&out));atomic_fetch_add(&q.flush_version,1);
    assert(!playback_resume_poll(&t,&q,&out)&&t.safe.offset==safe);
    /* Paused and offline renderer calls freeze the cursor and checkpoint. */
    audio_output output;audio_output_init(&output,&q);
    audio_output_render(&output,bytes,1152);assert(!playback_resume_poll(&t,&q,&out));
    audio_output_online(&output,true);audio_output_pause(&output,true);
    audio_output_render(&output,bytes,1152);assert(!playback_resume_poll(&t,&q,&out));
}
static void persistence(void){
    playback_resume_store s;playback_resume_point p=example();uint32_t start=UINT32_MAX-10000u;
    playback_resume_store_init(&s,NULL,0,start);unsigned writes=0;
    for(uint32_t elapsed=0;elapsed<=300000;elapsed+=100){
        p.offset=elapsed;playback_resume_store_offer(&s,&p,start+elapsed);
        if(playback_resume_store_due(&s,start+elapsed)){
            if(writes)assert(elapsed>=2000u+(writes*30000u));
            playback_resume_store_result(&s,true,start+elapsed);writes++;
        }
    }
    assert(writes==10);/* 2s first checkpoint, then at most once every 30s */
    playback_resume_point saved;assert(playback_resume_decode(&saved,s.saved,sizeof(s.saved)));
    uint32_t now=500000;strcpy(p.path,"/sdcard/music/other.mp3");
    playback_resume_store_offer(&s,&p,now);
    assert(!playback_resume_store_due(&s,now+1999));assert(playback_resume_store_due(&s,now+2000));
    playback_resume_store_result(&s,false,now+2000);assert(s.error&&s.dirty);
    playback_resume_store_soon(&s,now+2100);/* user pause cannot flood failed NVS */
    /* If playback returns to the previously saved point after a failed
     * commit, the retry must replace the stale failed pending blob. */
    playback_resume_store_offer(&s,&saved,now+2100);
    assert(!playback_resume_store_due(&s,now+31999));assert(playback_resume_store_due(&s,now+32000));
    playback_resume_point pending;assert(playback_resume_decode(&pending,s.pending,sizeof(s.pending)));
    assert(playback_resume_same_file(&pending,&saved)&&pending.offset==saved.offset);
    playback_resume_store_result(&s,true,now+32000);assert(!s.error&&!s.dirty);
    playback_resume_store_offer(&s,&saved,now+33000);assert(!s.dirty);
    saved.offset++;playback_resume_store_offer(&s,&saved,now+33000);
    playback_resume_store_soon(&s,now+33000);
    assert(!playback_resume_store_due(&s,now+34999));assert(playback_resume_store_due(&s,now+35000));
    /* A slow same-file restart arrives after the user-action hint already
     * saved an old point. It still gets a fresh 2s debounce on arrival. */
    p=example();p.offset=500;assert(playback_resume_encode(&p,s.saved));
    uint8_t old[PLAYBACK_RESUME_BYTES];memcpy(old,s.saved,sizeof(old));
    playback_resume_store_init(&s,old,sizeof(old),0);
    p.offset=600;playback_resume_store_offer(&s,&p,100);playback_resume_store_soon(&s,100);
    assert(playback_resume_store_due(&s,2100));playback_resume_store_result(&s,true,2100);
    p.offset=0;playback_resume_store_offer(&s,&p,6000);
    assert(!playback_resume_store_due(&s,7999));assert(playback_resume_store_due(&s,8000));
}
int main(void){encoding();consumer_progress(false);consumer_progress(true);persistence();puts("Resume: versioned CRC record, file identity, consumed-PCM lag, wrap, flush/paused/offline exclusion, bounded writes and failed-commit latest-point retry PASS");}
