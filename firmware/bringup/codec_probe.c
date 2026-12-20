/* SPDX-License-Identifier: BSD-3-Clause
 * MUTED codec/clock board qualification, not playback firmware.
 * Provisional wiring: SDA0 SCL1 DIN2 BCLK3 WCLK4 RESET5, UART16/17.
 */
#include <stdio.h>
#include "pico/stdlib.h"
#include "hardware/clocks.h"
#include "aic3206_pico.h"
#include "i2s_clock.h"
#include "hyottoko_pinmap.h"
int main(void) {
    /* Accurate average audio clocks at lower MCU frequency. Decoder timing
     * at this frequency must still be measured before adopting it in player. */
    set_sys_clock_khz(120000,true);stdio_init_all();
    aic3206 codec;aic_pico_context bus;
    printf("CODEC_PROBE: zeros only; DAC stays MUTED; provisional board wiring\n");
    if(aic3206_pico_bind(&codec,&bus,i2c0,HYOTTOKO_I2C_SDA_PIN,HYOTTOKO_I2C_SCL_PIN,HYOTTOKO_AUDIO_RESET_PIN)!=AIC_OK)return 1;
    sleep_ms(100); /* board rails must already be verified stable externally */
    const uint32_t rates[]={8000,11025,12000,16000,22050,24000,32000,44100,48000};
    for(unsigned i=0;i<sizeof rates/sizeof rates[0];i++) {
        i2s_zero_clock clock={0};
        if(!i2s_zero_clock_start(&clock,pio0,0,HYOTTOKO_I2S_DATA_PIN,HYOTTOKO_I2S_BCLK_PIN,rates[i])) {
            aic3206_abort(&codec);printf("I2S_CLOCK_ERROR fs=%lu\n",(unsigned long)rates[i]);return 2;
        }
        aic_result e=aic3206_start(&codec,rates[i]);
        printf("CODEC_RESULT fs=%lu result=%u state=%u nominal_ppm=%ld\n",(unsigned long)rates[i],(unsigned)e,(unsigned)codec.state,(long)clock.nominal_error_ppm);
        if(e==AIC_OK){sleep_ms(500);e=aic3206_stop(&codec);}
        if(e!=AIC_OK)aic3206_abort(&codec);
        i2s_zero_clock_stop(&clock);
        if(e!=AIC_OK){printf("CODEC_FAULT: RESET held LOW\n");return 3;}
    }
    printf("CODEC_PROBE_SEQUENCE_DONE; analog operation has not been measured\n");
    while(true)tight_loop_contents();
}
