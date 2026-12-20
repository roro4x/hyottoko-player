/* SPDX-License-Identifier: BSD-3-Clause */
#include "stm32l496xx.h"
#include "ui.h"
#include "player.h"
#include <assert.h>
#include <stdio.h>
gpio_stub hy_test_gpio;
volatile uint32_t hy_player_state,hy_user_paused;
static uint32_t now,count,last;
void hy_player_command(uint32_t mask){last=mask;count++;if(mask&1)hy_user_paused^=1;}
static void ticks(unsigned n,unsigned down){for(unsigned i=0;i<n;i++){hy_test_gpio.IDR=~(down<<6);hy_ui_tick(now++);}}
static void click(unsigned mask){ticks(35,mask);ticks(35,0);}
int main(void) {
    hy_test_gpio.MODER=hy_test_gpio.PUPDR=0xffffffff;hy_ui_init();
    assert((hy_test_gpio.MODER&(0x3ffu<<12))==0&&(hy_test_gpio.PUPDR&(0x3ffu<<12))==0);
    assert(hy_test_gpio.MODER&(3u<<22));
    ticks(5,1);ticks(5,0);hy_ui_poll();assert(!count);
    for(unsigned i=0;i<5;i++){click(1u<<i);hy_ui_poll();assert(last==(1u<<i)&&count==i+1);}
    unsigned before=count;ticks(3100,1);hy_ui_poll();assert(count==before+1&&last==1);
    ticks(50,0);hy_ui_poll();assert(count==before+1);
    click(6);hy_ui_poll();assert(last==6);
    now=UINT32_MAX-20;click(8);hy_ui_poll();assert(last==8);
    before=count;for(unsigned i=0;i<17;i++)click(4);
    hy_user_paused=0;hy_ui_poll();assert(hy_ui_overruns==1&&hy_user_paused==1&&count==before);
    click(1);hy_ui_poll();assert(hy_user_paused==0&&count==before+1);
    hy_player_state=HY_PLAYER_ERROR;hy_ui_led(100);assert(hy_test_gpio.BSRR==(1u<<27));
    puts("UI IRQ/foreground queue PASS:GPIO mapping,bounce,5 keys,long single-event,wrap,chords,overflow->pause");return 0;
}
