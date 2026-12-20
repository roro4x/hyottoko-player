/* Configuration check against the actual portable codec driver, no hardware. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include "aic3206.h"
#include "clock_contract.h"
_Static_assert(STM32_WIRED_SYSCLK_HZ < 80000000u, "MCU nominal limit");
_Static_assert(STM32_WIRED_BCLK_NOMINAL_HZ == 128u*STM32_WIRED_PCM_NOMINAL_HZ, "128fs");
int main(void) {
    aic_clock_plan p;
    assert(aic3206_plan(STM32_WIRED_PCM_NOMINAL_HZ,&p));
    assert(p.sample_hz==44100 && p.bclk_hz==STM32_WIRED_BCLK_NOMINAL_HZ);
    assert(p.p==1 && p.r==1 && p.j==16);
    assert(p.pll_hz==90316800 && p.ndac==8 && p.mdac==4 && p.dosr==64);
    assert((uint64_t)p.sample_hz*p.ndac*p.mdac*p.dosr==p.pll_hz);
    puts("STM32 wired clock / actual codec driver plan: PASS");
    return 0;
}
