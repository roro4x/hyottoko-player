/* SPDX-License-Identifier: BSD-3-Clause */
#include "battery_monitor.h"
#include <stddef.h>
#include "board_pins.h"
#include "driver/gpio.h"
#include "esp_adc/adc_oneshot.h"
#include "esp_adc/adc_cali.h"
#include "esp_adc/adc_cali_scheme.h"
static adc_oneshot_unit_handle_t adc;
static adc_cali_handle_t calibration;
static adc_channel_t channel;
static bool initialized,ready,settling;
static uint32_t due,enabled_at;
static unsigned low_count,high_count;
static battery_reading reading;
static bool reached(uint32_t now,uint32_t at){return (int32_t)(now-at)>=0;}
esp_err_t battery_monitor_init(uint32_t now){
 if(initialized)return ESP_ERR_INVALID_STATE;
 initialized=true;reading.error=ESP_ERR_INVALID_STATE;
 /* Set output latch low BEFORE enabling its driver. External R27 is also low. */
 esp_err_t e=gpio_set_level(HYOTTOKO_BAT_SENSE_EN,0);
 if(e!=ESP_OK)goto failed;
 gpio_config_t config={.pin_bit_mask=1ULL<<HYOTTOKO_BAT_SENSE_EN,.mode=GPIO_MODE_OUTPUT};
 e=gpio_config(&config);if(e!=ESP_OK)goto failed;
 adc_unit_t unit;
 e=adc_oneshot_io_to_channel(HYOTTOKO_BAT_ADC,&unit,&channel);
 if(e!=ESP_OK)goto failed;
 if(unit!=ADC_UNIT_1||channel!=ADC_CHANNEL_3){e=ESP_ERR_INVALID_STATE;goto failed;}
 adc_cali_line_fitting_efuse_val_t factory;
 e=adc_cali_scheme_line_fitting_check_efuse(&factory);
 if(e!=ESP_OK)goto failed;
 if(factory==ADC_CALI_LINE_FITTING_EFUSE_VAL_DEFAULT_VREF){e=ESP_ERR_NOT_SUPPORTED;goto failed;}
 /* Zero default_vref also prevents silent fallback if eFuse calibration is
  * disabled in sdkconfig. Do not invent a nominal 1100mV reference. */
 adc_cali_line_fitting_config_t cal={.unit_id=unit,.atten=ADC_ATTEN_DB_12,
  .bitwidth=ADC_BITWIDTH_12,.default_vref=0};
 e=adc_cali_create_scheme_line_fitting(&cal,&calibration);if(e!=ESP_OK)goto failed;
 adc_oneshot_unit_init_cfg_t init={.unit_id=unit};
 e=adc_oneshot_new_unit(&init,&adc);if(e!=ESP_OK)goto failed;
 adc_oneshot_chan_cfg_t cfg={.atten=ADC_ATTEN_DB_12,.bitwidth=ADC_BITWIDTH_12};
 e=adc_oneshot_config_channel(adc,channel,&cfg);if(e!=ESP_OK)goto failed;
 ready=true;due=now;return ESP_OK;
failed:
 if(adc){adc_oneshot_del_unit(adc);adc=NULL;}
 if(calibration){adc_cali_delete_scheme_line_fitting(calibration);calibration=NULL;}
 gpio_set_level(HYOTTOKO_BAT_SENSE_EN,0);
 reading.error=e;return e;
}
bool battery_monitor_service(uint32_t now){
 if(!ready)return false;
 if(!settling){
  if(!reached(now,due))return false;
  esp_err_t e=gpio_set_level(HYOTTOKO_BAT_SENSE_EN,1);
  if(e!=ESP_OK){
   gpio_set_level(HYOTTOKO_BAT_SENSE_EN,0);
   reading.valid=false;reading.error=e;ready=false;return true;
  }
  enabled_at=now;settling=true;return false;
 }
 if((uint32_t)(now-enabled_at)<BATTERY_SETTLE_MS)return false;
 int sum=0,raw=0,mv=0;
 /* Discard first conversion, then calibrate each of 32 samples before
  * averaging (the ESP32 calibration LUT is nonlinear). No RTOS delay here. */
 esp_err_t e=adc_oneshot_read(adc,channel,&raw);
 for(unsigned i=0;e==ESP_OK&&i<32;i++){
  e=adc_oneshot_read(adc,channel,&raw);
  if(e!=ESP_OK)break;
  if(raw<=0||raw>=4095){e=ESP_ERR_INVALID_RESPONSE;break;}
  e=adc_cali_raw_to_voltage(calibration,raw,&mv);
  if(e==ESP_OK&&(mv<150||mv>2450))e=ESP_ERR_INVALID_RESPONSE;
  if(e==ESP_OK)sum+=mv;
 }
 /* Always turn divider off, including conversion/calibration failures. */
 esp_err_t off=gpio_set_level(HYOTTOKO_BAT_SENSE_EN,0);
 settling=false;due=now+BATTERY_PERIOD_MS;
 if(off!=ESP_OK){e=off;ready=false;}
 reading.error=e;reading.valid=e==ESP_OK;
 if(e!=ESP_OK){low_count=high_count=0;return true;}
 reading.millivolts=(sum*2+16)/32;reading.sampled_at=now;
 if(reading.millivolts<=BATTERY_WARNING_MV){
  high_count=0;if(low_count<3)low_count++;
  if(low_count==3)reading.low=true;
 }else if(reading.millivolts>=BATTERY_RECOVER_MV){
  low_count=0;if(high_count<3)high_count++;
  if(high_count==3)reading.low=false;
 }else low_count=high_count=0;
 return true;
}
battery_reading battery_monitor_get(uint32_t now){
 battery_reading out=reading;
 if(out.valid&&(uint32_t)(now-out.sampled_at)>BATTERY_STALE_MS){
  out.valid=false;out.error=ESP_ERR_TIMEOUT;
 }
 return out;
}
