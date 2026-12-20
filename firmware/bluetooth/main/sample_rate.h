/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_SAMPLE_RATE_H
#define HYOTTOKO_SAMPLE_RATE_H
#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>
/* Single producer only. Output is always interleaved stereo at 44100 Hz.
 * FIR lookahead is 48 input frames. At EOF, zero extension drains exactly
 * ceil(input_frames * 44100 / input_rate) output frames without length drift.
 * Calling with zero output capacity never consumes input.
 */
typedef struct {
    int16_t history[128][2];
    uint64_t input_frames,output_frames,source_index;
    uint32_t rate,phase;
    unsigned channels;
    bool ended;
} sample_rate;
bool sample_rate_init(sample_rate *s,unsigned rate,unsigned channels);
/* end=true only on a zero-input call, after all input has been consumed.
 * Return produced stereo frames; consumed reports accepted input frames.
 * No new input is accepted after end. Reset for each track.
 */
size_t sample_rate_process(sample_rate *s,const int16_t *input,size_t frames,
                          size_t *consumed,int16_t *output,size_t capacity,bool end);
bool sample_rate_finished(const sample_rate *s);
#endif
