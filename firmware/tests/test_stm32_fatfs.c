/* SPDX-License-Identifier: BSD-3-Clause */
#include "ff.h"
#include "diskio.h"
#include "sd_target.h"
#include "fixture_paths.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
sd_card hy_sd_card;
static FILE *image;
static bool inserted=true;
static uint32_t reads,fail_lba=UINT32_MAX;
static bool corrupt_fat_size;
static bool present(void *ctx){(void)ctx;return inserted;}
sd_result sd_card_initialize(sd_card *c) {
    c->ready=inserted;if(!inserted)return SD_NOT_PRESENT;
    assert(!fseek(image,0,SEEK_END));c->sector_count=(uint64_t)ftell(image)/512;return SD_OK;
}
sd_result sd_card_read(sd_card *c,uint32_t lba,uint8_t out[512]) {
    memset(out,0,512);
    if(!inserted){c->ready=false;c->sector_count=0;return SD_NOT_PRESENT;}
    if(!c->ready)return SD_PROTOCOL;
    reads++;
    if(lba==fail_lba){c->ready=false;c->sector_count=0;return SD_IO;}
    if(lba>=c->sector_count)return SD_RANGE;
    assert(!fseek(image,(long)lba*512,SEEK_SET));assert(fread(out,1,512,image)==512);
    if(corrupt_fat_size&&!memcmp(out+82,"FAT32   ",8)) {out[36]=0;out[37]=0;out[38]=32;out[39]=0;}
    return SD_OK;
}
static void zero(const uint8_t *p,size_t n){while(n--)assert(!*p++);}
int main(int argc,char **argv) {
    assert(argc==2);image=fopen(argv[1],"rb");assert(image);
    memset(&hy_sd_card,0,sizeof(hy_sd_card));hy_sd_card.hal.present=present;
    FATFS fs;FIL file;DIR dir;FILINFO info;uint8_t data[1024];UINT got;
    assert(f_mount(&fs,"",1)==FR_OK);
    unsigned count=0;assert(f_opendir(&dir,"/")==FR_OK);
    while(f_readdir(&dir,&info)==FR_OK&&info.fname[0])count++;
    assert(count==4&&f_closedir(&dir)==FR_OK);
    for(unsigned path=0;path<4;path++) {
        assert(f_stat(fixture_paths[path],&info)==FR_OK&&info.fsize==FIXTURE_BYTES);
        assert(f_open(&file,fixture_paths[path],FA_READ)==FR_OK&&f_size(&file)==FIXTURE_BYTES);
        uint32_t fnv=2166136261u,bytes=0;
        for(;;) {
            assert(f_read(&file,data,sizeof(data),&got)==FR_OK);
            for(unsigned i=0;i<got;i++)fnv=(fnv^data[i])*16777619u;
            bytes+=got;if(!got)break;
        }
        assert(bytes==FIXTURE_BYTES&&fnv==FIXTURE_FNV&&f_eof(&file));
        assert(f_lseek(&file,513)==FR_OK&&f_tell(&file)==513);
        assert(f_read(&file,data,17,&got)==FR_OK&&got==17);
        FILE *payload=fopen("firmware/fixtures/stereo44100_128.mp3","rb");assert(payload);
        uint8_t expected[17];assert(!fseek(payload,513,SEEK_SET)&&fread(expected,1,17,payload)==17);fclose(payload);
        assert(!memcmp(data,expected,17));
        assert(f_lseek(&file,FIXTURE_BYTES+100)==FR_OK&&f_tell(&file)==FIXTURE_BYTES);
        assert(f_read(&file,data,17,&got)==FR_OK&&got==0&&f_close(&file)==FR_OK);
    }
    assert(f_open(&file,"/MISSING.MP3",FA_READ)==FR_NO_FILE);
    LBA_t sectors;assert(disk_ioctl(0,GET_SECTOR_COUNT,&sectors)==RES_OK);
    memset(data,0xa5,sizeof(data));assert(disk_read(0,data,sectors,1)==RES_PARERR);zero(data,512);
    fail_lba=1;memset(data,0xa5,sizeof(data));
    assert(disk_read(0,data,0,2)==RES_ERROR);zero(data,sizeof(data));assert(!hy_sd_card.ready);
    assert(disk_read(0,data,0,1)==RES_NOTRDY);zero(data,512);
    fail_lba=UINT32_MAX;assert(f_mount(0,"",0)==FR_OK&&f_mount(&fs,"",1)==FR_OK);
    assert(f_open(&file,fixture_paths[0],FA_READ)==FR_OK);
    inserted=false;assert(f_read(&file,data,512,&got)==FR_INVALID_OBJECT&&got==0);
    assert(disk_status(0)&STA_NODISK);inserted=true;
    assert(f_mount(0,"",0)==FR_OK&&f_mount(&fs,"",1)==FR_OK);
    assert(f_read(&file,data,1,&got)==FR_INVALID_OBJECT);
    assert(f_open(&file,fixture_paths[0],FA_READ)==FR_OK&&f_close(&file)==FR_OK);
    bool fat32=fs.fs_type==FS_FAT32;
    assert(f_mount(0,"",0)==FR_OK);
    if(fat32) {corrupt_fat_size=true;assert(f_mount(&fs,"",1)==FR_NO_FILESYSTEM);assert(f_mount(0,"",0)==FR_OK);}
    fclose(image);
    printf("FAT/LFN/files/seek/EOF/disk-fault/removal/remount PASS; reads=%u\n",reads);return 0;
}
