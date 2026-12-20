/* SPDX-License-Identifier: BSD-3-Clause
 * Host-only scheduling/mount shim. Does not emulate IDF or SD hardware. */
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdbool.h>
typedef int BaseType_t;
#define pdTRUE 1
#define pdPASS 1
#define pdMS_TO_TICKS(x) (x)
typedef struct host_queue *QueueHandle_t;
QueueHandle_t xQueueCreate(unsigned count,unsigned bytes);
void vQueueDelete(QueueHandle_t q);
int xQueueSend(QueueHandle_t q,const void *value,unsigned ticks);
int xQueueReceive(QueueHandle_t q,void *value,unsigned ticks);
int xQueueOverwrite(QueueHandle_t q,const void *value);
int xQueuePeek(QueueHandle_t q,void *value,unsigned ticks);
int xTaskCreatePinnedToCore(void (*fn)(void *),const char *name,unsigned stack,void *arg,unsigned priority,void *handle,int core);
void vTaskDelete(void *task);
void vTaskDelay(unsigned ticks);
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL -1
#define SDSPI_SLOT_NO_CD -1
#define SDSPI_DEFAULT_DMA 0
#define ESP_LOGI(tag,...) do { (void)(tag); } while(0)
#define ESP_LOGW(tag,...) do { (void)(tag); } while(0)
#define ESP_LOGE(tag,...) do { (void)(tag); } while(0)
const char *esp_err_to_name(int error);
typedef struct {int slot,max_freq_khz;} sdmmc_host_t;
#define SDSPI_HOST_DEFAULT() ((sdmmc_host_t){0,10000})
typedef struct {int mosi_io_num,miso_io_num,sclk_io_num,quadwp_io_num,quadhd_io_num,max_transfer_sz;} spi_bus_config_t;
typedef struct {int host_id,gpio_cs,gpio_cd;} sdspi_device_config_t;
#define SDSPI_DEVICE_CONFIG_DEFAULT() ((sdspi_device_config_t){0,0,0})
typedef struct {bool format_if_mount_failed;int max_files,allocation_unit_size;} esp_vfs_fat_sdmmc_mount_config_t;
typedef struct {int unused;} sdmmc_card_t;
int spi_bus_initialize(int slot,const spi_bus_config_t *cfg,int dma);
int spi_bus_free(int slot);
int esp_vfs_fat_sdspi_mount(const char *path,const sdmmc_host_t *host,const sdspi_device_config_t *slot,const esp_vfs_fat_sdmmc_mount_config_t *cfg,sdmmc_card_t **card);
int esp_vfs_fat_sdcard_unmount(const char *path,sdmmc_card_t *card);
typedef struct {uint64_t pin_bit_mask;int mode,pull_up_en,pull_down_en,intr_type;} gpio_config_t;
#define GPIO_MODE_INPUT 1
#define GPIO_PULLUP_DISABLE 0
#define GPIO_PULLDOWN_DISABLE 0
#define GPIO_INTR_DISABLE 0
int gpio_config(const gpio_config_t *cfg);
int gpio_get_level(int pin);
FILE *host_fopen(const char *path,const char *mode);
size_t host_fread(void *data,size_t size,size_t count,FILE *f);
int host_ferror(FILE *f);
int host_fclose(FILE *f);
int host_fseek(FILE *f,long offset,int whence);
