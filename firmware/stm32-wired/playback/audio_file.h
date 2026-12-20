/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_AUDIO_FILE_H
#define HY_AUDIO_FILE_H
#include "minimp3.h"
#ifndef HY_AUDIO_RATE_HEADER
#define HY_AUDIO_RATE_HEADER "sample_rate.h"
#endif
#include HY_AUDIO_RATE_HEADER
enum {AF_PROGRESS=1,AF_BLOCKED,AF_DONE,AF_ERROR};
enum {AF_IO=1,AF_FORMAT,AF_FORMAT_CHANGE,AF_INTERNAL};
typedef struct {
    void *ctx;
    /* Read must return a bounded result, got<=capacity; zero means EOF. */
    bool (*read)(void *,uint8_t *,size_t capacity,size_t *got);
    /* False is backpressure: no samples accepted, contents retained. */
    bool (*emit)(void *,const int16_t *,unsigned stereo_frames);
} af_io;
typedef struct {
    af_io io;mp3dec_t decoder;sample_rate converter;
    uint8_t input[16384];int16_t decoded[MINIMP3_MAX_SAMPLES_PER_FRAME],pending[512];
    size_t have,decoded_frames,decoded_pos,pending_frames;
    uint64_t decoded_total,output_total;
    uint32_t error,skipped_bytes;
    bool eof,converter_ready,need_input,finished;
} audio_file;
bool af_init(audio_file *,const af_io *);
/* One bounded foreground operation, never call from an IRQ. DONE means all
 * output was accepted by sink, not that DMA already played it. */
unsigned af_step(audio_file *);
#endif
