/* SPDX-License-Identifier: BSD-3-Clause
 * Bluetooth pairing/reconnect application, with a read-only SD playlist.
 * Callbacks only copy owned event data; all control/NVS belongs to app_main.
 */
#include <stdio.h>
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <stdatomic.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "driver/gpio.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "nvs.h"
#include "nvs_flash.h"
#include "esp_bt.h"
#include "esp_bt_main.h"
#include "esp_gap_bt_api.h"
#include "esp_a2dp_api.h"
#include "audio_source.h"
#include "board_pins.h"
#include "bt_control.h"
#include "button.h"
#include "audio_output.h"
#include "battery_monitor.h"
static const char *TAG="hyottoko";
static bt_pcm_ring pcm;
static audio_output output;
static bt_control control;
static QueueHandle_t events;
static nvs_handle_t settings;
static bool producer_started;
static bool media_started,user_paused,ui_dirty,ui_store_error;
static unsigned volume=5;
static uint32_t ui_store_at;
static playback_resume_point boot_position;
static bool boot_position_valid;
static playback_resume_store checkpoint_store;
static _Atomic(uint32_t) underrun_frames,queue_overflow;
typedef enum {APP_CONTROL,APP_CONFIRM,APP_PIN,APP_AUTH,APP_MEDIA_ACK,APP_AUDIO_STATE} app_kind;
typedef struct {
 app_kind kind;bc_event ctrl;uint8_t address[6];
 bool min16;int cmd,status;char name[65];
} app_event;
static void post(const app_event *e){
 if(xQueueSend(events,e,0)!=pdTRUE)atomic_fetch_add(&queue_overflow,1);
}
static void a2dp_event(esp_a2d_cb_event_t kind,esp_a2d_cb_param_t *p){
 app_event e={.kind=APP_CONTROL};
 if(kind==ESP_A2D_PROF_STATE_EVT&&p->a2d_prof_stat.init_state==ESP_A2D_INIT_SUCCESS)e.ctrl.kind=BC_READY;
 else if(kind==ESP_A2D_CONNECTION_STATE_EVT){
  if(p->conn_stat.state==ESP_A2D_CONNECTION_STATE_CONNECTED)e.ctrl.kind=BC_LINK_UP;
  else if(p->conn_stat.state==ESP_A2D_CONNECTION_STATE_DISCONNECTED)e.ctrl.kind=BC_LINK_DOWN;
  else return;
  memcpy(e.ctrl.address,p->conn_stat.remote_bda,6);
 }else if(kind==ESP_A2D_MEDIA_CTRL_ACK_EVT){
  e.kind=APP_MEDIA_ACK;e.cmd=p->media_ctrl_stat.cmd;e.status=p->media_ctrl_stat.status;
 }else if(kind==ESP_A2D_AUDIO_STATE_EVT){
  e.kind=APP_AUDIO_STATE;e.status=p->audio_stat.state;memcpy(e.address,p->audio_stat.remote_bda,6);
 }else return;
 post(&e);
}
static int32_t audio_data(uint8_t *data,int32_t len){
 if(len==-1){audio_output_flush(&output);return 0;}
 if(!data||len<=0)return 0;
 if((len&3)!=0){memset(data,0,(size_t)len);return len;}
 size_t missing=audio_output_render(&output,data,(size_t)len/4);
 atomic_fetch_add_explicit(&underrun_frames,(uint32_t)missing,memory_order_relaxed);
 return len;
}
static void copy_name(char dst[65],const uint8_t *src,size_t n){
 if(n>64)n=64;
 for(size_t i=0;i<n;i++)dst[i]=(src[i]<32||src[i]==127)?'?':(char)src[i];
 dst[n]=0;
}
static void gap_event(esp_bt_gap_cb_event_t kind,esp_bt_gap_cb_param_t *p){
 app_event e={.kind=APP_CONTROL};
 switch(kind){
 case ESP_BT_GAP_DISC_RES_EVT:
  e.ctrl.kind=BC_FOUND;memcpy(e.ctrl.address,p->disc_res.bda,6);
  for(int i=0;i<p->disc_res.num_prop;i++){
   esp_bt_gap_dev_prop_t *prop=&p->disc_res.prop[i];
   if(prop->type==ESP_BT_GAP_DEV_PROP_BDNAME&&prop->val&&prop->len>0)
    copy_name(e.name,prop->val,(size_t)prop->len);
   if(prop->type==ESP_BT_GAP_DEV_PROP_EIR&&prop->val){
    uint8_t n=0;uint8_t *s=esp_bt_gap_resolve_eir_data(prop->val,ESP_BT_EIR_TYPE_CMPL_LOCAL_NAME,&n);
    if(!s)s=esp_bt_gap_resolve_eir_data(prop->val,ESP_BT_EIR_TYPE_SHORT_LOCAL_NAME,&n);
    if(s)copy_name(e.name,s,n);
   }
  }
  break;
 case ESP_BT_GAP_DISC_STATE_CHANGED_EVT:
  if(p->disc_st_chg.state!=ESP_BT_GAP_DISCOVERY_STOPPED)return;
  e.ctrl.kind=BC_SCAN_DONE;break;
 case ESP_BT_GAP_RMT_SRVCS_EVT:
  e.ctrl.kind=BC_SERVICE;memcpy(e.ctrl.address,p->rmt_srvcs.bda,6);
  e.ctrl.success=p->rmt_srvcs.stat==ESP_BT_STATUS_SUCCESS;
  /* Pinned IDF uuid128_be_to_esp_uuid compresses Bluetooth-base UUIDs.
     0x110B is Audio Sink; names and Class-of-Device are not profile proof. */
  for(int i=0;e.ctrl.success&&p->rmt_srvcs.uuid_list&&i<p->rmt_srvcs.num_uuids;i++){
   const esp_bt_uuid_t *u=&p->rmt_srvcs.uuid_list[i];
   if((u->len==ESP_UUID_LEN_16&&u->uuid.uuid16==0x110b)||
      (u->len==ESP_UUID_LEN_32&&u->uuid.uuid32==0x110b))e.ctrl.sink=true;
  }
  break;
 case ESP_BT_GAP_CFM_REQ_EVT:e.kind=APP_CONFIRM;memcpy(e.address,p->cfm_req.bda,6);break;
 case ESP_BT_GAP_PIN_REQ_EVT:
  e.kind=APP_PIN;memcpy(e.address,p->pin_req.bda,6);e.min16=p->pin_req.min_16_digit;break;
 case ESP_BT_GAP_AUTH_CMPL_EVT:e.kind=APP_AUTH;e.status=p->auth_cmpl.stat;break;
 default:return;
 }
 post(&e);
}
static void dispatch(const bc_actions *out,uint32_t now){
 for(size_t i=0;i<out->count;i++){
  const bc_action *a=&out->items[i];esp_err_t result=ESP_OK;
  /* SDK APIs take mutable pointers but do not transfer buffer ownership. */
  esp_bd_addr_t address;memcpy(address,a->address,6);
  switch(a->kind){
  case BC_ACT_SCAN:result=esp_bt_gap_start_discovery(ESP_BT_INQ_MODE_GENERAL_INQUIRY,10,0);break;
  case BC_ACT_CANCEL_SCAN:result=esp_bt_gap_cancel_discovery();break;
  case BC_ACT_SERVICE:result=esp_bt_gap_get_remote_services(address);break;
  case BC_ACT_CONNECT:result=esp_a2d_source_connect(address);break;
  case BC_ACT_DISCONNECT:result=esp_a2d_source_disconnect(address);break;
  case BC_ACT_STORE:
   result=nvs_set_blob(settings,"peer_v1",address,6);
   if(result==ESP_OK)result=nvs_commit(settings);
   bt_control_store_result(&control,result==ESP_OK);break;
  case BC_ACT_AUDIO_START:
   audio_output_probe(&output,false);
   audio_output_online(&output,false);
   if(!producer_started)producer_started=audio_source_start(&pcm,boot_position_valid?&boot_position:NULL);
   if(producer_started){
    if(media_started)audio_output_online(&output,true);
    else result=esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY);
   }
   else result=ESP_ERR_NO_MEM;
   break;
  case BC_ACT_AUDIO_PROBE:
   media_started=false;audio_output_online(&output,false);
   result=esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY);break;
  }
  ESP_LOGI(TAG,"action=%d status=%s",a->kind,esp_err_to_name(result));
  if(result!=ESP_OK)bt_control_call_failed(&control,a,now);
 }
}
static void step(const bc_event *e,uint32_t now){
 bc_actions out;bc_state before=control.state;bc_reason reason=control.reason;
 bt_control_step(&control,e,now,&out);dispatch(&out,now);
 if(control.state!=BC_CONNECTED)audio_output_online(&output,false);
 if(control.state!=BC_CONNECTED&&control.state!=BC_VERIFY)media_started=false;
 audio_output_probe(&output,control.state==BC_VERIFY&&media_started);
 if(before!=control.state||reason!=control.reason)
  ESP_LOGI(TAG,"link state=%d reason=%d candidates=%u sinks=%u",control.state,control.reason,control.count,control.sinks);
 if(control.state==BC_CONFIRM&&(before!=BC_CONFIRM||e->kind==BC_NEXT||e->kind==BC_PREVIOUS))
  ESP_LOGI(TAG,"Choose sink %u/%u; PLAY to %s; PREV/NEXT selects; hold PLAY cancels",
   control.selection+1,control.sinks,control.sinks>1?"audition":"connect");
 if(control.state==BC_VERIFY&&before!=BC_VERIFY)
  ESP_LOGI(TAG,"Audition only: listen for two low-level tones; PLAY accepts, PREV/NEXT rejects, hold PLAY cancels");
}
static void led(uint32_t now){
 bool on=false;uint32_t p=now%2000u;
 switch(control.state){
 case BC_SCANNING:case BC_RESOLVING:case BC_CANCELLING:on=(now/150u)%2u==0;break;
 case BC_CONFIRM:
  if(control.sinks==1)on=p<100u||(p>=300u&&p<400u);
  else{
   uint32_t q=(now-control.choice_at)%4000u;
   on=q<(control.selection+1u)*400u&&q%400u<150u;
  }
  break;
 case BC_VERIFY:on=p<700u;break;
 case BC_CONNECTING:case BC_RETRY:case BC_DISCONNECTING:on=(now/500u)%2u==0;break;
 case BC_CONNECTED:
  if(control.save_dirty||ui_store_error||checkpoint_store.error||(producer_started&&audio_source_get_state()==AUDIO_SOURCE_ERROR))on=p<100u||(p>=200u&&p<300u)||(p>=400u&&p<500u);
  else {
   battery_reading battery=battery_monitor_get(now);
   /* Long pulse every 2s: provisional low-voltage warning; fault/pairing
    * indications retain priority. No shutdown based on this estimate. */
   on=battery.valid&&battery.low?p<1000u:(user_paused?p<500u:now%3000u<30u);
  }
  break;
 case BC_FAULT:on=(now/60u)%2u==0;break;
 case BC_IDLE:
  if(!control.ready)on=(now/250u)%2u==0;
  else if(control.reason!=BC_REASON_NONE)on=p<100u||(p>=200u&&p<300u)||(p>=400u&&p<500u);
  else on=p<100u;
  break;
 }
 gpio_set_level(HYOTTOKO_LED_STATUS,on);
}
void app_main(void){
 bt_pcm_init(&pcm);audio_output_init(&output,&pcm);
 atomic_init(&underrun_frames,0);atomic_init(&queue_overflow,0);
 events=xQueueCreate(32,sizeof(app_event));assert(events);
 gpio_config_t input={.pin_bit_mask=(1ULL<<HYOTTOKO_KEY_PLAY_N)|(1ULL<<HYOTTOKO_KEY_VOL_DOWN_N)|(1ULL<<HYOTTOKO_KEY_VOL_UP_N)|(1ULL<<HYOTTOKO_KEY_PREV_N)|(1ULL<<HYOTTOKO_KEY_NEXT_N),.mode=GPIO_MODE_INPUT};
 gpio_config_t led_config={.pin_bit_mask=1ULL<<HYOTTOKO_LED_STATUS,.mode=GPIO_MODE_OUTPUT};
 ESP_ERROR_CHECK(gpio_config(&input));ESP_ERROR_CHECK(gpio_config(&led_config));
 gpio_set_level(HYOTTOKO_LED_STATUS,0);
 /* Never erase calibration/bonds/settings automatically on NVS errors. */
 ESP_ERROR_CHECK(nvs_flash_init());ESP_ERROR_CHECK(nvs_open("hyottoko",NVS_READWRITE,&settings));
 uint8_t saved[6]={0};size_t n=sizeof(saved);
 esp_err_t e=nvs_get_blob(settings,"peer_v1",saved,&n);
 if(e!=ESP_OK||n!=6||!bt_address_valid(saved))memset(saved,0,sizeof(saved));
 bt_control_init(&control,saved);
 /* Holding PLAY while powering on bypasses reconnect to an unavailable peer. */
 control.auto_connect=gpio_get_level(HYOTTOKO_KEY_PLAY_N)!=0;
 uint8_t ui[4]={0};n=sizeof(ui);
 if(nvs_get_blob(settings,"ui_v1",ui,&n)==ESP_OK&&n==4&&ui[0]==1&&ui[1]<=8&&ui[2]<=1&&ui[3]==0){
  volume=ui[1];user_paused=ui[2]!=0;
 }
 audio_output_volume(&output,volume);audio_output_pause(&output,user_paused);
 uint8_t resume_blob[PLAYBACK_RESUME_BYTES];n=sizeof(resume_blob);
 if(nvs_get_blob(settings,"resume_v1",resume_blob,&n)==ESP_OK&&
    playback_resume_decode(&boot_position,resume_blob,n))boot_position_valid=true;
 playback_resume_store_init(&checkpoint_store,boot_position_valid?resume_blob:NULL,boot_position_valid?n:0,
    (uint32_t)(esp_timer_get_time()/1000));
 ESP_ERROR_CHECK(esp_bt_controller_mem_release(ESP_BT_MODE_BLE));
 esp_bt_controller_config_t cfg=BT_CONTROLLER_INIT_CONFIG_DEFAULT();
 ESP_ERROR_CHECK(esp_bt_controller_init(&cfg));ESP_ERROR_CHECK(esp_bt_controller_enable(ESP_BT_MODE_CLASSIC_BT));
 ESP_ERROR_CHECK(esp_bluedroid_init());ESP_ERROR_CHECK(esp_bluedroid_enable());
 ESP_ERROR_CHECK(esp_bt_gap_register_callback(gap_event));
 ESP_ERROR_CHECK(esp_bt_gap_set_device_name("Hyottoko"));
 esp_bt_io_cap_t iocap=ESP_BT_IO_CAP_NONE;
 ESP_ERROR_CHECK(esp_bt_gap_set_security_param(ESP_BT_SP_IOCAP_MODE,&iocap,sizeof(iocap)));
 ESP_ERROR_CHECK(esp_bt_gap_set_scan_mode(ESP_BT_NON_CONNECTABLE,ESP_BT_NON_DISCOVERABLE));
 ESP_ERROR_CHECK(esp_a2d_register_callback(a2dp_event));
 ESP_ERROR_CHECK(esp_a2d_source_init());ESP_ERROR_CHECK(esp_a2d_source_register_data_callback(audio_data));
 uint32_t now=(uint32_t)(esp_timer_get_time()/1000),stats=now;
 esp_err_t battery_init=battery_monitor_init(now);
 if(battery_init!=ESP_OK)ESP_LOGW(TAG,"Battery measurement unavailable: %s",esp_err_to_name(battery_init));
 button_state play,down,up;button_init(&play,now);button_init(&down,now);button_init(&up,now);
 button_state previous,next;button_init(&previous,now);button_init(&next,now);
 bool overflow_latched=false;
 ESP_LOGI(TAG,"Hold PLAY 3s to scan; one sink: PLAY connects; multiple: PREV/NEXT, PLAY auditions then accepts. saved=%u",control.saved_valid);
 for(;;){
  app_event event;bool received=xQueueReceive(events,&event,pdMS_TO_TICKS(20))==pdTRUE;
  now=(uint32_t)(esp_timer_get_time()/1000);
  if(battery_monitor_service(now)){
   battery_reading battery=battery_monitor_get(now);
   if(battery.valid)ESP_LOGI(TAG,"Battery estimate=%dmV low=%u (nominal divider; not SOC)",battery.millivolts,battery.low);
   else ESP_LOGW(TAG,"Battery measurement failed: %s",esp_err_to_name(battery.error));
  }
  if(atomic_load(&queue_overflow)&&!overflow_latched){
   overflow_latched=true;ESP_LOGE(TAG,"Lost control event; fail closed until reset");
   esp_bt_gap_cancel_discovery();
   if(bt_address_valid(control.target))esp_a2d_source_disconnect(control.target);
   control.state=BC_FAULT;control.fence=BC_FAULT;control.reason=BC_REASON_SDK_ERROR;
   media_started=false;audio_output_online(&output,false);
   audio_output_probe(&output,false);
  }
  if(received){
   if(event.kind==APP_CONTROL){
    if(event.ctrl.kind==BC_FOUND)ESP_LOGI(TAG,"found %02x:%02x:%02x:%02x:%02x:%02x %s",
     event.ctrl.address[0],event.ctrl.address[1],event.ctrl.address[2],event.ctrl.address[3],event.ctrl.address[4],event.ctrl.address[5],event.name);
    step(&event.ctrl,now);
   }else if(event.kind==APP_CONFIRM){
    esp_bt_gap_ssp_confirm_reply(event.address,bt_control_pairing_allowed(&control,event.address));
   }else if(event.kind==APP_PIN){
    esp_bt_pin_code_t pin={'0','0','0','0'};
    bool allow=!event.min16&&bt_control_pairing_allowed(&control,event.address);
    esp_bt_gap_pin_reply(event.address,allow,allow?4:0,pin);
   }else if(event.kind==APP_AUTH)ESP_LOGI(TAG,"Authentication status=%d",event.status);
   else if(event.kind==APP_MEDIA_ACK){
    if((control.state==BC_CONNECTED||control.state==BC_VERIFY)&&!media_started&&event.status==ESP_A2D_MEDIA_CTRL_ACK_SUCCESS&&event.cmd==ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY){
     esp_err_t result=esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_START);
     if(result!=ESP_OK)ESP_LOGE(TAG,"Media START: %s",esp_err_to_name(result));
    }
    /* A failed duplicate command must not mute an already STARTED stream. */
    ESP_LOGI(TAG,"Media ack cmd=%d status=%d",event.cmd,event.status);
   }else if(event.kind==APP_AUDIO_STATE&&(control.state==BC_CONNECTED||control.state==BC_VERIFY)&&memcmp(event.address,control.target,6)==0){
    /* Gate PCM on the address-qualified stream event, not merely a START ack. */
    media_started=event.status==ESP_A2D_AUDIO_STATE_STARTED;
    audio_output_online(&output,media_started&&control.state==BC_CONNECTED);
    audio_output_probe(&output,media_started&&control.state==BC_VERIFY);
    ESP_LOGI(TAG,"Audio stream state=%d",event.status);
   }
  }
  if(control.state==BC_VERIFY&&!control.probe_ready&&audio_output_probe_ready(&output)){
   bc_event ready={.kind=BC_PROBE_READY};memcpy(ready.address,control.target,6);step(&ready,now);
  }
  button_event b=button_update(&play,gpio_get_level(HYOTTOKO_KEY_PLAY_N)==0,now);
  bc_event input_event={.kind=b==BUTTON_LONG?BC_PAIR:BC_PLAY};
  if(b==BUTTON_SHORT&&control.state==BC_CONNECTED){
   if(media_started)user_paused=!user_paused;
   else{
    user_paused=false;esp_err_t result=esp_a2d_media_ctrl(ESP_A2D_MEDIA_CTRL_CHECK_SRC_RDY);
    if(result!=ESP_OK)ESP_LOGE(TAG,"Media retry: %s",esp_err_to_name(result));
   }
   audio_output_pause(&output,user_paused);
   if(user_paused)playback_resume_store_soon(&checkpoint_store,now);
   ui_dirty=true;ui_store_at=now+2000u;ESP_LOGI(TAG,"Paused=%u",user_paused);
  }else if(b!=BUTTON_NONE)step(&input_event,now);
  button_event vd=button_update(&down,gpio_get_level(HYOTTOKO_KEY_VOL_DOWN_N)==0,now);
  button_event vu=button_update(&up,gpio_get_level(HYOTTOKO_KEY_VOL_UP_N)==0,now);
  unsigned old_volume=volume;
  if((vd!=BUTTON_NONE)!=(vu!=BUTTON_NONE)){
   if(vd!=BUTTON_NONE&&volume>0)volume--;
   if(vu!=BUTTON_NONE&&volume<8)volume++;
  }
  if(volume!=old_volume){
   audio_output_volume(&output,volume);ui_dirty=true;ui_store_at=now+2000u;
   ESP_LOGI(TAG,"Volume level=%u",volume);
  }
  button_event prev_event=button_update(&previous,gpio_get_level(HYOTTOKO_KEY_PREV_N)==0,now);
  button_event next_event=button_update(&next,gpio_get_level(HYOTTOKO_KEY_NEXT_N)==0,now);
  if((prev_event!=BUTTON_NONE)!=(next_event!=BUTTON_NONE)){
   if(control.state==BC_CONFIRM||control.state==BC_VERIFY||
      (control.trial&&(control.state==BC_CONNECTING||control.state==BC_DISCONNECTING||control.state==BC_RETRY))){
    if(b==BUTTON_NONE){bc_event choice={.kind=prev_event!=BUTTON_NONE?BC_PREVIOUS:BC_NEXT};step(&choice,now);}
   }else if(b==BUTTON_NONE){
    if(!audio_source_skip(prev_event!=BUTTON_NONE?-1:1))ESP_LOGW(TAG,"Track request rejected: source not ready or command queue full");
    else playback_resume_store_soon(&checkpoint_store,now);
   }
  }
  if(ui_dirty&&(int32_t)(now-ui_store_at)>=0){
   uint8_t record[4]={1,(uint8_t)volume,(uint8_t)user_paused,0};
   esp_err_t result=nvs_set_blob(settings,"ui_v1",record,sizeof(record));
   if(result==ESP_OK)result=nvs_commit(settings);
   ui_store_error=result!=ESP_OK;ui_dirty=ui_store_error;ui_store_at=now+30000u;
   if(ui_store_error)ESP_LOGE(TAG,"UI state save: %s",esp_err_to_name(result));
  }
  playback_resume_point position;
  if(producer_started&&audio_source_resume_point(&position)){
   /* The producer publishes qualified explicit selections or consumed PCM
    * progress. Changed tracks get a short debounce; ongoing commits are at
    * most once per 30s. Failures keep the pending point for a later retry. */
   playback_resume_store_offer(&checkpoint_store,&position,now);
  }
  if(playback_resume_store_due(&checkpoint_store,now)){
   esp_err_t result=nvs_set_blob(settings,"resume_v1",checkpoint_store.pending,sizeof(checkpoint_store.pending));
   if(result==ESP_OK)result=nvs_commit(settings);
   playback_resume_store_result(&checkpoint_store,result==ESP_OK,now);
   if(checkpoint_store.error)ESP_LOGE(TAG,"Playback checkpoint save: %s",esp_err_to_name(result));
  }
  bc_event tick={.kind=BC_TICK};step(&tick,now);led(now);
  if((uint32_t)(now-stats)>=10000u){
   stats=now;ESP_LOGI(TAG,"underrun_frames=%lu heap_free=%lu heap_min=%lu app_stack_free_min=%lu",
    (unsigned long)atomic_load(&underrun_frames),(unsigned long)esp_get_free_heap_size(),
    (unsigned long)esp_get_minimum_free_heap_size(),(unsigned long)uxTaskGetStackHighWaterMark(NULL));
  }
 }
}
