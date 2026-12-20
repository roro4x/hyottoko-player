/* SPDX-License-Identifier: BSD-3-Clause
 * Actual monitor C with deterministic SDK boundary, not ADC silicon emulation. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "battery_monitor.h"
#include "battery_sdk.h"
#include "board_pins.h"
static int stage,fail_stage,missing,mapped_wrong,gate,adc_live,cal_live;
static int reads,conversions,read_fail,cal_fail,raw_value=1750,cal_value=-1;
static int gate_on_fail,gate_off_fail;
static int varying;
static esp_err_t operation(void){return ++stage==fail_stage?ESP_FAIL:ESP_OK;}
esp_err_t gpio_set_level(int pin,int value){
 assert(pin==HYOTTOKO_BAT_SENSE_EN);
 if(!stage){esp_err_t e=operation();if(e)return e;}
 if((value&&gate_on_fail)||(!value&&gate_off_fail))return ESP_FAIL;
 gate=value;return ESP_OK;
}
esp_err_t gpio_config(const gpio_config_t *c){
 assert(c->mode==GPIO_MODE_OUTPUT&&c->pin_bit_mask==(1ULL<<HYOTTOKO_BAT_SENSE_EN));
 assert(gate==0);return operation();
}
esp_err_t adc_oneshot_io_to_channel(int io,adc_unit_t *u,adc_channel_t *c){
 assert(io==HYOTTOKO_BAT_ADC);*u=mapped_wrong?1:ADC_UNIT_1;*c=ADC_CHANNEL_3;return operation();
}
esp_err_t adc_cali_scheme_line_fitting_check_efuse(adc_cali_line_fitting_efuse_val_t *v){
 *v=missing?ADC_CALI_LINE_FITTING_EFUSE_VAL_DEFAULT_VREF:ADC_CALI_LINE_FITTING_EFUSE_VAL_EFUSE_VREF;
 return operation();
}
esp_err_t adc_cali_create_scheme_line_fitting(const adc_cali_line_fitting_config_t *c,adc_cali_handle_t *h){
 assert(c->unit_id==ADC_UNIT_1&&c->atten==ADC_ATTEN_DB_12&&c->bitwidth==12&&c->default_vref==0);
 esp_err_t e=operation();if(!e){cal_live=1;*h=&cal_live;}return e;
}
esp_err_t adc_oneshot_new_unit(const adc_oneshot_unit_init_cfg_t *c,adc_oneshot_unit_handle_t *h){
 assert(c->unit_id==ADC_UNIT_1);esp_err_t e=operation();if(!e){adc_live=1;*h=&adc_live;}return e;
}
esp_err_t adc_oneshot_config_channel(adc_oneshot_unit_handle_t h,int channel,const adc_oneshot_chan_cfg_t *c){
 assert(h==&adc_live&&channel==3&&c->atten==ADC_ATTEN_DB_12&&c->bitwidth==12);return operation();
}
esp_err_t adc_oneshot_del_unit(adc_oneshot_unit_handle_t h){assert(h==&adc_live&&adc_live);adc_live=0;return ESP_OK;}
esp_err_t adc_cali_delete_scheme_line_fitting(adc_cali_handle_t h){assert(h==&cal_live&&cal_live);cal_live=0;return ESP_OK;}
esp_err_t adc_oneshot_read(adc_oneshot_unit_handle_t h,int channel,int *raw){
 assert(h==&adc_live&&channel==3&&gate==1);reads++;*raw=varying?(reads%2?1700:1800):raw_value;
 return reads==read_fail?ESP_FAIL:ESP_OK;
}
esp_err_t adc_cali_raw_to_voltage(adc_cali_handle_t h,int raw,int *mv){
 assert(h==&cal_live&&gate==1);conversions++;*mv=cal_value<0?raw:cal_value;
 if(varying)*mv=raw==1700?1000:2001;
 return conversions==cal_fail?ESP_FAIL:ESP_OK;
}
static battery_reading measure(uint32_t at){
 assert(!battery_monitor_service(at));assert(gate==1);
 int before=reads;assert(!battery_monitor_service(at+79));assert(reads==before);
 assert(battery_monitor_service(at+80));
 assert(gate==0||gate_off_fail);
 return battery_monitor_get(at+80);
}
int main(int argc,char **argv){
 assert(argc>=2);const char *mode=argv[1];
 if(!strcmp(mode,"missing"))missing=1;
 if(!strcmp(mode,"mapping"))mapped_wrong=1;
 if(!strcmp(mode,"init")){assert(argc==3);fail_stage=atoi(argv[2]);}
 uint32_t start=!strcmp(mode,"wrap")?UINT32_MAX-30u:100u;
 esp_err_t result=battery_monitor_init(start);
 if(missing||mapped_wrong||fail_stage){
  assert(result!=ESP_OK);assert(!adc_live&&!cal_live&&!gate);
  assert(!battery_monitor_get(start).valid&&!battery_monitor_service(start+100));
 }else{
  assert(result==ESP_OK&&adc_live&&cal_live&&!gate);
  assert(!battery_monitor_get(start).valid);
  if(!strcmp(mode,"read")){assert(argc==3);read_fail=atoi(argv[2]);}
  if(!strcmp(mode,"cal")){assert(argc==3);cal_fail=atoi(argv[2]);}
  if(!strcmp(mode,"rail")){assert(argc==3);raw_value=atoi(argv[2]);}
  if(!strcmp(mode,"range")){assert(argc==3);cal_value=atoi(argv[2]);}
  if(!strcmp(mode,"off"))gate_off_fail=1;
  if(!strcmp(mode,"average"))varying=1;
  if(!strcmp(mode,"on")){
   gate_on_fail=1;assert(battery_monitor_service(start));assert(!gate);
   assert(!battery_monitor_get(start).valid&&!battery_monitor_service(start+10000));
  }else{
   battery_reading b=measure(start);
   if(varying){assert(b.valid&&b.millivolts==3001&&reads==33&&conversions==32);}
   else if(read_fail||cal_fail||raw_value==0||raw_value==4095||cal_value>=0||gate_off_fail){
    assert(!b.valid&&b.error!=ESP_OK);
    assert(!battery_monitor_service(start+100));
    if(!gate_off_fail){
     read_fail=cal_fail=0;raw_value=1900;cal_value=-1;
     b=measure(start+10080);assert(b.valid&&b.millivolts==3800);
    }
   }else{
    assert(b.valid&&b.millivolts==3500&&!b.low&&reads==33&&conversions==32);
    assert(!battery_monitor_service(start+10079));
    b=measure(start+10080);assert(!b.low);
    b=measure(start+20160);assert(b.low);
    assert(battery_monitor_get(b.sampled_at+BATTERY_STALE_MS).valid);
    assert(!battery_monitor_get(b.sampled_at+BATTERY_STALE_MS+1).valid);
    /* Mid-band samples break consecutive counts without clearing warning. */
    raw_value=1800;b=measure(start+30240);assert(b.low);
    raw_value=1900;b=measure(start+40320);assert(b.low);
    raw_value=1800;b=measure(start+50400);assert(b.low);
    raw_value=1900;b=measure(start+60480);assert(b.low);
    b=measure(start+70560);assert(b.low);
    b=measure(start+80640);assert(!b.low);
   }
  }
 }
 assert(battery_monitor_init(start)==ESP_ERR_INVALID_STATE);
 puts("battery monitor SDK-boundary assertions PASS");return 0;
}
