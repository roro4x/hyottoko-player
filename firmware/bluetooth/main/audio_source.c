/* SPDX-License-Identifier: BSD-3-Clause
 * Read-only SD playlist source. Bluetooth callback never reads SD or waits.
 */
#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include <stdatomic.h>
#include <stdlib.h>
#include <errno.h>
#include <limits.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "esp_log.h"
#include "esp_vfs_fat.h"
#include "sdmmc_cmd.h"
#include "driver/spi_master.h"
#include "driver/gpio.h"
#include "audio_source.h"
#include "board_pins.h"
#include "playlist.h"
#include "sample_rate.h"
#define MINIMP3_ONLY_MP3
#define MINIMP3_NO_SIMD
#define MINIMP3_IMPLEMENTATION
#include "minimp3.h"
#ifdef CONFIG_HYOTTOKO_FLASH_FIXTURE
struct fixture {const char *name;const unsigned char *data;size_t bytes;int hz,channels;};
#include "../../fixtures/vectors.h"
#endif
static mp3dec_t decoder;
static int16_t pcm[MINIMP3_MAX_SAMPLES_PER_FRAME];
static sample_rate converter;
static int16_t converted[256*2];
static unsigned char input[16384];
static playlist tracks;
static bt_pcm_ring *queue;
static QueueHandle_t commands;
static QueueHandle_t resume_points;
static playback_resume_point boot_resume;
static playback_resume_point track_point;
static bool boot_resume_valid,checkpoint_active,track_point_ready,explicit_selection;
static playback_resume_tracker resume_tracker;
static void checkpoint_poll(void){
    playback_resume_point point;
    if(checkpoint_active&&playback_resume_poll(&resume_tracker,queue,&point))xQueueOverwrite(resume_points,&point);
}
typedef struct {int direction;uint32_t generation;} source_command;
static _Atomic(bool) accepting_commands;
static _Atomic(uint32_t) media_generation;
static _Atomic(unsigned) state;
static bool media_fault;
static const char *TAG="mp3_source";
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
static sdmmc_card_t *mounted_card;
static bool bus_owned,cleanup_fault;
static int bus_slot;
static bool card_inserted(void){return gpio_get_level(HYOTTOKO_SD_DETECT_N)==0;}
/* Only sampled head/tail identity, explicitly not a whole-file checksum.
 * The existing input scratch is unused until decoding starts. */
