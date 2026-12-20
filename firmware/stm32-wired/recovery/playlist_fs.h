/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_PLAYLIST_FS_H
#define HY_PLAYLIST_FS_H
#include "ff.h"
#include <stdbool.h>
#define HY_TRACKS 128u
#define HY_PATH_BYTES 1024u
typedef struct {const char *paths[HY_TRACKS];uint32_t count;} hy_playlist;
extern hy_playlist hy_list;
FRESULT hy_playlist_scan(void);
unsigned hy_playlist_step(unsigned current,int direction);
#endif
