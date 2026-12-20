/* SPDX-License-Identifier: BSD-3-Clause */
#include "playlist.h"
#include <dirent.h>
#include <sys/stat.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <errno.h>
#include <stdbool.h>
static int is_mp3(const char *name){
 size_t n=strlen(name);
 return n>=4&&name[n-4]=='.'&&tolower((unsigned char)name[n-3])=='m'&&
  tolower((unsigned char)name[n-2])=='p'&&name[n-1]=='3';
}
static playlist_result scan(playlist *list,const char *root,unsigned depth){
 DIR *dir=opendir(root);if(!dir)return PLAYLIST_IO;
 playlist_result result=PLAYLIST_OK;
 struct dirent *entry;
 while(true){
  errno=0;entry=readdir(dir);
  if(!entry){if(errno)result=PLAYLIST_IO;break;}
  if(!strcmp(entry->d_name,".")||!strcmp(entry->d_name,".."))continue;
  char path[PLAYLIST_PATH_BYTES];size_t n=strlen(root);
  int length=snprintf(path,sizeof(path),"%s%s%s",root,n&&root[n-1]=='/'?"":"/",entry->d_name);
  if(length<0||(size_t)length>=sizeof(path)){result=PLAYLIST_LIMIT;break;}
  struct stat st;if(stat(path,&st)!=0){result=PLAYLIST_IO;break;}
  if(S_ISDIR(st.st_mode)){
   if(depth>=PLAYLIST_MAX_DEPTH){result=PLAYLIST_LIMIT;break;}
   result=scan(list,path,depth+1);if(result!=PLAYLIST_OK)break;
  }else if(S_ISREG(st.st_mode)&&is_mp3(entry->d_name)){
   if(list->count==PLAYLIST_MAX_TRACKS){result=PLAYLIST_LIMIT;break;}
   char *copy=malloc((size_t)length+1);
   if(!copy){result=PLAYLIST_NO_MEMORY;break;}
   memcpy(copy,path,(size_t)length+1);list->paths[list->count++]=copy;
  }
 }
 if(closedir(dir)!=0&&result==PLAYLIST_OK)result=PLAYLIST_IO;
 return result;
}
static int compare(const void *a,const void *b){return strcmp(*(char *const *)a,*(char *const *)b);}
void playlist_clear(playlist *list){
 for(size_t i=0;i<list->count;i++){free(list->paths[i]);list->paths[i]=NULL;}
 list->count=0;
}
playlist_result playlist_scan(playlist *list,const char *root){
 playlist_clear(list);
 if(!root||!*root)return PLAYLIST_IO;
 playlist_result result=scan(list,root,0);
 if(result!=PLAYLIST_OK){playlist_clear(list);return result;}
 if(!list->count)return PLAYLIST_EMPTY;
 qsort(list->paths,list->count,sizeof(list->paths[0]),compare);
 return PLAYLIST_OK;
}
size_t playlist_step(size_t current,size_t count,int direction){
 if(!count)return 0;
 current%=count;
 return direction<0?(current?current-1:count-1):(current+1==count?0:current+1);
}
