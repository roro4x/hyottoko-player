/* SPDX-License-Identifier: BSD-3-Clause */
#include "playback_resume.h"
#include <string.h>
#include <limits.h>
_Static_assert(PLAYBACK_RESUME_BYTES==280,"version 1 record size");
uint32_t playback_resume_crc(const void *data,size_t size){
    const uint8_t *p=data;uint32_t crc=UINT32_MAX;
    for(size_t i=0;i<size;i++){
        crc^=p[i];for(unsigned b=0;b<8;b++)crc=(crc>>1)^((0u-(crc&1u))&0xedb88320u);
    }
    return ~crc;
}
static uint32_t get32(const uint8_t *p){return (uint32_t)p[0]|(uint32_t)p[1]<<8|(uint32_t)p[2]<<16|(uint32_t)p[3]<<24;}
static void put32(uint8_t *p,uint32_t n){for(unsigned i=0;i<4;i++)p[i]=(uint8_t)(n>>(8*i));}
static bool valid(const playback_resume_point *p){
    return p&&p->file_bytes&&p->file_bytes<=INT32_MAX&&p->offset<p->file_bytes&&p->path[0]=='/'&&memchr(p->path,0,sizeof(p->path));
}
bool playback_resume_encode(const playback_resume_point *p,uint8_t blob[PLAYBACK_RESUME_BYTES]){
    if(!blob||!valid(p))return false;
    memset(blob,0,PLAYBACK_RESUME_BYTES);memcpy(blob,"HYR1",4);
    put32(blob+4,p->file_bytes);put32(blob+8,p->head_crc);put32(blob+12,p->tail_crc);put32(blob+16,p->offset);
    memcpy(blob+20,p->path,strlen(p->path));
    put32(blob+PLAYBACK_RESUME_BYTES-4,playback_resume_crc(blob,PLAYBACK_RESUME_BYTES-4));return true;
}
bool playback_resume_decode(playback_resume_point *point,const uint8_t *blob,size_t size){
    if(!point||!blob||size!=PLAYBACK_RESUME_BYTES||memcmp(blob,"HYR1",4)||
        get32(blob+size-4)!=playback_resume_crc(blob,size-4))return false;
    playback_resume_point p={.file_bytes=get32(blob+4),.head_crc=get32(blob+8),.tail_crc=get32(blob+12),.offset=get32(blob+16)};
    memcpy(p.path,blob+20,sizeof(p.path));if(!valid(&p))return false;
    /* A canonical record has only zero bytes after the terminating NUL. */
    size_t length=strlen(p.path);
    for(size_t i=length;i<sizeof(p.path);i++)if(p.path[i])return false;
    *point=p;return true;
}
bool playback_resume_same_file(const playback_resume_point *a,const playback_resume_point *b){
    return valid(a)&&valid(b)&&a->file_bytes==b->file_bytes&&a->head_crc==b->head_crc&&a->tail_crc==b->tail_crc&&strcmp(a->path,b->path)==0;
}
void playback_resume_begin(playback_resume_tracker *t,const playback_resume_point *p,const bt_pcm_ring *q){
    memset(t,0,sizeof(*t));t->safe=*p;
    t->last_read=atomic_load_explicit(&q->read,memory_order_acquire);t->last_report=t->last_read;
    t->flush_version=atomic_load_explicit(&q->flush_version,memory_order_acquire);
}
void playback_resume_anchor(playback_resume_tracker *t,uint32_t offset,uint32_t end){
    if(offset>=t->safe.file_bytes)return;
    if(t->count==PLAYBACK_RESUME_ANCHORS){t->head=(t->head+1)%PLAYBACK_RESUME_ANCHORS;t->count--;}
    unsigned slot=(t->head+t->count)%PLAYBACK_RESUME_ANCHORS;
    t->anchors[slot].offset=offset;t->anchors[slot].end=end;t->count++;
}
bool playback_resume_poll(playback_resume_tracker *t,const bt_pcm_ring *q,playback_resume_point *point){
    /* Flush uses an odd/even sequence around its cursor jump. Ordinary reads
     * may advance concurrently, but a flush must never mature old anchors. */
    uint32_t version=atomic_load_explicit(&q->flush_version,memory_order_acquire);
    if(version&1u)return false;
    uint32_t read=atomic_load_explicit(&q->read,memory_order_acquire);
    if(version!=atomic_load_explicit(&q->flush_version,memory_order_acquire))return false;
    if(version!=t->flush_version){
        t->flush_version=version;t->head=0;t->count=0;
        t->last_read=read;t->last_report=read;t->reported=false;return false;
    }
    if(read==t->last_read)return false;
    t->last_read=read;
    while(t->count){
        uint32_t elapsed=read-t->anchors[t->head].end;
        if(elapsed>=0x80000000u||elapsed<PLAYBACK_RESUME_REPLAY_FRAMES)break;
        t->safe.offset=t->anchors[t->head].offset;
        t->head=(t->head+1)%PLAYBACK_RESUME_ANCHORS;t->count--;
    }
    if(t->reported&&(uint32_t)(read-t->last_report)<4410u)return false;
    t->reported=true;t->last_report=read;*point=t->safe;return true;
}
void playback_resume_store_init(playback_resume_store *s,const uint8_t *saved,size_t size,uint32_t now){
    memset(s,0,sizeof(*s));playback_resume_point p;
    if(playback_resume_decode(&p,saved,size))memcpy(s->saved,saved,PLAYBACK_RESUME_BYTES);
    s->due_at=now+30000u;
}
void playback_resume_store_offer(playback_resume_store *s,const playback_resume_point *p,uint32_t now){
    uint8_t blob[PLAYBACK_RESUME_BYTES];if(!playback_resume_encode(p,blob))return;
    if(!memcmp(blob,s->saved,sizeof(blob))&&!s->error){s->dirty=false;return;}
    const uint8_t *previous=s->dirty?s->pending:s->saved;
    /* Identity excludes the offset at bytes 16..19 and final record CRC. */
    bool new_file=memcmp(blob,previous,16)||memcmp(blob+20,previous+20,PLAYLIST_PATH_BYTES);
    bool rewind=!new_file&&get32(blob+16)<get32(previous+16);
    /* Qualifying a selection can take longer than the caller's hint window.
     * A same-file restart must get its own debounce when its point arrives. */
    if((new_file||rewind)&&!s->error)s->due_at=now+2000u;
    memcpy(s->pending,blob,sizeof(blob));s->dirty=true;
}
bool playback_resume_store_due(const playback_resume_store *s,uint32_t now){return s->dirty&&(int32_t)(now-s->due_at)>=0;}
void playback_resume_store_soon(playback_resume_store *s,uint32_t now){
    uint32_t sooner=now+2000u;
    if(!s->error&&(int32_t)(sooner-s->due_at)<0)s->due_at=sooner;
}
void playback_resume_store_result(playback_resume_store *s,bool success,uint32_t now){
    s->error=!success;
    if(success){memcpy(s->saved,s->pending,sizeof(s->saved));s->dirty=false;}
    s->due_at=now+30000u;
}