static int identify_file(FILE *f,const char *path,playback_resume_point *point){
    if(fseek(f,0,SEEK_END))return -1;
    long bytes=ftell(f);
    if(bytes<=0||bytes>INT32_MAX)return fseek(f,0,SEEK_SET)?-1:0;
    *point=(playback_resume_point){.file_bytes=(uint32_t)bytes};
    if(strlen(path)>=sizeof(point->path))return -1;
    strcpy(point->path,path);
    size_t n=bytes<512?(size_t)bytes:512u;
    if(fseek(f,0,SEEK_SET)||fread(input,1,n,f)!=n||ferror(f))return -1;
    point->head_crc=playback_resume_crc(input,n);
    if(fseek(f,bytes-(long)n,SEEK_SET)||fread(input,1,n,f)!=n||ferror(f))return -1;
    point->tail_crc=playback_resume_crc(input,n);
    return fseek(f,0,SEEK_SET)?-1:1;
}
static bool unmount_card(void){
    if(mounted_card){
        sdmmc_card_t *old=mounted_card;mounted_card=NULL;
        /* IDF can free its context/card before returning a VFS unregister
         * error. Never retry unmount with the same pointer after any result. */
        esp_err_t e=esp_vfs_fat_sdcard_unmount("/sdcard",old);
        if(e!=ESP_OK){ESP_LOGE(TAG,"SD cleanup: %s; reset required",esp_err_to_name(e));cleanup_fault=true;return false;}
    }
    if(bus_owned){
        esp_err_t e=spi_bus_free(bus_slot);
        if(e!=ESP_OK){ESP_LOGE(TAG,"SPI cleanup: %s; reset required",esp_err_to_name(e));cleanup_fault=true;return false;}
        bus_owned=false;
    }
    return true;
}
static bool mount_card(void){
    sdmmc_host_t host=SDSPI_HOST_DEFAULT();host.max_freq_khz=10000;
    spi_bus_config_t bus={.mosi_io_num=HYOTTOKO_SD_MOSI,.miso_io_num=HYOTTOKO_SD_MISO,.sclk_io_num=HYOTTOKO_SD_SCK,
        .quadwp_io_num=-1,.quadhd_io_num=-1,.max_transfer_sz=4096};
    esp_err_t e=spi_bus_initialize(host.slot,&bus,SDSPI_DEFAULT_DMA);
    if(e!=ESP_OK){ESP_LOGE(TAG,"SPI: %s",esp_err_to_name(e));return false;}
    bus_owned=true;bus_slot=host.slot;
    sdspi_device_config_t slot=SDSPI_DEVICE_CONFIG_DEFAULT();
    /* GPIO34 has an external pull-up; the SDSPI driver would request an
     * unsupported internal pull-up. Detect it independently in this task. */
    slot.host_id=host.slot;slot.gpio_cs=HYOTTOKO_SD_CS;slot.gpio_cd=SDSPI_SLOT_NO_CD;
    esp_vfs_fat_sdmmc_mount_config_t cfg={.format_if_mount_failed=false,
        .max_files=2,.allocation_unit_size=0};
    sdmmc_card_t *card=NULL;
    e=esp_vfs_fat_sdspi_mount("/sdcard",&host,&slot,&cfg,&card);
    if(e!=ESP_OK){
        /* IDF owns cleanup of the candidate card on mount failure, even if
         * its out pointer was set before a later allocation failed. */
        ESP_LOGE(TAG,"SD mount: %s; will NOT format",esp_err_to_name(e));unmount_card();return false;
    }
    mounted_card=card;
    return true;
}
static void clear_commands(void){source_command command;while(xQueueReceive(commands,&command,0)==pdTRUE){}}
static bool prepare_library(void){
    checkpoint_active=false;track_point_ready=false;explicit_selection=false;
    atomic_store(&accepting_commands,false);atomic_fetch_add(&media_generation,1);
    clear_commands();
    if(media_fault)bt_pcm_request_discard(queue);
    playlist_clear(&tracks);
    if(!unmount_card())return false;
    /* A damaged data area can fail reads after a successful mount. Keep
     * repeated mount-success/read-failure cycles from retrying at 10Hz. */
    if(media_fault&&card_inserted())vTaskDelay(pdMS_TO_TICKS(1000));
    unsigned backoff=1000;
    for(;;){
        atomic_store(&state,AUDIO_SOURCE_ERROR);
        if(card_inserted()){
            /* Require stable insertion for 100ms; removal is acted on at
             * the next producer checkpoint without a matching delay. */
            unsigned stable=0;
            while(stable<100&&card_inserted()){vTaskDelay(pdMS_TO_TICKS(10));stable+=10;}
            if(stable==100&&card_inserted()&&mount_card()){
                playlist_result result=playlist_scan(&tracks,CONFIG_HYOTTOKO_MUSIC_ROOT);
                if(result==PLAYLIST_OK&&card_inserted()){
                    media_fault=false;clear_commands();atomic_store(&accepting_commands,true);return true;
                }
                ESP_LOGE(TAG,"Playlist unavailable: %d; retrying",result);playlist_clear(&tracks);
            }
            if(cleanup_fault||!unmount_card())return false;
            vTaskDelay(pdMS_TO_TICKS(backoff));
            backoff=backoff<4000?backoff*2:5000;
        }else{backoff=1000;vTaskDelay(pdMS_TO_TICKS(20));}
    }
}
#endif
static bool media_available(void){
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
    if(!card_inserted())media_fault=true;
#endif
    return !media_fault;
}
static bool take_commands(size_t *index,bool wait){
    source_command command;bool changed=false;
    if(xQueueReceive(commands,&command,wait?pdMS_TO_TICKS(20):0)==pdTRUE){
        do{
            if(command.generation==atomic_load(&media_generation)){
                *index=playlist_step(*index,tracks.count,command.direction);changed=true;
                /* Only a command executed in the current library generation
                 * can establish a new selection. Old PCM no longer belongs
                 * to that selection, even before the consumer flushes it. */
                explicit_selection=true;boot_resume_valid=false;
                checkpoint_active=false;track_point_ready=false;
            }
        }while(xQueueReceive(commands,&command,0)==pdTRUE);
    }
    return changed;
}
/* Conversion and SD decoding run only in this producer task. The Bluetooth
 * callback continues to read ready PCM from the ring without allocation/wait. */
