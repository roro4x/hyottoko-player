/* SPDX-License-Identifier: BSD-3-Clause */
#include "ff.h"
#include "diskio.h"
#include "sd_target.h"
#include <string.h>
_Static_assert(FF_FS_READONLY==1&&FF_FS_EXFAT==0&&FF_MAX_SS==512&&FF_MIN_SS==512,"FAT read-only disk contract");
/* FAT BPB sectors-per-cluster is a power-of-two byte, at most128.
 * FatFs clips direct reads at cluster boundary. */
#define MAX_SECTORS 128u
DSTATUS disk_status(BYTE drive) {
    if(drive||!hy_sd_card.hal.present)return STA_NOINIT;
    if(!hy_sd_card.hal.present(hy_sd_card.hal.ctx)) {
        hy_sd_card.ready=false;hy_sd_card.sector_count=0;hy_sd_card.requested_hz=0;
        return STA_NOINIT|STA_NODISK|STA_PROTECT;
    }
    return STA_PROTECT|(hy_sd_card.ready?0:STA_NOINIT);
}
DSTATUS disk_initialize(BYTE drive) {
    DSTATUS status=disk_status(drive);
    if(drive||status&STA_NODISK||!hy_sd_card.hal.present)return status;
    if(status&STA_NOINIT)(void)sd_card_initialize(&hy_sd_card);
    return disk_status(drive);
}
DRESULT disk_read(BYTE drive,BYTE *buffer,LBA_t sector,UINT count) {
    if(!buffer||!count||count>MAX_SECTORS)return RES_PARERR;
    memset(buffer,0,(size_t)count*512);
    if(drive)return RES_PARERR;
    if(disk_status(drive)&STA_NOINIT)return RES_NOTRDY;
    if((uint64_t)sector+count>hy_sd_card.sector_count)return RES_PARERR;
    for(UINT i=0;i<count;i++) {
        sd_result result=sd_card_read(&hy_sd_card,(uint32_t)sector+i,buffer+512*i);
        if(result!=SD_OK) {
            memset(buffer,0,(size_t)count*512);
            return result==SD_NOT_PRESENT?RES_NOTRDY:result==SD_RANGE?RES_PARERR:RES_ERROR;
        }
    }
    return RES_OK;
}
DRESULT disk_ioctl(BYTE drive,BYTE command,void *buffer) {
    if(drive)return RES_PARERR;
    if(disk_status(drive)&STA_NOINIT)return RES_NOTRDY;
    if(command==CTRL_SYNC)return RES_OK;
    if(!buffer)return RES_PARERR;
    switch(command) {
    case GET_SECTOR_COUNT:
        if(hy_sd_card.sector_count>UINT32_MAX)return RES_PARERR;
        *(LBA_t *)buffer=(LBA_t)hy_sd_card.sector_count;return RES_OK;
    case GET_SECTOR_SIZE:*(WORD *)buffer=512;return RES_OK;
    case GET_BLOCK_SIZE:*(DWORD *)buffer=1;return RES_OK;
    default:return RES_PARERR;
    }
}
