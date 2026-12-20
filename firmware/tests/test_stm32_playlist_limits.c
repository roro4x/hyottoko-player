/* SPDX-License-Identifier: BSD-3-Clause */
/* Synthetic directory API tests limits; real FatFs separately tested on images. */
#include "playlist_fs.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned tracks,nesting,path_boundary,open_dirs,fail_after;
FRESULT f_opendir(DIR *dir,const TCHAR *path) {
    unsigned depth=0;
    for(const char *p=path;*p;p++)if(*p=='/')depth++;
    if(path[1]==0)depth=0;
    memset(dir,0,sizeof(*dir));dir->obj.sclust=depth;open_dirs++;return FR_OK;
}
FRESULT f_closedir(DIR *dir) {(void)dir;assert(open_dirs);open_dirs--;return FR_OK;}
FRESULT f_readdir(DIR *dir,FILINFO *info) {
    unsigned depth=dir->obj.sclust,index=dir->dptr++;
    memset(info,0,sizeof(*info));
    if(fail_after&&depth==0&&index==fail_after)return FR_DISK_ERR;
    if(depth<nesting) {
        if(index)return FR_OK;
        info->fattrib=AM_DIR;
        memset(info->fname,'D',path_boundary?255:1);return FR_OK;
    }
    if(index>=tracks)return FR_OK;
    if(path_boundary) {
        unsigned length=path_boundary==1023?254:255;
        memset(info->fname,'T',length-4);memcpy(info->fname+length-4,".mp3",5);
    } else snprintf(info->fname,sizeof(info->fname),"T%03u.%s",tracks-1-index,index%2?"MP3":"mp3");
    return FR_OK;
}
static void setup(unsigned n,unsigned depth,unsigned length,unsigned fail) {
    assert(open_dirs==0);tracks=n;nesting=depth;path_boundary=length;fail_after=fail;
}
int main(void) {
    setup(128,0,0,0);assert(hy_playlist_scan()==FR_OK&&hy_list.count==128&&open_dirs==0);
    for(unsigned i=0;i<128;i++) {
        char name[32];snprintf(name,sizeof(name),"/T%03u.%s",i,(127-i)%2?"MP3":"mp3");
        assert(!strcmp(hy_list.paths[i],name));
    }
    setup(129,0,0,0);assert(hy_playlist_scan()==FR_NOT_ENOUGH_CORE&&hy_list.count==0&&open_dirs==0);
    setup(1,8,0,0);assert(hy_playlist_scan()==FR_OK&&hy_list.count==1&&open_dirs==0);
    setup(1,9,0,0);assert(hy_playlist_scan()==FR_NOT_ENOUGH_CORE&&hy_list.count==0&&open_dirs==0);
    setup(1,3,1023,0);assert(hy_playlist_scan()==FR_OK&&strlen(hy_list.paths[0])==1023&&open_dirs==0);
    setup(1,3,1024,0);assert(hy_playlist_scan()==FR_NOT_ENOUGH_CORE&&hy_list.count==0&&open_dirs==0);
    setup(0,0,0,0);assert(hy_playlist_scan()==FR_NO_FILE&&hy_list.count==0&&open_dirs==0);
    setup(128,0,0,70);assert(hy_playlist_scan()==FR_DISK_ERR&&hy_list.count==0&&open_dirs==0);
    puts("Playlist limits PASS:128/129 tracks,both banks,depth8/9,path1023/1024,empty,I/O failure cleanup");
}
