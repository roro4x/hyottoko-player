/* SPDX-License-Identifier: BSD-3-Clause
 * Single-owner pure state machine. No SDK calls, I/O, allocation or callbacks.
 */
#include "bt_control.h"
#include <string.h>
#include <assert.h>
static bool same(const uint8_t a[6],const uint8_t b[6]){return memcmp(a,b,6)==0;}
bool bt_address_valid(const uint8_t a[6]){
 if(!a)return false;
 unsigned any=0,not_ff=0;
 for(unsigned i=0;i<6;i++){any|=a[i];not_ff|=a[i]^255u;}return any&&not_ff;
}
static bool due(uint32_t now,uint32_t deadline){return (int32_t)(now-deadline)>=0;}
static void emit(bc_actions *o,bc_action_kind k,const uint8_t a[6]){
 assert(o->count<BT_CTRL_MAX_ACTIONS);bc_action *x=&o->items[o->count++];
 x->kind=k;if(a)memcpy(x->address,a,6);else memset(x->address,0,6);
}
static void idle(bt_control *c,bc_reason why){c->state=BC_IDLE;c->reason=why;c->fence=BC_IDLE;}
static void connect(bt_control *c,uint32_t now,bc_actions *out){
 c->attempts++;c->state=BC_CONNECTING;c->reason=BC_REASON_NONE;
 c->deadline=now+20000u;emit(out,BC_ACT_CONNECT,c->target);
}
static void choose(bt_control *c,uint32_t now){
 assert(c->sinks&&c->selection<c->sinks);
 memcpy(c->selected,c->qualified[c->selection],6);
 c->state=BC_CONFIRM;c->trial=false;c->probe_ready=false;c->choice_at=now;c->deadline=now+30000u;
}
static void rotate(bt_control *c,int direction,uint32_t now){
 c->selection=(uint8_t)((c->selection+c->sinks+direction)%c->sinks);
 c->reason=BC_REASON_NONE;choose(c,now);
}
static void disconnect(bt_control *c,bc_disconnect_next after,uint32_t now,bc_actions *out){
 c->state=BC_DISCONNECTING;c->after_disconnect=after;c->deadline=now+5000u;
 emit(out,BC_ACT_DISCONNECT,c->target);
}
static void accept(bt_control *c,bc_actions *out){
 c->state=BC_CONNECTED;c->trial=false;c->attempts=0;c->reason=BC_REASON_NONE;
 if(!c->saved_valid||!same(c->saved,c->target)){
  memcpy(c->saved,c->target,6);c->saved_valid=true;c->save_dirty=true;
 }
 if(c->save_dirty)emit(out,BC_ACT_STORE,c->saved);
 emit(out,BC_ACT_AUDIO_START,c->target);
}
static void retry(bt_control *c,uint32_t now){
 if(c->attempts>=3){
  if(c->trial){choose(c,now);c->reason=BC_REASON_CONNECT_FAILED;}
  else idle(c,BC_REASON_CONNECT_FAILED);
  return;
 }
 static const uint32_t delay[3]={1000,5000,15000};
 c->state=BC_RETRY;c->deadline=now+delay[c->attempts];
}
static void scan(bt_control *c,uint32_t now,bc_actions *out){
 c->state=BC_SCANNING;c->reason=BC_REASON_NONE;c->count=0;c->index=0;c->sinks=0;
 c->overflow=false;c->incomplete=false;c->cancel_resolve=false;c->trial=false;c->selection=0;
 c->deadline=now+30000u;emit(out,BC_ACT_SCAN,NULL);
}
static void resolve(bt_control *c,uint32_t now,bc_actions *out){
 if(c->index<c->count){
  c->state=BC_RESOLVING;c->deadline=now+15000u;
  emit(out,BC_ACT_SERVICE,c->candidates[c->index]);return;
 }
 if(c->overflow){idle(c,BC_REASON_OVERFLOW);return;}
 if(c->incomplete){idle(c,BC_REASON_INCOMPLETE);return;}
 if(!c->sinks){idle(c,BC_REASON_NO_SINK);return;}
 choose(c,now);
}
void bt_control_init(bt_control *c,const uint8_t saved[6]){
 memset(c,0,sizeof(*c));c->state=BC_IDLE;c->auto_connect=true;
 if(bt_address_valid(saved)){c->saved_valid=true;memcpy(c->saved,saved,6);}
}
bool bt_control_pairing_allowed(const bt_control *c,const uint8_t a[6]){
 return (c->state==BC_CONNECTING||c->state==BC_CONNECTED||c->state==BC_VERIFY)&&same(c->target,a);
}
void bt_control_store_result(bt_control *c,bool success){if(success)c->save_dirty=false;}
void bt_control_step(bt_control *c,const bc_event *e,uint32_t now,bc_actions *out){
 out->count=0;
 if(e->kind==BC_READY){
  if(c->ready||c->state==BC_FAULT)return;
  c->ready=true;
  if(c->saved_valid&&c->auto_connect){memcpy(c->target,c->saved,6);c->attempts=0;connect(c,now,out);}return;
 }
 if(e->kind==BC_LINK_UP){
  if(!same(e->address,c->target)||c->state!=BC_CONNECTING){
   if((c->state!=BC_CONNECTED&&c->state!=BC_VERIFY)||!same(e->address,c->target))emit(out,BC_ACT_DISCONNECT,e->address);
   return;
  }
  if(c->trial){
   c->state=BC_VERIFY;c->probe_ready=false;c->attempts=0;c->reason=BC_REASON_NONE;c->deadline=now+30000u;
   emit(out,BC_ACT_AUDIO_PROBE,c->target);
  }else accept(c,out);
  return;
 }
 if(e->kind==BC_LINK_DOWN&&same(e->address,c->target)){
  if(c->state==BC_DISCONNECTING){
   switch(c->after_disconnect){
   case BC_AFTER_SCAN:scan(c,now,out);break;
   case BC_AFTER_CHOOSE:rotate(c,c->choice_direction,now);break;
   case BC_AFTER_CANCEL:idle(c,c->reason);break;
   case BC_AFTER_RETRY:retry(c,now);break;
   }
   return;
  }
  if(c->state==BC_FAULT&&c->fence==BC_DISCONNECTING){idle(c,BC_REASON_TIMEOUT);return;}
  if(c->state==BC_CONNECTING||c->state==BC_CONNECTED){retry(c,now);return;}
  if(c->state==BC_VERIFY){choose(c,now);c->reason=BC_REASON_CONNECT_FAILED;return;}
 }
 if(e->kind==BC_SCAN_DONE){
  if(c->state==BC_CANCELLING||(c->state==BC_FAULT&&c->fence==BC_CANCELLING)){
   idle(c,c->reason);return;
  }
  if(c->state==BC_SCANNING){
   if(c->overflow){idle(c,BC_REASON_OVERFLOW);return;}
   c->index=0;resolve(c,now,out);return;
  }
 }
 if(e->kind==BC_SERVICE&&c->index<c->count&&same(e->address,c->candidates[c->index])){
  if(c->state==BC_FAULT&&c->fence==BC_RESOLVING){idle(c,BC_REASON_TIMEOUT);return;}
  if(c->state==BC_RESOLVING){
   if(c->cancel_resolve){idle(c,BC_REASON_CANCELLED);return;}
   if(!e->success)c->incomplete=true;
   else if(e->sink){assert(c->sinks<BT_CTRL_CANDIDATES);memcpy(c->qualified[c->sinks++],e->address,6);}
   c->index++;resolve(c,now,out);return;
  }
 }
 if(!c->ready||c->state==BC_FAULT)return;
 if(e->kind==BC_PROBE_READY){
  if(c->state==BC_VERIFY&&same(e->address,c->target))c->probe_ready=true;
  return;
 }
 if(e->kind==BC_PAIR){
  if(c->state==BC_VERIFY){
   c->reason=BC_REASON_CANCELLED;disconnect(c,BC_AFTER_CANCEL,now,out);return;
  }
  if(c->state==BC_CONNECTED||c->state==BC_CONNECTING){
   disconnect(c,BC_AFTER_SCAN,now,out);return;
  }
  if(c->state==BC_SCANNING){
   c->state=BC_CANCELLING;c->reason=BC_REASON_CANCELLED;c->deadline=now+5000u;
   emit(out,BC_ACT_CANCEL_SCAN,NULL);return;
  }
  if(c->state==BC_RESOLVING){c->cancel_resolve=true;return;}
  if(c->state==BC_CONFIRM){idle(c,BC_REASON_CANCELLED);return;}
  if(c->state==BC_IDLE||c->state==BC_RETRY)scan(c,now,out);
  return;
 }
 if(e->kind==BC_PLAY){
  if(c->state==BC_CONFIRM){
   memcpy(c->target,c->selected,6);c->trial=c->sinks>1;c->attempts=0;connect(c,now,out);
  }else if(c->state==BC_VERIFY&&c->probe_ready){accept(c,out);
  }else if(c->state==BC_IDLE&&c->saved_valid){
   memcpy(c->target,c->saved,6);c->trial=false;c->attempts=0;connect(c,now,out);
  }
  return;
 }
 if(e->kind==BC_NEXT||e->kind==BC_PREVIOUS){
  int direction=e->kind==BC_NEXT?1:-1;
  if(c->state==BC_CONFIRM)rotate(c,direction,now);
  else if(c->state==BC_VERIFY||(c->state==BC_CONNECTING&&c->trial)){
   c->choice_direction=(int8_t)direction;disconnect(c,BC_AFTER_CHOOSE,now,out);
  }else if(c->state==BC_RETRY&&c->trial)rotate(c,direction,now);
  return;
 }
 if(e->kind==BC_FOUND&&c->state==BC_SCANNING&&bt_address_valid(e->address)){
  for(unsigned i=0;i<c->count;i++)if(same(c->candidates[i],e->address))return;
  if(c->count==BT_CTRL_CANDIDATES){c->overflow=true;return;}
  memcpy(c->candidates[c->count++],e->address,6);return;
 }
 if(e->kind!=BC_TICK||!due(now,c->deadline))return;
 switch(c->state){
 case BC_SCANNING:
  c->state=BC_CANCELLING;c->reason=BC_REASON_TIMEOUT;c->deadline=now+5000u;
  emit(out,BC_ACT_CANCEL_SCAN,NULL);break;
 case BC_RESOLVING:case BC_CANCELLING:case BC_DISCONNECTING:
  c->fence=c->state;c->state=BC_FAULT;c->reason=BC_REASON_TIMEOUT;break;
 case BC_CONFIRM:idle(c,BC_REASON_TIMEOUT);break;
 case BC_VERIFY:
  c->reason=BC_REASON_TIMEOUT;disconnect(c,BC_AFTER_CANCEL,now,out);break;
 case BC_CONNECTING:
  disconnect(c,BC_AFTER_RETRY,now,out);break;
 case BC_RETRY:connect(c,now,out);break;
 default:break;
 }
}
void bt_control_call_failed(bt_control *c,const bc_action *a,uint32_t now){
 switch(a->kind){
 case BC_ACT_CONNECT:if(c->state==BC_CONNECTING&&same(a->address,c->target))retry(c,now);break;
 case BC_ACT_SCAN:if(c->state==BC_SCANNING)idle(c,BC_REASON_SDK_ERROR);break;
 case BC_ACT_SERVICE:if(c->state==BC_RESOLVING)idle(c,BC_REASON_INCOMPLETE);break;
 case BC_ACT_CANCEL_SCAN:
  if(c->state==BC_CANCELLING){c->fence=BC_CANCELLING;c->state=BC_FAULT;c->reason=BC_REASON_SDK_ERROR;}break;
 case BC_ACT_DISCONNECT:
  if(c->state==BC_DISCONNECTING&&same(a->address,c->target)){
   c->fence=BC_DISCONNECTING;c->state=BC_FAULT;c->reason=BC_REASON_SDK_ERROR;
  }break;
 default:break;
 }
}
