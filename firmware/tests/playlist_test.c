/* SPDX-License-Identifier: BSD-3-Clause */
#include "playlist.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
static playlist list;
static int fail_after=-1,active_allocations;
void *playlist_test_malloc(size_t bytes){
 if(fail_after==0)return NULL;
 if(fail_after>0)fail_after--;
 void *p=malloc(bytes);if(p)active_allocations++;return p;
}
void playlist_test_free(void *p){if(p)active_allocations--;free(p);}
int main(int argc,char **argv){
 assert(argc==8);
 assert(playlist_scan(&list,argv[1])==PLAYLIST_OK);assert(list.count==5);
 const char *suffix[]={"/A.MP3","/albums/b.Mp3","/albums/c.mp3","/z.mp3","/日本語.mp3"};
 for(unsigned i=0;i<5;i++){
  size_t a=strlen(list.paths[i]),b=strlen(suffix[i]);assert(a>=b);assert(strcmp(list.paths[i]+a-b,suffix[i])==0);
 }
 assert(playlist_step(0,5,-1)==4);assert(playlist_step(4,5,1)==0);
 assert(playlist_step(2,5,-1)==1);assert(playlist_step(2,5,1)==3);
 assert(playlist_step(99,0,1)==0);assert(playlist_step(0,1,-1)==0);
 assert(playlist_scan(&list,argv[2])==PLAYLIST_EMPTY);assert(list.count==0);
 assert(playlist_scan(&list,argv[3])==PLAYLIST_LIMIT);assert(list.count==0);
 assert(playlist_scan(&list,argv[4])==PLAYLIST_LIMIT);assert(list.count==0);
 assert(playlist_scan(&list,argv[5])==PLAYLIST_IO);assert(list.count==0);
 assert(active_allocations==0);
 assert(playlist_scan(&list,argv[6])==PLAYLIST_LIMIT);assert(list.count==0);
 assert(playlist_scan(&list,argv[7])==PLAYLIST_OK);assert(list.count==128);
 fail_after=2;
 assert(playlist_scan(&list,argv[1])==PLAYLIST_NO_MEMORY);assert(list.count==0);assert(active_allocations==0);
 fail_after=-1;
 assert(playlist_scan(&list,argv[1])==PLAYLIST_OK);assert(list.count==5);
 assert(playlist_scan(&list,NULL)==PLAYLIST_IO);assert(list.count==0);
 assert(active_allocations==0);playlist_clear(&list);assert(active_allocations==0);
 puts("Playlist actual C: recursive filtering, UTF-8 paths, stable order, wrap, limits, allocation failure and cleanup PASS");
}
