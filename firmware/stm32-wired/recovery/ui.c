/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "ui.h"
#include "button.h"
#include "player.h"
#include <stdatomic.h>
static button_state buttons[5];
static uint32_t commands[16],seen_overruns;
static _Atomic(uint32_t) written,read;
volatile uint32_t hy_ui_overruns,hy_ui_events;
_Static_assert(ATOMIC_INT_LOCK_FREE==2,"IRQ command queue needs lock-free32 atomics");
void hy_ui_init(void) {
    GPIOC->MODER&=~(0x3ffu<<12);GPIOC->PUPDR&=~(0x3ffu<<12);
    for(unsigned i=0;i<5;i++)button_init(&buttons[i],0);
    atomic_init(&written,0);atomic_init(&read,0);hy_ui_events=0;hy_ui_overruns=0;seen_overruns=0;
}
void hy_ui_tick(uint32_t now) {
    uint32_t down=(~GPIOC->IDR>>6)&31u,mask=0;
    for(unsigned i=0;i<5;i++)if(button_update(&buttons[i],(down&(1u<<i))!=0,now)!=BUTTON_NONE)mask|=1u<<i;
    if(!mask)return;
    uint32_t w=atomic_load_explicit(&written,memory_order_relaxed),r=atomic_load_explicit(&read,memory_order_acquire);
    if((uint32_t)(w-r)==16){hy_ui_overruns++;return;}
    commands[w%16]=mask;atomic_store_explicit(&written,w+1,memory_order_release);
}
void hy_ui_poll(void) {
    if(hy_ui_overruns!=seen_overruns) {
        seen_overruns=hy_ui_overruns;
        atomic_store_explicit(&read,atomic_load_explicit(&written,memory_order_acquire),memory_order_release);
        hy_user_paused=1;return; /* no silent loss of a possible pause command */
    }
    for(;;) {
        uint32_t r=atomic_load_explicit(&read,memory_order_relaxed),w=atomic_load_explicit(&written,memory_order_acquire);
        if(r==w)return;
        uint32_t mask=commands[r%16];atomic_store_explicit(&read,r+1,memory_order_release);
        hy_ui_events++;hy_player_command(mask);
    }
}
void hy_ui_led(uint32_t now) {
    bool on;
    if(hy_player_state==HY_PLAYER_ERROR||hy_player_state==HY_PLAYER_MEDIA_ERROR)on=now%200u<100u;
    else if(hy_player_state==HY_PLAYER_MEDIA_WAIT)on=now%1000u<50u||((now%1000u)>=150u&&(now%1000u)<200u);
    else if(hy_user_paused)on=now%1000u<100u;
    else on=now%2000u<50u;
    GPIOC->BSRR=1u<<(on?11:27);
}