static bool convert_and_queue(const int16_t *input_pcm,size_t frames,bool end,size_t *index){
    /* The first valid frame may be decoded before the old ring is flushed:
     * that permits saving an explicit paused/offline selection. Publication
     * of its PCM still waits for the consumer's acknowledgement. */
    while(bt_pcm_discard_pending(queue)){
        if(!media_available()||take_commands(index,false))return false;
        vTaskDelay(pdMS_TO_TICKS(2));
    }
    if(!media_available()||take_commands(index,false))return false;
    if(track_point_ready&&!checkpoint_active){
        playback_resume_begin(&resume_tracker,&track_point,queue);checkpoint_active=true;
    }
    size_t used=0,produced;
    do{
        checkpoint_poll();
        if(!media_available()||take_commands(index,false))return false;
        size_t consumed=0;
        produced=sample_rate_process(&converter,input_pcm?input_pcm+used*converter.channels:NULL,
            frames-used,&consumed,converted,256,end);
        used+=consumed;
        size_t sent=0;
        while(sent<produced){
            checkpoint_poll();
            if(!media_available()||take_commands(index,false))return false;
            sent+=bt_pcm_push(queue,converted+2*sent,produced-sent,2);
            if(sent<produced)vTaskDelay(pdMS_TO_TICKS(2));
        }
    }while(used<frames||(end&&!sample_rate_finished(&converter))||produced==256);
    return true;
}
static void decode_task(void *arg){
    (void)arg;
    size_t index=0;bool discard=false;
#ifdef CONFIG_HYOTTOKO_FLASH_FIXTURE
    tracks.paths[0]=malloc(sizeof("FLASH_FIXTURE"));
    if(!tracks.paths[0]){atomic_store(&state,AUDIO_SOURCE_ERROR);vTaskDelete(NULL);return;}
    tracks.count=1;strcpy(tracks.paths[0],"FLASH_FIXTURE");
#else
    gpio_config_t detect={.pin_bit_mask=1ULL<<HYOTTOKO_SD_DETECT_N,.mode=GPIO_MODE_INPUT,
        .pull_up_en=GPIO_PULLUP_DISABLE,.pull_down_en=GPIO_PULLDOWN_DISABLE,.intr_type=GPIO_INTR_DISABLE};
    if(gpio_config(&detect)!=ESP_OK)goto fatal;
recover_media:
    if(media_fault){
        /* Capture consumed progress before prepare_library resets the tracker
         * and requests a flush. Reuse cold-resume identity/seek validation;
         * a replacement card must never inherit an unchecked byte offset. */
        checkpoint_poll();
        playback_resume_point latest;
        if(xQueuePeek(resume_points,&latest,0)==pdTRUE){
            boot_resume=latest;boot_resume_valid=true;
        }
    }
    if(!prepare_library())goto fatal;
    index=0;discard=bt_pcm_discard_pending(queue);
    if(boot_resume_valid){
        for(size_t i=0;i<tracks.count;i++)if(!strcmp(tracks.paths[i],boot_resume.path)){index=i;break;}
    }
#endif
    atomic_store(&accepting_commands,true);
    ESP_LOGI(TAG,"Playlist: %u MP3 files",(unsigned)tracks.count);
    for(;;){
        /* Decode/qualify selection before waiting, but publish no new PCM
         * until convert_and_queue observes the consumer flush acknowledgement. */
        if(discard)bt_pcm_request_discard(queue);
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
        if(!media_available())goto recover_media;
#endif
        take_commands(&index,false);
        discard=false;
        checkpoint_active=false;track_point_ready=false;
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
        bool selected_by_user=explicit_selection;
#endif
        explicit_selection=false;
        ESP_LOGI(TAG,"Track %u/%u: %s",(unsigned)index+1,(unsigned)tracks.count,tracks.paths[index]);
        atomic_store(&state,AUDIO_SOURCE_PLAYING);
#ifdef CONFIG_HYOTTOKO_FLASH_FIXTURE
        size_t flash_pos=0;
#else
        FILE *f=fopen(tracks.paths[index],"rb");
        if(!f){
            int open_error=errno;
            ESP_LOGE(TAG,"Cannot open track");
            if(!media_available()||open_error==EIO||open_error==ENODEV||open_error==ENXIO){media_fault=true;goto recover_media;}
            goto track_error;
        }
        playback_resume_point file_point;
        int identity=identify_file(f,tracks.paths[index],&file_point);
        uint32_t stream_offset=0;
        if(identity<0){
            /* Identity reads are real SD I/O: close before the common media
             * cleanup, and never continue at an unknown file position. */
            fclose(f);boot_resume_valid=false;media_fault=true;goto recover_media;
        }
        if(identity>0){
            if(boot_resume_valid&&playback_resume_same_file(&file_point,&boot_resume)){
                if(fseek(f,(long)boot_resume.offset,SEEK_SET)){
                    fclose(f);boot_resume_valid=false;media_fault=true;goto recover_media;
                }
                file_point.offset=boot_resume.offset;stream_offset=boot_resume.offset;
                ESP_LOGI(TAG,"Resume at earlier MP3 frame byte %lu",(unsigned long)stream_offset);
            }
            track_point=file_point;track_point_ready=true;
        }
        boot_resume_valid=false;
#endif
        size_t have=0;bool eof=false,changed=false,failed=false,converter_ready=false;uint64_t total=0;
        mp3dec_init(&decoder);
        while(true){
            checkpoint_poll();
            if(!media_available())break;
            if(take_commands(&index,false)){changed=true;break;}
            if(!eof&&have<sizeof(input)){
#ifdef CONFIG_HYOTTOKO_FLASH_FIXTURE
                size_t n=fixtures[0].bytes-flash_pos;
                if(n>sizeof(input)-have)n=sizeof(input)-have;
                memcpy(input+have,fixtures[0].data+flash_pos,n);flash_pos+=n;
                eof=flash_pos==fixtures[0].bytes;
#else
                size_t n=fread(input+have,1,sizeof(input)-have,f);
                if(ferror(f)){ESP_LOGE(TAG,"SD read failed");media_fault=true;break;}
                eof=feof(f);
#endif
                have+=n;
            }
            if(!have)break;
            mp3dec_frame_info_t info={0};
            int frames=mp3dec_decode_frame(&decoder,input,(int)have,pcm,&info);
            if(info.frame_bytes<=0||(size_t)info.frame_bytes>have){
                ESP_LOGW(TAG,"No complete MP3 frame");failed=!eof||total==0;break;
            }
            have-=(size_t)info.frame_bytes;memmove(input,input+info.frame_bytes,have);
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
            uint32_t frame_offset=stream_offset;
            stream_offset+=(uint32_t)info.frame_bytes;
#endif
            if(!frames)continue;
            if(frames>1152||(info.channels!=1&&info.channels!=2)){
                ESP_LOGE(TAG,"Unsupported MP3: %dHz/%dch",info.hz,info.channels);failed=true;break;
            }
            if(!converter_ready){
                if(!sample_rate_init(&converter,(unsigned)info.hz,(unsigned)info.channels)){
                    ESP_LOGE(TAG,"Unsupported sample rate: %d",info.hz);failed=true;break;
                }
                converter_ready=true;
            }else if(converter.rate!=(unsigned)info.hz||converter.channels!=(unsigned)info.channels){
                ESP_LOGE(TAG,"Format changed inside MP3 track");failed=true;break;
            }
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
            if(selected_by_user&&track_point_ready){
                if(!media_available())break;
                /* A user-selected, decodable file is meaningful state even
                 * while paused/offline. Automatic prefill does not save it. */
                xQueueOverwrite(resume_points,&track_point);selected_by_user=false;
            }
#endif
            if(!convert_and_queue(pcm,(size_t)frames,false,&index))changed=true;
            if(changed)break;
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
            if(checkpoint_active)playback_resume_anchor(&resume_tracker,frame_offset,atomic_load_explicit(&queue->write,memory_order_relaxed));
#endif
            total+=(uint32_t)frames;
        }
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
        if(fclose(f)!=0)media_fault=true;
        if(media_fault)goto recover_media;
#endif
        if(changed){discard=true;continue;}
        if(failed||!total)goto track_error;
        if(!convert_and_queue(NULL,0,true,&index)){
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
            if(media_fault)goto recover_media;
#endif
            discard=true;continue;
        }
        /* Finish the audible track before changing selection. This deliberately
         * permits a short inter-track gap; gapless playback is not implemented. */
        while(atomic_load_explicit(&queue->read,memory_order_acquire)!=atomic_load_explicit(&queue->write,memory_order_relaxed)){
            checkpoint_poll();
            if(!media_available())break;
            if(take_commands(&index,false)){changed=true;break;}
            vTaskDelay(pdMS_TO_TICKS(2));
        }
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
        if(media_fault)goto recover_media;
#endif
        if(changed){discard=true;continue;}
        checkpoint_poll();
        index=playlist_step(index,tracks.count,1);continue;
track_error:
        checkpoint_active=false;
        atomic_store(&state,AUDIO_SOURCE_ERROR);
        bt_pcm_request_discard(queue);
        /* Corrupt/missing files wait for an explicit selection; card removal
         * remains observable even while no track commands are sent. */
        while(media_available()&&!take_commands(&index,true)){}
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
        if(media_fault)goto recover_media;
#endif
        discard=true;
    }
#ifndef CONFIG_HYOTTOKO_FLASH_FIXTURE
fatal:
    atomic_store(&state,AUDIO_SOURCE_ERROR);atomic_store(&accepting_commands,false);
    vTaskDelete(NULL);
#endif
}
bool audio_source_start(bt_pcm_ring *ring,const playback_resume_point *resume){
    queue=ring;atomic_init(&state,AUDIO_SOURCE_STARTING);atomic_init(&accepting_commands,false);
    atomic_init(&media_generation,1);media_fault=false;
    uint8_t validation[PLAYBACK_RESUME_BYTES];
    checkpoint_active=false;track_point_ready=false;explicit_selection=false;
    boot_resume_valid=resume&&playback_resume_encode(resume,validation);
    if(boot_resume_valid)boot_resume=*resume;
    commands=xQueueCreate(8,sizeof(source_command));if(!commands)return false;
    resume_points=xQueueCreate(1,sizeof(playback_resume_point));
    if(!resume_points){vQueueDelete(commands);commands=NULL;return false;}
    /* IDF task stack size is in BYTES; minimp3 float stack is >16KiB. */
    BaseType_t ok=xTaskCreatePinnedToCore(decode_task,"mp3_sd",32768,NULL,4,NULL,1);
    if(ok!=pdPASS){vQueueDelete(commands);commands=NULL;vQueueDelete(resume_points);resume_points=NULL;ESP_LOGE(TAG,"Unable to allocate decode task");}
    return ok==pdPASS;
}
bool audio_source_resume_point(playback_resume_point *point){return point&&resume_points&&xQueuePeek(resume_points,point,0)==pdTRUE;}
bool audio_source_skip(int direction){
    uint32_t generation=atomic_load(&media_generation);
    if(!atomic_load(&accepting_commands)||(direction!=-1&&direction!=1))return false;
    source_command command={direction,generation};
    return xQueueSend(commands,&command,0)==pdTRUE;
}
audio_source_state audio_source_get_state(void){return (audio_source_state)atomic_load(&state);}
