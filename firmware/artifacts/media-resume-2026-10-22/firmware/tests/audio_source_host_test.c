/* SPDX-License-Identifier: BSD-3-Clause */
#include "host_sdk.h"
#include "audio_source.h"
#include "audio_output.h"
#include <pthread.h>
#include <stdatomic.h>
#include <assert.h>
#include <string.h>
#include <stdlib.h>
#include <time.h>
#include <errno.h>
struct host_queue {pthread_mutex_t lock;unsigned count,capacity,head,bytes;unsigned char data[8][sizeof(playback_resume_point)];};
static _Atomic(bool) hold_send,send_waiting;
static _Atomic(unsigned) retry_delays;
QueueHandle_t xQueueCreate(unsigned count,unsigned bytes){
 assert((count==8||count==1)&&bytes<=sizeof(playback_resume_point));QueueHandle_t q=calloc(1,sizeof(*q));assert(q);
 pthread_mutex_init(&q->lock,NULL);q->capacity=count;q->bytes=bytes;return q;
}
void vQueueDelete(QueueHandle_t q){pthread_mutex_destroy(&q->lock);free(q);}
int xQueueOverwrite(QueueHandle_t q,const void *p){
 assert(q->capacity==1);pthread_mutex_lock(&q->lock);memcpy(q->data[0],p,q->bytes);q->count=1;
 pthread_mutex_unlock(&q->lock);return pdTRUE;
}
int xQueuePeek(QueueHandle_t q,void *p,unsigned ticks){
 assert(!ticks&&q->capacity==1);pthread_mutex_lock(&q->lock);int ok=q->count!=0;
 if(ok)memcpy(p,q->data[0],q->bytes);pthread_mutex_unlock(&q->lock);return ok;
}
int xQueueSend(QueueHandle_t q,const void *p,unsigned ticks){
 assert(!ticks);
 if(atomic_load(&hold_send)){atomic_store(&send_waiting,true);while(atomic_load(&hold_send))vTaskDelay(1);}
 pthread_mutex_lock(&q->lock);int ok=q->count<q->capacity;
 if(ok){memcpy(q->data[(q->head+q->count)%8],p,q->bytes);q->count++;}
 pthread_mutex_unlock(&q->lock);return ok;
}
void vTaskDelay(unsigned ticks){
 if(ticks>=1000)atomic_fetch_add(&retry_delays,1);
 struct timespec t={ticks/1000,(long)(ticks%1000)*1000000};nanosleep(&t,NULL);
}
int xQueueReceive(QueueHandle_t q,void *p,unsigned ticks){
 for(unsigned i=0;;i++){
  pthread_mutex_lock(&q->lock);int ok=q->count!=0;
  if(ok){memcpy(p,q->data[q->head],q->bytes);q->head=(q->head+1)%8;q->count--;}
  pthread_mutex_unlock(&q->lock);if(ok||i>=ticks)return ok;vTaskDelay(1);
 }
}
static void (*task_fn)(void *);static void *task_arg;
static _Atomic(bool) task_finished;
static void *run(void *unused){(void)unused;task_fn(task_arg);return NULL;}
int xTaskCreatePinnedToCore(void (*fn)(void *),const char *name,unsigned stack,void *arg,unsigned priority,void *handle,int core){
 (void)name;(void)stack;(void)priority;(void)handle;(void)core;task_fn=fn;task_arg=arg;
 pthread_t t;int result=pthread_create(&t,NULL,run,NULL);assert(!result);pthread_detach(t);return pdPASS;
}
void vTaskDelete(void *task){(void)task;atomic_store(&task_finished,true);pthread_exit(NULL);}
const char *esp_err_to_name(int error){(void)error;return "host";}
static _Atomic(bool) card_absent,owns_bus,mounted,open_file,read_fault,read_pending,open_fault,unmount_fault,bus_free_fault;
static _Atomic(unsigned) mounts,unmounts,bus_frees,mount_failures;
static sdmmc_card_t fake_card;
int gpio_config(const gpio_config_t *cfg){assert(cfg->mode==GPIO_MODE_INPUT&&!cfg->pull_up_en&&!cfg->pull_down_en);return ESP_OK;}
int gpio_get_level(int pin){assert(pin==34);return atomic_load(&card_absent);}
int spi_bus_initialize(int slot,const spi_bus_config_t *cfg,int dma){
 (void)slot;(void)cfg;(void)dma;assert(!atomic_exchange(&owns_bus,true));return ESP_OK;
}
int spi_bus_free(int slot){
 (void)slot;assert(atomic_load(&owns_bus)&&!atomic_load(&mounted)&&!atomic_load(&open_file));
 if(atomic_exchange(&bus_free_fault,false))return ESP_FAIL;
 atomic_store(&owns_bus,false);atomic_fetch_add(&bus_frees,1);return ESP_OK;
}
int esp_vfs_fat_sdspi_mount(const char *path,const sdmmc_host_t *host,const sdspi_device_config_t *slot,const esp_vfs_fat_sdmmc_mount_config_t *cfg,sdmmc_card_t **card){
 (void)path;(void)host;assert(slot->gpio_cd==SDSPI_SLOT_NO_CD);
 assert(!cfg->format_if_mount_failed&&atomic_load(&owns_bus)&&!atomic_load(&mounted));
 atomic_fetch_add(&mounts,1);
 if(atomic_load(&mount_failures)){atomic_fetch_sub(&mount_failures,1);return ESP_FAIL;}
 assert(!atomic_load(&card_absent));atomic_store(&mounted,true);*card=&fake_card;return ESP_OK;
}
int esp_vfs_fat_sdcard_unmount(const char *path,sdmmc_card_t *card){
 (void)path;assert(card==&fake_card&&!atomic_load(&open_file));assert(atomic_exchange(&mounted,false));
 atomic_fetch_add(&unmounts,1);return atomic_exchange(&unmount_fault,false)?ESP_FAIL:ESP_OK;
}
static _Atomic(unsigned) opened,track;
static playback_resume_point test_boot;
static _Atomic(bool) resume_seek_hit;
int host_fseek(FILE *f,long offset,int whence){
 if(whence==SEEK_SET&&offset>0&&(uint32_t)offset==test_boot.offset)atomic_store(&resume_seek_hit,true);
 return fseek(f,offset,whence);
}
FILE *host_fopen(const char *path,const char *mode){
 assert(!strcmp(mode,"rb"));const char *p=strrchr(path,'/');assert(p&&p[1]>='A'&&p[1]<='C');
 assert(atomic_load(&mounted));
 if(atomic_exchange(&open_fault,false)){
  errno=EIO;atomic_store(&track,(unsigned)(p[1]-'A'));atomic_fetch_add(&opened,1);return NULL;
 }
 FILE *f=fopen(path,mode);
 if(f){assert(!atomic_exchange(&open_file,true));atomic_store(&read_pending,false);}
 atomic_store(&track,(unsigned)(p[1]-'A'));atomic_fetch_add(&opened,1);return f;
}
size_t host_fread(void *data,size_t size,size_t count,FILE *f){
 assert(atomic_load(&mounted)&&atomic_load(&open_file));
 if(atomic_exchange(&read_fault,false)){atomic_store(&read_pending,true);return 0;}
 return fread(data,size,count,f);
}
int host_ferror(FILE *f){return atomic_load(&read_pending)||ferror(f);}
int host_fclose(FILE *f){assert(atomic_exchange(&open_file,false));return fclose(f);}
static bt_pcm_ring q;static audio_output output;static uint8_t bytes[128*4];
static void wait_full(void){
 for(unsigned i=0;i<5000;i++){
  if(atomic_load(&q.write)-atomic_load(&q.read)==BT_PCM_FRAMES)return;
  vTaskDelay(1);
 }
 assert(!"producer did not fill PCM ring");
}
static void wait_pending(void){
 for(unsigned i=0;i<5000;i++){if(bt_pcm_discard_pending(&q))return;vTaskDelay(1);}
 assert(!"producer did not request track discard");
}
static void service(void){audio_output_render(&output,bytes,128);}
static void wait_track(unsigned want,unsigned min_opens,bool error){
 for(unsigned i=0;i<5000;i++){
  service();if(atomic_load(&opened)>=min_opens&&atomic_load(&track)==want&&(!error||audio_source_get_state()==AUDIO_SOURCE_ERROR))return;
  vTaskDelay(1);
 }
 assert(!"track selection or error recovery failed");
}
static void wait_counter(_Atomic(unsigned) *counter,unsigned value){
 for(unsigned i=0;i<6000;i++){if(atomic_load(counter)>=value)return;vTaskDelay(1);}
 assert(!"media transition timed out");
}
static void *delayed_skip(void *unused){(void)unused;assert(audio_source_skip(1));return NULL;}
static void recover_test(const char *directory){
 /* Hold one real API call after it captured the old generation, modeling
  * preemption before its nonblocking queue send. */
 atomic_store(&hold_send,true);pthread_t sender;assert(!pthread_create(&sender,NULL,delayed_skip,NULL));
 for(unsigned i=0;i<1000&&!atomic_load(&send_waiting);i++)vTaskDelay(1);
 assert(atomic_load(&send_waiting));
 uint32_t before=atomic_load(&q.write);atomic_store(&card_absent,true);
 wait_counter(&unmounts,1);wait_counter(&bus_frees,1);
 assert(!atomic_load(&open_file)&&!audio_source_skip(1));
 vTaskDelay(20);assert(atomic_load(&q.write)==before&&bt_pcm_discard_pending(&q));
 /* While absent/unmounted, replace the library with B and C. The first new
  * selection is B. A delayed old NEXT must not advance this new list to C. */
 char a[512],b[512],c[512];
 assert(snprintf(a,sizeof(a),"%s/A.mp3",directory)>0);
 assert(snprintf(b,sizeof(b),"%s/B.mp3",directory)>0);
 assert(snprintf(c,sizeof(c),"%s/C.mp3",directory)>0);
 FILE *from=fopen(b,"rb"),*to=fopen(c,"wb");assert(from&&to);
 int byte;while((byte=fgetc(from))!=EOF)assert(fputc(byte,to)!=EOF);
 assert(!fclose(from)&&!fclose(to)&&!remove(a));
 atomic_store(&mount_failures,1);atomic_store(&card_absent,false);
 wait_counter(&mounts,3);/* initial success, injected failure, successful retry */
 wait_counter(&opened,2);vTaskDelay(30);assert(atomic_load(&q.write)==before);
 playback_resume_point unplayed;assert(!audio_source_resume_point(&unplayed));
 atomic_store(&hold_send,false);assert(!pthread_join(sender,NULL));
 vTaskDelay(20);assert(!audio_source_resume_point(&unplayed));/* stale command is not an explicit selection */
 audio_output_online(&output,true);audio_output_pause(&output,true);
 wait_track(1,2,false);wait_full();assert(audio_source_get_state()==AUDIO_SOURCE_PLAYING);
 assert(atomic_load(&track)==1);/* stale-generation NEXT was discarded */
 atomic_store(&read_fault,true);audio_output_pause(&output,false);
 for(unsigned i=0;i<6000&&atomic_load(&unmounts)<2;i++){service();vTaskDelay(1);}
 assert(atomic_load(&unmounts)>=2);/* fread failure while CD still says inserted */
 unsigned next_open=atomic_load(&opened)+1;
 wait_track(1,next_open,false);audio_output_pause(&output,true);wait_full();
 assert(audio_source_get_state()==AUDIO_SOURCE_PLAYING);
 /* Exercise a second removal while the converted stream is blocked. */
 next_open=atomic_load(&opened)+1;
 atomic_store(&card_absent,true);wait_counter(&unmounts,3);wait_counter(&bus_frees,4);
 atomic_store(&card_absent,false);wait_track(1,next_open,false);wait_full();
 atomic_store(&open_fault,true);audio_output_pause(&output,false);
 for(unsigned i=0;i<6000&&atomic_load(&unmounts)<4;i++){service();vTaskDelay(1);}
 assert(atomic_load(&unmounts)>=4);
 next_open=atomic_load(&opened)+1;wait_track(1,next_open,false);audio_output_pause(&output,true);wait_full();
 assert(atomic_load(&retry_delays)>=3);/* mount failure + read fault + open fault */
 puts("Media recovery: offline removal closes before unmount, failed mount cleanup/retry, new playlist, stale command rejection, read/open-error remount and repeat reinsertion PASS");
}
static void prepare_resume(const char *mode,const char *directory){
 char path[512];assert(snprintf(path,sizeof(path),"%s/resume.bin",directory)>0);
 if(!strcmp(mode,"resume_capture")){
  assert(snprintf(test_boot.path,sizeof(test_boot.path),"%s/B.mp3",directory)>0);
  FILE *f=fopen(test_boot.path,"rb");assert(f);assert(!fseek(f,0,SEEK_END));long size=ftell(f);assert(size>1024);
  test_boot.file_bytes=(uint32_t)size;uint8_t bytes[512];
  rewind(f);assert(fread(bytes,1,sizeof(bytes),f)==sizeof(bytes));test_boot.head_crc=playback_resume_crc(bytes,sizeof(bytes));
  assert(!fseek(f,size-512,SEEK_SET));assert(fread(bytes,1,sizeof(bytes),f)==sizeof(bytes));test_boot.tail_crc=playback_resume_crc(bytes,sizeof(bytes));assert(!fclose(f));
 }else{
  uint8_t record[PLAYBACK_RESUME_BYTES];FILE *f=fopen(path,"rb");assert(f);
  assert(fread(record,1,sizeof(record),f)==sizeof(record));assert(!fclose(f));
  assert(playback_resume_decode(&test_boot,record,sizeof(record))&&test_boot.offset>0);
  if(!strcmp(mode,"resume_mismatch")){
   f=fopen(test_boot.path,"r+b");assert(f);int byte=fgetc(f);assert(byte!=EOF);rewind(f);assert(fputc(byte^1,f)!=EOF);assert(!fclose(f));
  }else if(!strcmp(mode,"resume_missing")){
   assert(snprintf(test_boot.path,sizeof(test_boot.path),"%s/missing.mp3",directory)>0);
  }else if(!strcmp(mode,"resume_invalid")){
   memset(test_boot.path,'X',sizeof(test_boot.path));
  }
 }
}
static void resume_test(const char *mode,const char *directory){
 bool capture=!strcmp(mode,"resume_capture"),matched=!strcmp(mode,"resume_boot"),missing=!strcmp(mode,"resume_missing")||!strcmp(mode,"resume_invalid");
 assert(atomic_load(&track)==(missing?0u:1u)&&atomic_load(&opened)==1);
 playback_resume_point point;assert(!audio_source_resume_point(&point));/* prefill is not listening */
 assert(atomic_load(&resume_seek_hit)==matched);
 audio_output_online(&output,true);
 bool found=false;
 for(unsigned i=0;i<6000;i++){
  service();vTaskDelay(1);
  if(audio_source_resume_point(&point)&&(!capture||point.offset>0)){found=true;break;}
 }
 assert(found&&atomic_load(&opened)==1);
 if(capture){
  assert(point.offset>0&&point.offset<point.file_bytes);
  char path[512];assert(snprintf(path,sizeof(path),"%s/resume.bin",directory)>0);
  uint8_t record[PLAYBACK_RESUME_BYTES];assert(playback_resume_encode(&point,record));
  FILE *f=fopen(path,"wb");assert(f);assert(fwrite(record,1,sizeof(record),f)==sizeof(record));assert(!fclose(f));
 }else if(matched){
  assert(playback_resume_same_file(&point,&test_boot)&&point.offset==test_boot.offset);
  bool nonzero=false;unsigned observed=128;
  for(;;){
   for(size_t i=0;i<sizeof(bytes);i++)nonzero|=bytes[i]!=0;
   if(nonzero||observed>=4096)break;
   service();observed+=128;
  }
  printf("Cold resume nonzero PCM within %u output frames\n",observed);
  assert(nonzero&&atomic_load(&opened)==1);
 }else{
  assert(point.offset==0);assert(strstr(point.path,missing?"/A.mp3":"/B.mp3"));
 }
 puts(capture?"Actual producer checkpoint after consumed PCM, serialized for a new process PASS":
 matched?"Cold producer selects saved B, seeks saved earlier MP3 frame, resets decoder and produces nonzero PCM PASS":
 "Changed sampled file identity or missing saved path falls back without stale seek PASS");
}
static void media_resume_test(const char *mode){
 assert(atomic_load(&track)==1&&atomic_load(&opened)==1);
 audio_output_online(&output,true);
 playback_resume_point point={0};
 for(unsigned i=0;i<6000;i++){
  service();vTaskDelay(1);
  if(audio_source_resume_point(&point)&&point.offset>0)break;
 }
 assert(point.offset>0&&strstr(point.path,"/B.mp3"));
 audio_output_pause(&output,true);wait_full();
 /* No producer file operations while blocked on the full, paused ring. */
 assert(audio_source_resume_point(&point));test_boot=point;
 atomic_store(&resume_seek_hit,false);audio_output_online(&output,false);
 atomic_store(&card_absent,true);wait_counter(&unmounts,1);wait_counter(&bus_frees,1);
 assert(!atomic_load(&open_file)&&bt_pcm_discard_pending(&q));
 bool missing=!strcmp(mode,"media_missing"),changed=!strcmp(mode,"media_mismatch");
 if(missing)assert(!remove(point.path));
 if(changed){
  FILE *f=fopen(point.path,"r+b");assert(f);int byte=fgetc(f);assert(byte!=EOF);
  rewind(f);assert(fputc(byte^1,f)!=EOF);assert(!fclose(f));
 }
 atomic_store(&card_absent,false);wait_counter(&opened,2);vTaskDelay(30);
 assert(atomic_load(&track)==(missing?0u:1u));
 assert(atomic_load(&resume_seek_hit)==(!missing&&!changed));
 /* Remount can prepare/validate the file offline but cannot publish its PCM
  * until the renderer acknowledges the old ring's discard. */
 assert(bt_pcm_discard_pending(&q));
 service();wait_full();audio_output_online(&output,true);audio_output_pause(&output,false);
 bool nonzero=false;
 for(unsigned i=0;i<100;i++){
  service();vTaskDelay(1);
  for(size_t j=0;j<sizeof(bytes);j++)nonzero|=bytes[j]!=0;
  if(nonzero)break;
 }
 assert(nonzero);
 puts("Live remount: consumed B checkpoint restored only for matching identity; replacement/missing file fallback and offline flush fence PASS");
}
static playback_resume_point wait_selection(const char *suffix){
 playback_resume_point point;
 for(unsigned i=0;i<5000;i++){
  if(audio_source_resume_point(&point)&&strstr(point.path,suffix))return point;
  vTaskDelay(1);
 }
 assert(!"explicit selection was not checkpointed without consuming PCM");return (playback_resume_point){0};
}
static void selection_test(const char *mode,const char *directory){
 playback_resume_point point;assert(!audio_source_resume_point(&point));
 bool paused=!strcmp(mode,"selection_capture_paused");
 audio_output_online(&output,paused);audio_output_pause(&output,true);
 uint32_t before=atomic_load(&q.write),read=atomic_load(&q.read);
 assert(audio_source_skip(1));wait_pending();point=wait_selection("/B.mp3");
 assert(point.offset==0&&atomic_load(&opened)==2&&atomic_load(&q.write)==before&&atomic_load(&q.read)==read);
 assert(bt_pcm_discard_pending(&q));/* point published with NO callback */
 if(paused){
  service();wait_full();before=atomic_load(&q.write);read=atomic_load(&q.read);
  for(unsigned i=0;i<30;i++){service();vTaskDelay(1);}
  assert(atomic_load(&q.read)==read);point=wait_selection("/B.mp3");assert(point.offset==0);
 }
 /* Real store policy handles a same-file explicit restart as well: the
  * caller's user-action hint brings the pending zero-offset record forward. */
 playback_resume_point previous=point;previous.offset=100;
 uint8_t saved[PLAYBACK_RESUME_BYTES];assert(playback_resume_encode(&previous,saved));
 playback_resume_store store;playback_resume_store_init(&store,saved,sizeof(saved),1000);
 playback_resume_store_offer(&store,&point,1100);playback_resume_store_soon(&store,1100);
 assert(!playback_resume_store_due(&store,3099)&&playback_resume_store_due(&store,3100));
 playback_resume_store_result(&store,true,3100);
 char path[512];assert(snprintf(path,sizeof(path),"%s/selection.bin",directory)>0);
 FILE *f=fopen(path,"wb");assert(f);assert(fwrite(store.saved,1,sizeof(store.saved),f)==sizeof(store.saved));assert(!fclose(f));
 assert(audio_source_skip(1));/* C cannot decode: keep B rather than bookmark bad input */
 for(unsigned i=0;i<5000;i++){
  if(atomic_load(&opened)>=3&&audio_source_get_state()==AUDIO_SOURCE_ERROR)break;
  vTaskDelay(1);
 }
 assert(atomic_load(&opened)==3&&audio_source_get_state()==AUDIO_SOURCE_ERROR);
 assert(audio_source_resume_point(&point)&&strstr(point.path,"/B.mp3")&&point.offset==0);
 assert(atomic_load(&q.write)==before&&atomic_load(&q.read)==read);
 assert(audio_source_skip(1));point=wait_selection("/A.mp3");assert(point.offset==0);
 assert(atomic_load(&q.write)==before&&atomic_load(&q.read)==read);
 /* The newly prepared file is owned by the producer while it waits for
  * flush. Removal must still close it before unmount without a callback. */
 atomic_store(&card_absent,true);wait_counter(&unmounts,1);wait_counter(&bus_frees,1);
 assert(!atomic_load(&open_file)&&!audio_source_skip(1));
 puts("Explicit selection without callback, paused cursor freeze, same-file zero-offset persistence, corrupt-file preservation and removal while waiting for flush PASS");
}
static void selection_boot(const char *directory){
 char path[512];assert(snprintf(path,sizeof(path),"%s/selection.bin",directory)>0);
 uint8_t record[PLAYBACK_RESUME_BYTES];FILE *f=fopen(path,"rb");assert(f);
 assert(fread(record,1,sizeof(record),f)==sizeof(record)&&!fclose(f));
 assert(playback_resume_decode(&test_boot,record,sizeof(record))&&test_boot.offset==0&&strstr(test_boot.path,"/B.mp3"));
}
int main(int argc,char **argv){
 assert(argc==4);bt_pcm_init(&q);audio_output_init(&output,&q);
 bool resume_mode=!strncmp(argv[1],"resume_",7);
 bool media_resume=!strncmp(argv[1],"media_",6);
 bool selected_boot=!strcmp(argv[1],"selection_boot");
 if(resume_mode)prepare_resume(argv[1],argv[3]);
 if(media_resume)prepare_resume("resume_capture",argv[3]);
 if(selected_boot)selection_boot(argv[3]);
 assert(!audio_source_skip(1));assert(audio_source_start(&q,resume_mode||selected_boot||media_resume?&test_boot:NULL));
 if(!strcmp(argv[1],"fatal")){
  for(unsigned i=0;i<5000&&audio_source_get_state()!=AUDIO_SOURCE_ERROR;i++)vTaskDelay(1);
  assert(audio_source_get_state()==AUDIO_SOURCE_ERROR);assert(!audio_source_skip(1));
  wait_counter(&mounts,2);assert(!atomic_load(&task_finished)&&!audio_source_skip(1));
  puts("Actual source with mount/scheduler shims: missing library retries while refusing commands PASS");return 0;
 }
 wait_full();if(media_resume){media_resume_test(argv[1]);return 0;}
 if(resume_mode){
  if(!strcmp(argv[1],"resume_restart")){
   assert(atomic_load(&opened)==1&&atomic_load(&track)==1);
   uint32_t written=atomic_load(&q.write),read=atomic_load(&q.read);
   assert(audio_source_skip(1)&&audio_source_skip(-1));
   playback_resume_point p=wait_selection("/B.mp3");
   assert(p.offset==0&&playback_resume_same_file(&p,&test_boot));
   assert(atomic_load(&q.write)==written&&atomic_load(&q.read)==read);
   puts("Explicit queued NEXT/PREV restarts resumed same file at zero before callback, without retaining boot offset PASS");return 0;
  }
  resume_test(argv[1],argv[3]);return 0;
 }
 if(selected_boot){
  assert(atomic_load(&opened)==1&&atomic_load(&track)==1);
  audio_output_online(&output,true);audio_output_pause(&output,true);
  uint32_t read=atomic_load(&q.read);for(unsigned i=0;i<30;i++){service();vTaskDelay(1);}
  assert(atomic_load(&q.read)==read);audio_output_pause(&output,false);
  for(unsigned i=0;i<100;i++){service();vTaskDelay(1);playback_resume_point p;if(audio_source_resume_point(&p)){assert(strstr(p.path,"/B.mp3")&&p.offset==0);puts("Cold boot restores selected-but-unconsumed B and preserves caller pause until PLAY PASS");return 0;}}
  assert(!"cold selected track never published consumed progress");
 }
 if(!strncmp(argv[1],"selection_capture_",18)){selection_test(argv[1],argv[3]);return 0;}
 assert(atomic_load(&opened)==1&&atomic_load(&track)==0);assert(!audio_source_skip(0));
 if(!strcmp(argv[1],"recovery")){recover_test(argv[3]);return 0;}
 if(!strcmp(argv[1],"unmount_fault")||!strcmp(argv[1],"bus_fault")){
  if(!strcmp(argv[1],"unmount_fault"))atomic_store(&unmount_fault,true);else atomic_store(&bus_free_fault,true);
  atomic_store(&card_absent,true);wait_counter(&unmounts,1);
  for(unsigned i=0;i<5000&&!atomic_load(&task_finished);i++)vTaskDelay(1);
  assert(atomic_load(&task_finished)&&audio_source_get_state()==AUDIO_SOURCE_ERROR&&!audio_source_skip(1));
  unsigned before=atomic_load(&mounts);atomic_store(&card_absent,false);
  assert(atomic_load(&mounts)==before&&!atomic_load(&open_file));
  puts("Uncertain cleanup latches source fault without pointer reuse or new mount PASS");return 0;
 }
 assert(audio_source_skip(1));wait_pending();/* offline: no producer publication until service */
 uint32_t before=atomic_load(&q.write);vTaskDelay(20);assert(atomic_load(&q.write)==before);
 wait_track(1,2,false);/* B is a real non-44.1kHz MP3, now converted. */
 audio_output_online(&output,true);audio_output_pause(&output,true);
 wait_full();
 assert(audio_source_get_state()==AUDIO_SOURCE_PLAYING);
 /* Producer is blocked on the full ring; the paused consumer does not advance.
  * Inspect published PCM without competing with either cursor owner. */
 bool nonzero=false,different=false;uint32_t start=atomic_load(&q.read);
 for(unsigned i=0;i<BT_PCM_FRAMES;i++){
  unsigned j=(start+i)&(BT_PCM_FRAMES-1);
  nonzero|=q.samples[j][0]!=0;different|=q.samples[j][0]!=q.samples[j][1];
 }
 assert(nonzero);assert(different==(strcmp(argv[2],"mono")!=0));
 assert(audio_source_skip(1));wait_track(2,3,true);/* C is corrupt. */
 unsigned count=atomic_load(&opened);for(unsigned i=0;i<50;i++){service();vTaskDelay(1);}
 assert(atomic_load(&opened)==count);/* No auto-loop over corrupt files. */
 assert(audio_source_skip(1));wait_track(0,4,false);wait_full();/* NEXT wraps */
 assert(audio_source_skip(-1));wait_track(2,5,true);/* PREV wraps */
 assert(audio_source_skip(-1));wait_track(1,6,false);wait_full();
 assert(audio_source_skip(-1));wait_track(0,7,false);wait_full();
 audio_output_pause(&output,false);
 wait_track(1,8,false);/* Natural EOF advances only after old PCM drains. */
 wait_track(2,9,true);/* Converted tail also drains before next track. */
 count=atomic_load(&opened);for(unsigned i=0;i<50;i++){service();vTaskDelay(1);}
 assert(atomic_load(&opened)==count);/* No endless auto-loop over bad files. */
 puts("Actual source + minimp3 + resampler with mount/scheduler shims: ring-full skip, offline/paused discard, PREV/NEXT wrap, converted PCM channels, corrupt-track recovery and EOF PASS");
}
