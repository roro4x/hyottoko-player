/* SPDX-License-Identifier: BSD-3-Clause */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "bt_control.h"
#include "button.h"
#include "pairing_tone.h"
static const uint8_t A[6]={1,2,3,4,5,6},B[6]={2,3,4,5,6,7},C[6]={3,4,5,6,7,8};
static bt_control c;static bc_actions out;static uint32_t now;
static void send(bc_event_kind k,const uint8_t *address,bool ok,bool sink){
 bc_event e={.kind=k,.success=ok,.sink=sink};if(address)memcpy(e.address,address,6);
 bt_control_step(&c,&e,now,&out);assert(out.count<=BT_CTRL_MAX_ACTIONS);
}
static void action(bc_action_kind k,const uint8_t *address){
 assert(out.count==1&&out.items[0].kind==k);
 if(address)assert(memcmp(out.items[0].address,address,6)==0);
}
static void fresh(const uint8_t *saved,uint32_t start){bt_control_init(&c,saved);now=start;send(BC_READY,NULL,true,false);}
static void pairing(void){
 fresh(NULL,100);assert(out.count==0);send(BC_PAIR,NULL,true,false);action(BC_ACT_SCAN,NULL);
 send(BC_FOUND,B,true,false);assert(c.count==1);send(BC_FOUND,B,true,false);assert(c.count==1);
 send(BC_FOUND,C,true,false);send(BC_SCAN_DONE,NULL,true,false);action(BC_ACT_SERVICE,B);
 send(BC_SERVICE,A,true,true);assert(out.count==0&&c.index==0);
 send(BC_SERVICE,B,true,true);action(BC_ACT_SERVICE,C);
 send(BC_SERVICE,C,true,false);assert(out.count==0&&c.state==BC_CONFIRM&&!c.saved_valid);
 send(BC_TICK,NULL,true,false);assert(out.count==0);
 send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,B);assert(!c.saved_valid);
 assert(bt_control_pairing_allowed(&c,B)&&!bt_control_pairing_allowed(&c,A));
 send(BC_LINK_UP,A,true,false);action(BC_ACT_DISCONNECT,A);assert(c.state==BC_CONNECTING);
 send(BC_LINK_UP,B,true,false);assert(out.count==2&&out.items[0].kind==BC_ACT_STORE&&out.items[1].kind==BC_ACT_AUDIO_START);
 assert(c.state==BC_CONNECTED&&c.save_dirty&&memcmp(c.saved,B,6)==0);
 bt_control_store_result(&c,false);assert(c.save_dirty);
 send(BC_LINK_DOWN,B,true,false);assert(c.state==BC_RETRY);now+=999;
 send(BC_TICK,NULL,true,false);assert(out.count==0);now++;
 send(BC_TICK,NULL,true,false);action(BC_ACT_CONNECT,B);
 send(BC_LINK_UP,B,true,false);assert(out.count==2&&out.items[0].kind==BC_ACT_STORE);
 bt_control_store_result(&c,true);assert(!c.save_dirty);
 send(BC_LINK_UP,B,true,false);assert(out.count==0);/* duplicate terminal */
 send(BC_LINK_DOWN,B,true,false);now+=1000;send(BC_TICK,NULL,true,false);action(BC_ACT_CONNECT,B);
 send(BC_LINK_UP,B,true,false);action(BC_ACT_AUDIO_START,B);
}
static void ambiguous(bool incomplete){
 fresh(NULL,100);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_FOUND,C,true,false);
 send(BC_SCAN_DONE,NULL,true,false);action(BC_ACT_SERVICE,B);
 send(BC_SERVICE,B,true,true);send(BC_SERVICE,C,!incomplete,true);
 if(incomplete){
  assert(c.state==BC_IDLE&&c.reason==BC_REASON_INCOMPLETE&&!c.saved_valid&&out.count==0);
  send(BC_PLAY,NULL,true,false);assert(out.count==0);return;
 }
 assert(c.state==BC_CONFIRM&&c.sinks==2&&c.selection==0&&!c.saved_valid&&out.count==0);
 send(BC_NEXT,NULL,true,false);assert(c.selection==1&&!memcmp(c.selected,C,6)&&out.count==0);
 send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,C);assert(c.trial&&!c.saved_valid);
 send(BC_LINK_UP,C,true,false);action(BC_ACT_AUDIO_PROBE,C);assert(c.state==BC_VERIFY&&!c.saved_valid);
 assert(bt_control_pairing_allowed(&c,C)&&!bt_control_pairing_allowed(&c,B));
 send(BC_LINK_UP,C,true,false);assert(out.count==0&&c.state==BC_VERIFY);
 send(BC_LINK_UP,B,true,false);action(BC_ACT_DISCONNECT,B);assert(c.state==BC_VERIFY);
 send(BC_PLAY,NULL,true,false);assert(out.count==0&&c.state==BC_VERIFY&&!c.saved_valid);
 send(BC_PROBE_READY,B,true,false);assert(!c.probe_ready);
 send(BC_PROBE_READY,C,true,false);assert(c.probe_ready);
 send(BC_PLAY,NULL,true,false);assert(c.state==BC_CONNECTED&&!c.trial&&c.saved_valid);
 assert(out.count==2&&out.items[0].kind==BC_ACT_STORE&&out.items[1].kind==BC_ACT_AUDIO_START);
 assert(!memcmp(c.saved,C,6));
}
static void two_sinks(void){
 fresh(A,UINT32_MAX-50u);/* preserve previous saved peer throughout audition */
 send(BC_PAIR,NULL,true,false);send(BC_LINK_DOWN,A,true,false);action(BC_ACT_SCAN,NULL);
 send(BC_FOUND,B,true,false);send(BC_FOUND,C,true,false);send(BC_SCAN_DONE,NULL,true,false);
 send(BC_SERVICE,B,true,true);send(BC_SERVICE,C,true,true);assert(c.state==BC_CONFIRM);
 send(BC_PREVIOUS,NULL,true,false);assert(c.selection==1);
 send(BC_NEXT,NULL,true,false);assert(c.selection==0);
 send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,B);
 send(BC_LINK_UP,B,true,false);action(BC_ACT_AUDIO_PROBE,B);
 assert(!memcmp(c.saved,A,6)&&!c.save_dirty);
}
static void trial_edges(void){
 two_sinks();send(BC_NEXT,NULL,true,false);action(BC_ACT_DISCONNECT,B);
 assert(c.state==BC_DISCONNECTING);send(BC_PLAY,NULL,true,false);assert(out.count==0);
 send(BC_LINK_DOWN,C,true,false);assert(out.count==0&&c.state==BC_DISCONNECTING);
 send(BC_LINK_UP,B,true,false);action(BC_ACT_DISCONNECT,B);
 send(BC_LINK_DOWN,B,true,false);assert(c.state==BC_CONFIRM&&c.selection==1&&out.count==0);
 send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,C);
 send(BC_LINK_UP,C,true,false);action(BC_ACT_AUDIO_PROBE,C);
 send(BC_PREVIOUS,NULL,true,false);action(BC_ACT_DISCONNECT,C);
 send(BC_LINK_DOWN,C,true,false);assert(c.state==BC_CONFIRM&&c.selection==0&&!memcmp(c.saved,A,6));
 two_sinks();now=c.deadline-1;send(BC_TICK,NULL,true,false);assert(out.count==0);
 now++;send(BC_TICK,NULL,true,false);action(BC_ACT_DISCONNECT,B);
 assert(c.reason==BC_REASON_TIMEOUT);send(BC_LINK_DOWN,B,true,false);
 assert(c.state==BC_IDLE&&c.reason==BC_REASON_TIMEOUT&&!memcmp(c.saved,A,6));
 two_sinks();send(BC_PAIR,NULL,true,false);action(BC_ACT_DISCONNECT,B);
 send(BC_LINK_DOWN,B,true,false);assert(c.state==BC_IDLE&&c.reason==BC_REASON_CANCELLED);
 assert(!memcmp(c.saved,A,6));
 two_sinks();send(BC_LINK_DOWN,B,true,false);
 assert(c.state==BC_CONFIRM&&c.reason==BC_REASON_CONNECT_FAILED&&out.count==0&&!memcmp(c.saved,A,6));
 two_sinks();send(BC_NEXT,NULL,true,false);bc_action a=out.items[0];
 bt_control_call_failed(&c,&a,now);assert(c.state==BC_FAULT);
 send(BC_PLAY,NULL,true,false);assert(out.count==0);
 send(BC_LINK_DOWN,B,true,false);assert(c.state==BC_IDLE&&!memcmp(c.saved,A,6));
 /* Failed trial connections return to explicit choice after three attempts. */
 two_sinks();send(BC_LINK_DOWN,B,true,false);send(BC_PLAY,NULL,true,false);
 for(unsigned i=1;i<=3;i++){
  a=out.items[0];bt_control_call_failed(&c,&a,now);
  if(i<3){assert(c.state==BC_RETRY);now=c.deadline;send(BC_TICK,NULL,true,false);action(BC_ACT_CONNECT,B);}
 }
 assert(c.state==BC_CONFIRM&&c.reason==BC_REASON_CONNECT_FAILED&&!memcmp(c.saved,A,6));
 two_sinks();send(BC_LINK_DOWN,B,true,false);send(BC_PLAY,NULL,true,false);
 a=out.items[0];bt_control_call_failed(&c,&a,now);assert(c.state==BC_RETRY);
 send(BC_NEXT,NULL,true,false);assert(c.state==BC_CONFIRM&&c.selection==1&&out.count==0&&!memcmp(c.saved,A,6));
 /* Full qualified list, wrap, and non-selectable event isolation. */
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);
 for(unsigned i=1;i<=8;i++){uint8_t a6[6]={0};a6[0]=(uint8_t)i;send(BC_FOUND,a6,true,false);}
 send(BC_SCAN_DONE,NULL,true,false);
 for(unsigned i=1;i<=8;i++){uint8_t a6[6]={0};a6[0]=(uint8_t)i;send(BC_SERVICE,a6,true,true);}
 assert(c.state==BC_CONFIRM&&c.sinks==8);
 for(unsigned i=0;i<24;i++){send(BC_NEXT,NULL,true,false);assert(c.selection==(i+1)%8&&c.selected[0]==c.selection+1);}
 send(BC_PREVIOUS,NULL,true,false);assert(c.selection==7&&c.selected[0]==8);
 send(BC_PLAY,NULL,true,false);assert(c.state==BC_CONNECTING&&c.target[0]==8);
 send(BC_NEXT,NULL,true,false);assert(c.state==BC_DISCONNECTING&&out.count==1&&out.items[0].kind==BC_ACT_DISCONNECT&&c.target[0]==8);
 uint8_t last[6]={8};send(BC_LINK_DOWN,last,true,false);assert(c.state==BC_CONFIRM&&c.selection==0&&out.count==0);
}
static int sample(const uint8_t *b){uint16_t u=(uint16_t)b[0]|((uint16_t)b[1]<<8);return u<32768u?u:(int)u-65536;}
static void tones(void){
 static uint8_t whole[88201*4],chunks[88201*4];pairing_tone a,b;
 pairing_tone_init(&a);memset(whole,0xa5,32);
 assert(!pairing_tone_render(&a,whole,8));for(unsigned i=0;i<32;i++)assert(whole[i]==0xa5);
 pairing_tone_set_active(&a,true);assert(!pairing_tone_ready(&a));assert(pairing_tone_render(&a,whole,88201));assert(pairing_tone_ready(&a));
 unsigned nonzero=0;int peak=0,last=0;
 for(unsigned i=0;i<88201;i++){
  int value=sample(whole+4*i);assert(value==sample(whole+4*i+2)&&value>=-512&&value<=512);
  unsigned pos=i%88200;
  if(!((pos<4410)||(pos>=13230&&pos<17640)))assert(value==0);
  if(value)nonzero++;
  if(value>peak)peak=value;
  assert(value-last<=102&&last-value<=102);last=value;
 }
 assert(nonzero>7000&&peak==512&&sample(whole)==0&&sample(whole+4*88200)==0);
 pairing_tone_init(&b);pairing_tone_set_active(&b,true);
 for(unsigned off=0;off<88201;){unsigned n=97;if(n>88201-off)n=88201-off;
  assert(pairing_tone_render(&b,chunks+4*off,n));off+=n;}
 assert(!memcmp(whole,chunks,sizeof(whole)));/* independent of SDK buffer chunking */
 assert(pairing_tone_ready(&b));pairing_tone_flush(&b);assert(!pairing_tone_ready(&b));
 assert(pairing_tone_render(&b,chunks,2000));assert(!memcmp(whole,chunks,8000)&&!pairing_tone_ready(&b));
 pairing_tone_set_active(&b,false);assert(!pairing_tone_render(&b,chunks,2000));
 pairing_tone_set_active(&b,true);assert(pairing_tone_render(&b,chunks,2000));assert(!memcmp(whole,chunks,8000));
 /* Old completion cannot qualify a fresh activation, even without an idle callback. */
 assert(pairing_tone_render(&b,chunks,17640));assert(pairing_tone_ready(&b));
 uint32_t stale=atomic_load(&b.request);pairing_tone_set_active(&b,false);pairing_tone_set_active(&b,true);
 atomic_store(&b.completed,stale);assert(!pairing_tone_ready(&b));
 assert(pairing_tone_render(&b,chunks,17639));assert(!pairing_tone_ready(&b));
 assert(pairing_tone_render(&b,chunks,1));assert(pairing_tone_ready(&b));
}
static void limits(void){
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);
 for(unsigned i=1;i<=BT_CTRL_CANDIDATES+1;i++){uint8_t a[6]={0};a[0]=(uint8_t)i;send(BC_FOUND,a,true,false);}
 assert(c.count==8&&c.overflow);send(BC_SCAN_DONE,NULL,true,false);
 assert(out.count==0&&c.reason==BC_REASON_OVERFLOW);
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_SCAN_DONE,NULL,true,false);
 assert(c.reason==BC_REASON_NO_SINK&&out.count==0);
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 send(BC_SERVICE,B,true,true);assert(c.state==BC_CONFIRM);now=30000;
 send(BC_TICK,NULL,true,false);assert(c.state==BC_IDLE&&!c.saved_valid);send(BC_PLAY,NULL,true,false);assert(out.count==0);
}
static void fences(void){
 fresh(A,UINT32_MAX-100);action(BC_ACT_CONNECT,A);assert(c.attempts==1);
 uint32_t start=now;now=start+19999;send(BC_TICK,NULL,true,false);assert(out.count==0);
 now++;send(BC_TICK,NULL,true,false);action(BC_ACT_DISCONNECT,A);assert(c.state==BC_DISCONNECTING);
 now+=5000;send(BC_TICK,NULL,true,false);assert(c.state==BC_FAULT);
 send(BC_PAIR,NULL,true,false);assert(out.count==0);send(BC_LINK_DOWN,A,true,false);assert(c.state==BC_IDLE);
 send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,A);
 send(BC_PAIR,NULL,true,false);action(BC_ACT_DISCONNECT,A);
 send(BC_LINK_UP,A,true,false);action(BC_ACT_DISCONNECT,A);assert(c.state==BC_DISCONNECTING);
 send(BC_LINK_DOWN,A,true,false);action(BC_ACT_SCAN,NULL);
 now+=30000;send(BC_TICK,NULL,true,false);action(BC_ACT_CANCEL_SCAN,NULL);
 now+=5000;send(BC_TICK,NULL,true,false);assert(c.state==BC_FAULT);
 send(BC_PAIR,NULL,true,false);assert(out.count==0);
 send(BC_SCAN_DONE,NULL,true,false);assert(c.state==BC_IDLE);
 send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 action(BC_ACT_SERVICE,B);now+=15000;send(BC_TICK,NULL,true,false);assert(c.state==BC_FAULT);
 send(BC_PAIR,NULL,true,false);assert(out.count==0);
 send(BC_SERVICE,C,true,true);assert(c.state==BC_FAULT);
 send(BC_SERVICE,B,true,true);assert(c.state==BC_IDLE&&out.count==0);
 assert(memcmp(c.saved,A,6)==0);/* a timed-out new candidate never replaces A */
}
static void failures(void){
 fresh(A,0);action(BC_ACT_CONNECT,A);
 for(unsigned attempt=1;attempt<=3;attempt++){
  bc_action a=out.items[0];bt_control_call_failed(&c,&a,now);
  if(attempt==3){assert(c.state==BC_IDLE&&c.reason==BC_REASON_CONNECT_FAILED);break;}
  assert(c.state==BC_RETRY);now=c.deadline;send(BC_TICK,NULL,true,false);
  action(BC_ACT_CONNECT,A);assert(c.attempts==attempt+1);
 }
 send(BC_PAIR,NULL,true,false);action(BC_ACT_SCAN,NULL);
 bc_action a=out.items[0];bt_control_call_failed(&c,&a,now);assert(c.state==BC_IDLE);
 send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 a=out.items[0];bt_control_call_failed(&c,&a,now);assert(c.state==BC_IDLE&&c.reason==BC_REASON_INCOMPLETE);
 send(BC_PAIR,NULL,true,false);send(BC_PAIR,NULL,true,false);action(BC_ACT_CANCEL_SCAN,NULL);
 a=out.items[0];bt_control_call_failed(&c,&a,now);assert(c.state==BC_FAULT);
 send(BC_SCAN_DONE,NULL,true,false);assert(c.state==BC_IDLE);
}
static void cancellation(void){
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 send(BC_PAIR,NULL,true,false);assert(c.cancel_resolve&&c.state==BC_RESOLVING&&out.count==0);
 send(BC_SERVICE,B,true,true);assert(c.state==BC_IDLE&&c.reason==BC_REASON_CANCELLED);
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 send(BC_SERVICE,B,true,true);send(BC_PAIR,NULL,true,false);
 assert(c.state==BC_IDLE&&!c.saved_valid);send(BC_PLAY,NULL,true,false);assert(out.count==0);
}
static void buttons(void){
 button_state b;button_init(&b,0);
 assert(button_update(&b,true,1)==BUTTON_NONE);
 assert(button_update(&b,false,10)==BUTTON_NONE);
 assert(button_update(&b,true,15)==BUTTON_NONE);
 assert(button_update(&b,true,44)==BUTTON_NONE);
 assert(button_update(&b,true,45)==BUTTON_NONE);
 assert(button_update(&b,false,90)==BUTTON_NONE);
 assert(button_update(&b,false,120)==BUTTON_SHORT);
 assert(button_update(&b,false,150)==BUTTON_NONE);
 button_init(&b,UINT32_MAX-50);
 assert(button_update(&b,true,UINT32_MAX-40)==BUTTON_NONE);
 assert(button_update(&b,true,UINT32_MAX-10)==BUTTON_NONE);
 assert(button_update(&b,true,(uint32_t)(UINT32_MAX-10+2999u))==BUTTON_NONE);
 assert(button_update(&b,true,(uint32_t)(UINT32_MAX-10+3000u))==BUTTON_LONG);
 assert(button_update(&b,true,6000)==BUTTON_NONE);
 assert(button_update(&b,false,6001)==BUTTON_NONE);
 assert(button_update(&b,false,6031)==BUTTON_NONE);/* no short after long */
 button_init(&b,0);button_update(&b,true,0);button_update(&b,true,30);
 assert(button_update(&b,false,3020)==BUTTON_NONE);/* released before hold deadline */
 assert(button_update(&b,false,3050)==BUTTON_SHORT);
 button_init(&b,0);button_update(&b,true,0);button_update(&b,true,30);
 assert(button_update(&b,false,3100)==BUTTON_NONE);/* missed polling interval */
 assert(button_update(&b,false,3130)==BUTTON_LONG);
}
static void fatal_before_ready(void){
 bt_control_init(&c,A);c.state=BC_FAULT;c.fence=BC_FAULT;
 send(BC_READY,NULL,true,false);assert(c.state==BC_FAULT&&out.count==0&&!c.ready);
}
static void boot_pairing(void){
 bt_control_init(&c,A);c.auto_connect=false;now=0;
 send(BC_READY,NULL,true,false);assert(c.state==BC_IDLE&&out.count==0&&c.saved_valid);
 send(BC_PAIR,NULL,true,false);action(BC_ACT_SCAN,NULL);
 assert(memcmp(c.saved,A,6)==0);
}
static void sink_not_first(void){
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_FOUND,C,true,false);
 send(BC_SCAN_DONE,NULL,true,false);send(BC_SERVICE,B,true,false);send(BC_SERVICE,C,true,true);
 assert(c.state==BC_CONFIRM&&out.count==0);send(BC_PLAY,NULL,true,false);action(BC_ACT_CONNECT,C);
 fresh(NULL,0);send(BC_PAIR,NULL,true,false);send(BC_FOUND,B,true,false);send(BC_SCAN_DONE,NULL,true,false);
 send(BC_SERVICE,B,true,false);assert(c.state==BC_IDLE&&c.reason==BC_REASON_NO_SINK&&out.count==0);
}
int main(void){pairing();ambiguous(false);ambiguous(true);trial_edges();tones();limits();fences();failures();cancellation();buttons();fatal_before_ready();boot_pairing();sink_not_first();
 puts("BT control: qualified sink choice, tone-only audition/explicit save, trial rejection/timeouts, bounded retry/fences, debounce/wrap; tone waveform/chunking PASS");}
