/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_FS_PROBE_H
#define HY_FS_PROBE_H
#include "ff.h"
extern char hy_fs_path[1024];
extern volatile uint32_t hy_fs_result,hy_fs_bytes,hy_fs_fnv,hy_fs_entries,hy_fs_kind;
FRESULT hy_fs_probe(void);
#endif
