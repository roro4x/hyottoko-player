/* SPDX-License-Identifier: BSD-3-Clause */
#include "audio_file.h"
#include <string.h>
static unsigned error(audio_file *s,uint32_t reason){s->error=reason;return AF_ERROR;}
bool af_init(audio_file *s,const af_io *io) {
    if(!s||!io||!io->read||!io->emit)return false;
    memset(s,0,sizeof(*s));s->io=*io;mp3dec_init(&s->decoder);return true;
}
unsigned af_step(audio_file *s) {
    if(!s||!s->io.read||!s->io.emit)return AF_ERROR;
    if(s->error)return AF_ERROR;
    if(s->finished)return AF_DONE;
    bool drained=s->converter_ready&&sample_rate_finished(&s->converter);
    if(s->pending_frames==256||(drained&&s->pending_frames)) {
        if(!s->io.emit(s->io.ctx,s->pending,(unsigned)s->pending_frames))return AF_BLOCKED;
        s->output_total+=s->pending_frames;s->pending_frames=0;return AF_PROGRESS;
    }
    if(s->decoded_pos<s->decoded_frames) {
        size_t consumed=0;
        size_t produced=sample_rate_process(&s->converter,s->decoded+s->decoded_pos*s->converter.channels,
            s->decoded_frames-s->decoded_pos,&consumed,s->pending+2*s->pending_frames,256-s->pending_frames,false);
        if(!consumed&&!produced)return error(s,AF_INTERNAL);
        s->decoded_pos+=consumed;s->pending_frames+=produced;return AF_PROGRESS;
    }
    if(!s->eof&&(s->have<8192||s->need_input)) {
        size_t got=0,capacity=sizeof(s->input)-s->have;
        if(!capacity)return error(s,AF_FORMAT);
        if(!s->io.read(s->io.ctx,s->input+s->have,capacity,&got))return error(s,AF_IO);
        if(got>capacity)return error(s,AF_INTERNAL);
        s->have+=got;s->eof=!got;s->need_input=false;return AF_PROGRESS;
    }
    if(s->have) {
        mp3dec_frame_info_t info={0};
        int frames=mp3dec_decode_frame(&s->decoder,s->input,(int)s->have,s->decoded,&info);
        if(info.frame_bytes<0||(size_t)info.frame_bytes>s->have)return error(s,AF_INTERNAL);
        if(!info.frame_bytes) {
            if(!s->eof) {s->need_input=true;return AF_PROGRESS;}
            s->skipped_bytes+=(uint32_t)s->have;s->have=0;
        } else {
            s->have-=(size_t)info.frame_bytes;memmove(s->input,s->input+info.frame_bytes,s->have);
            if(frames) {
                if(frames>1152||frames<0||info.layer!=3)return error(s,AF_FORMAT);
                if(!s->converter_ready) {
                    if(!sample_rate_init(&s->converter,(unsigned)info.hz,(unsigned)info.channels))return error(s,AF_FORMAT);
                    s->converter_ready=true;
                } else if(s->converter.rate!=(unsigned)info.hz||s->converter.channels!=(unsigned)info.channels)
                    return error(s,AF_FORMAT_CHANGE);
                s->decoded_frames=(size_t)frames;s->decoded_pos=0;s->decoded_total+=(unsigned)frames;
            } else s->skipped_bytes+=(uint32_t)info.frame_bytes;
            return AF_PROGRESS;
        }
    }
    if(!s->converter_ready||!s->decoded_total)return error(s,AF_FORMAT);
    size_t consumed=0;
    s->pending_frames+=sample_rate_process(&s->converter,NULL,0,&consumed,
        s->pending+2*s->pending_frames,256-s->pending_frames,true);
    if(sample_rate_finished(&s->converter)&&!s->pending_frames) {s->finished=true;return AF_DONE;}
    return AF_PROGRESS;
}
