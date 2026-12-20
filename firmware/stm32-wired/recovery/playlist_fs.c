/* SPDX-License-Identifier: BSD-3-Clause */
#include "playlist_fs.h"
#include <string.h>
hy_playlist hy_list;
#if defined(__arm__)
#define HY_BANK2 __attribute__((section(".playlist_sram2"),aligned(4)))
#else
#define HY_BANK2
#endif
static union {uint32_t words[16384];char paths[64][HY_PATH_BYTES];} bank2 HY_BANK2;
static char bank1[64][HY_PATH_BYTES];
static DIR directories[9];
static FILINFO entry;
static char walk[HY_PATH_BYTES];
static unsigned lengths[9];
static int compare(const char *a,const char *b) {
    while(*a&&*a==*b){a++;b++;}
    return (unsigned char)*a-(unsigned char)*b;
}
static bool mp3(const char *s) {
    size_t n=strlen(s);if(n<4)return false;
    return s[n-4]=='.'&&(s[n-3]=='m'||s[n-3]=='M')&&(s[n-2]=='p'||s[n-2]=='P')&&s[n-1]=='3';
}
unsigned hy_playlist_step(unsigned current,int direction) {
    if(!hy_list.count)return 0;
    current%=hy_list.count;
    return direction<0?(current?current-1:hy_list.count-1):(current+1)%hy_list.count;
}
FRESULT hy_playlist_scan(void) {
    hy_list.count=0;
    /* SRAM2 is NOLOAD. Word writes initialize every parity-protected word
     * before any char path is read; vendor startup only clears SRAM1 BSS. */
    volatile uint32_t *initial=bank2.words;
    for(unsigned i=0;i<16384;i++)initial[i]=0;
    unsigned depth=0;walk[0]='/';walk[1]=0;lengths[0]=1;
    FRESULT result=f_opendir(&directories[0],walk);if(result!=FR_OK)return result;
    for(;;) {
        result=f_readdir(&directories[depth],&entry);
        if(result!=FR_OK)break;
        if(!entry.fname[0]) {
            result=f_closedir(&directories[depth]);if(result!=FR_OK)break;
            if(!depth)break;
            depth--;walk[lengths[depth]]=0;continue;
        }
        if(entry.fname[0]=='.'&&(!entry.fname[1]||(entry.fname[1]=='.'&&!entry.fname[2])))continue;
        unsigned base=lengths[depth];size_t n=strlen(entry.fname);unsigned slash=base>1;
        if(base+slash+n>=sizeof(walk)){result=FR_NOT_ENOUGH_CORE;break;}
        if(slash)walk[base]='/';
        memcpy(walk+base+slash,entry.fname,n+1);
        if(entry.fattrib&AM_DIR) {
            if(depth==8){result=FR_NOT_ENOUGH_CORE;break;}
            result=f_opendir(&directories[depth+1],walk);if(result!=FR_OK)break;
            depth++;lengths[depth]=base+slash+(unsigned)n;
        } else {
            if(mp3(entry.fname)) {
                if(hy_list.count==HY_TRACKS){result=FR_NOT_ENOUGH_CORE;break;}
                unsigned index=hy_list.count;char *dst=index<64?bank2.paths[index]:bank1[index-64];
                memcpy(dst,walk,base+slash+n+1);hy_list.paths[index]=dst;hy_list.count++;
            }
            walk[base]=0;
        }
    }
    if(result!=FR_OK) {
        for(unsigned i=0;i<=depth;i++)(void)f_closedir(&directories[i]);
        hy_list.count=0;return result;
    }
    for(unsigned i=1;i<hy_list.count;i++) {
        const char *key=hy_list.paths[i];unsigned j=i;
        while(j&&compare(hy_list.paths[j-1],key)>0){hy_list.paths[j]=hy_list.paths[j-1];j--;}
        hy_list.paths[j]=key;
    }
    return hy_list.count?FR_OK:FR_NO_FILE;
}
