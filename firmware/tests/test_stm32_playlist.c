/* SPDX-License-Identifier: BSD-3-Clause */
#include "playlist_fs.h"
#include "sd_target.h"
#include "fixture_paths.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
sd_card hy_sd_card;
static FILE *image;static bool inserted=true;static uint32_t fail_lba=UINT32_MAX;
static bool present(void *ctx){(void)ctx;return inserted;}
sd_result sd_card_initialize(sd_card *c){c->ready=inserted;fseek(image,0,SEEK_END);c->sector_count=(uint64_t)ftell(image)/512;return inserted?SD_OK:SD_NOT_PRESENT;}
sd_result sd_card_read(sd_card *c,uint32_t lba,uint8_t out[512]) {
    memset(out,0,512);if(!inserted)return SD_NOT_PRESENT;
    if(lba==fail_lba){c->ready=false;c->sector_count=0;return SD_IO;}
    if(lba>=c->sector_count)return SD_RANGE;
    assert(!fseek(image,(long)lba*512,SEEK_SET)&&fread(out,1,512,image)==512);return SD_OK;
}
int main(int argc,char **argv) {
    assert(argc==2);image=fopen(argv[1],"rb");assert(image);hy_sd_card.hal.present=present;
    FATFS fs;assert(f_mount(&fs,"",1)==FR_OK&&hy_playlist_scan()==FR_OK&&hy_list.count==4);
    unsigned order[]={3,0,1,2};
    for(unsigned i=0;i<4;i++){assert(!strcmp(hy_list.paths[i],fixture_paths[order[i]]));FIL f;assert(f_open(&f,hy_list.paths[i],FA_READ)==FR_OK&&f_size(&f)==FIXTURE_BYTES&&f_close(&f)==FR_OK);}
    assert(strlen(hy_list.paths[3])>700&&hy_playlist_step(0,-1)==3&&hy_playlist_step(3,1)==0);
    inserted=false;assert(hy_playlist_scan()!=FR_OK&&hy_list.count==0);inserted=true;
    assert(f_mount(0,"",0)==FR_OK&&f_mount(&fs,"",1)==FR_OK);
    fail_lba=0;assert(f_mount(0,"",0)==FR_OK&&f_mount(&fs,"",1)==FR_DISK_ERR);
    fclose(image);puts("Static playlist PASS:recursive MP3,bytewise sort,LFN255,wrap,read-only removal failure");return 0;
}
