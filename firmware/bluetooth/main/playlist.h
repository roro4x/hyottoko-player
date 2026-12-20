/* SPDX-License-Identifier: BSD-3-Clause */
#pragma once
#include <stddef.h>
#define PLAYLIST_MAX_TRACKS 128u
#define PLAYLIST_PATH_BYTES 256u
#define PLAYLIST_MAX_DEPTH 8u
typedef struct {
 char *paths[PLAYLIST_MAX_TRACKS];
 size_t count;
} playlist;
typedef enum {PLAYLIST_OK,PLAYLIST_IO,PLAYLIST_LIMIT,PLAYLIST_EMPTY,PLAYLIST_NO_MEMORY} playlist_result;
/* Zero-initialize before first use. Owns path allocations; clear after use.
 * Read-only recursive snapshot, bytewise sort. No partial list on error. */
playlist_result playlist_scan(playlist *list,const char *root);
void playlist_clear(playlist *list);
size_t playlist_step(size_t current,size_t count,int direction);
