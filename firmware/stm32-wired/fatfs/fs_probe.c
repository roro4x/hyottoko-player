/* SPDX-License-Identifier: BSD-3-Clause */
#include "fs_probe.h"
char hy_fs_path[1024]="/TRACK.MP3";
volatile uint32_t hy_fs_result,hy_fs_bytes,hy_fs_fnv,hy_fs_entries,hy_fs_kind;
static FATFS filesystem;
static FIL file;
static DIR directory;
static FILINFO info;
static uint8_t buffer[512];
FRESULT hy_fs_probe(void) {
    hy_fs_bytes=0;hy_fs_fnv=2166136261u;hy_fs_entries=0;hy_fs_kind=0;
    FRESULT result=f_mount(&filesystem,"",1);
    if(result!=FR_OK)return result;
    hy_fs_kind=filesystem.fs_type;
    result=f_opendir(&directory,"/");if(result!=FR_OK)return result;
    for(;;) {
        result=f_readdir(&directory,&info);
        if(result!=FR_OK||!info.fname[0])break;
        hy_fs_entries++;
    }
    FRESULT close=f_closedir(&directory);
    if(result!=FR_OK)return result;
    if(close!=FR_OK)return close;
    result=f_open(&file,hy_fs_path,FA_READ);if(result!=FR_OK)return result;
    for(;;) {
        UINT got=0;result=f_read(&file,buffer,sizeof(buffer),&got);
        if(result!=FR_OK)break;
        for(UINT i=0;i<got;i++)hy_fs_fnv=(hy_fs_fnv^buffer[i])*16777619u;
        hy_fs_bytes+=got;if(!got)break;
    }
    close=f_close(&file);return result!=FR_OK?result:close;
}
