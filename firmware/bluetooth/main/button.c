/* SPDX-License-Identifier: BSD-3-Clause */
#include "button.h"
#include <string.h>
void button_init(button_state *s,uint32_t now){memset(s,0,sizeof(*s));s->changed=now;}
button_event button_update(button_state *s,bool down,uint32_t now){
 if(down!=s->raw){s->raw=down;s->changed=now;}
 if(s->raw!=s->stable&&(uint32_t)(now-s->changed)>=30u){
  s->stable=s->raw;
  if(s->stable){s->pressed=now;s->long_sent=false;}
  else if(!s->long_sent)
   return (uint32_t)(s->changed-s->pressed)>=3000u?BUTTON_LONG:BUTTON_SHORT;
 }
 if(s->stable&&s->raw&&!s->long_sent&&(uint32_t)(now-s->pressed)>=3000u){
  s->long_sent=true;return BUTTON_LONG;
 }
 return BUTTON_NONE;
}
