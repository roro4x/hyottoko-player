/* SPDX-License-Identifier: BSD-3-Clause
 * Cortex-M4 sizing experiment only, NOT an STM32 application or memory map.
 * Existing public types and capacities are retained; platform reserves are
 * assumptions to expose the remaining SRAM budget before approving a port.
 */
#include "minimp3.h"
#include "sample_rate.h"
#include "playlist.h"
#include "bt_control.h"
#include "audio_output.h"
#include "playback_resume.h"
#define PROBE __attribute__((used))
PROBE mp3dec_t size_decoder;
PROBE int16_t size_decoded[MINIMP3_MAX_SAMPLES_PER_FRAME];
PROBE sample_rate size_converter;
PROBE int16_t size_converted[256*2];
PROBE uint8_t size_compressed_input[16384];
PROBE bt_pcm_ring size_music_ring;
PROBE playlist size_playlist;
PROBE uint8_t size_playlist_paths[PLAYLIST_MAX_TRACKS*PLAYLIST_PATH_BYTES];
PROBE playback_resume_tracker size_tracker;
PROBE playback_resume_point size_resume_points[3];
PROBE playback_resume_store size_resume_store;
PROBE bt_control size_ui_control;
PROBE audio_output size_renderer;
/* Planned reserves, not measured HAL/RTOS/driver requirements. */
PROBE uint8_t reserve_decoder_stack[32768];
PROBE uint8_t reserve_other_stacks[8192];
PROBE uint8_t reserve_platform_and_heap_metadata[8192];
PROBE uint8_t reserve_stereo_i2s_dma[4096];
PROBE uint8_t reserve_uart_buffers[1280];
PROBE uint8_t reserve_events[3072];
