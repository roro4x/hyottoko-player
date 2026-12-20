/* SPDX-License-Identifier: BSD-3-Clause
 * READ-ONLY sector probe; no filesystem, formatting or audio playback.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/clocks.h"
#include "hyottoko_pinmap.h"
#include "sd_spi_pico.h"
static sd_card card;
static sd_pico_context bus;
static uint8_t sector[512];
int main(void) {
    set_sys_clock_khz(120000,true);stdio_init_all();
    gpio_init(HYOTTOKO_AUDIO_RESET_PIN);gpio_put(HYOTTOKO_AUDIO_RESET_PIN,false);gpio_set_dir(HYOTTOKO_AUDIO_RESET_PIN,GPIO_OUT);
    printf("SD_PROBE: READ ONLY, SPI1/10/11/12, CS13, DETECT14; codec RESET low\n");
    sd_result e=sd_pico_bind(&card,&bus,spi1,HYOTTOKO_SD_SCK_PIN,HYOTTOKO_SD_MOSI_PIN,HYOTTOKO_SD_MISO_PIN,HYOTTOKO_SD_CS_PIN,HYOTTOKO_SD_DETECT_PIN);
    if(e==SD_OK)e=sd_card_initialize(&card);
    printf("SD_INIT result=%u sectors=%llu block_addressed=%u clock=%lu\n",(unsigned)e,(unsigned long long)card.sector_count,card.block_addressed,(unsigned long)bus.actual_hz);
    if(e==SD_OK) {
        uint64_t before=time_us_64();e=sd_card_read(&card,0,sector);
        printf("SD_READ0 result=%u elapsed_us=%lu crc16=%04x boot_signature=%02x%02x\n",(unsigned)e,(unsigned long)(time_us_64()-before),sd_crc16(sector,512),sector[510],sector[511]);
    }
    printf("No hardware execution claimed by compilation. No FAT/MP3 operation in this probe.\n");
    while(true)tight_loop_contents();
}
