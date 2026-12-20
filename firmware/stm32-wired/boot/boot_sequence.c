/* SPDX-License-Identifier: BSD-3-Clause */
#include "boot_sequence.h"
#include "../clock_contract.h"
static void modify(const hy_boot_io *h, hy_boot_reg r, uint32_t mask, uint32_t value) {
    h->write(h->ctx,r,(h->read(h->ctx,r)&~mask)|value);
}
static bool wait_for(const hy_boot_io *h,hy_boot_reg r,uint32_t mask,uint32_t value,uint32_t limit) {
    for(uint32_t i=0;i<limit;i++) if((h->read(h->ctx,r)&mask)==value) return true;
    return false;
}
hy_boot_result hy_boot_run(const hy_boot_io *h,uint32_t limit) {
    if(!h||!h->read||!h->write||!h->safe_outputs||!limit) return HY_BOOT_ARGUMENT;
    if(!h->safe_outputs(h->ctx)) return HY_BOOT_GPIO;
    /* Run initially on the reset MSI source; this stage supports reset entry,
     * not an arbitrary handoff from a bootloader with a changed voltage range. */
    modify(h,HY_RCC_CR,HY_MSI_RANGE_MASK,HY_MSI_4MHZ|HY_MSI_ON);
    if(!wait_for(h,HY_RCC_CR,HY_MSI_READY,HY_MSI_READY,limit)) return HY_BOOT_MSI;
    modify(h,HY_RCC_CFGR,HY_SW_MASK,0);
    if(!wait_for(h,HY_RCC_CFGR,HY_SWS_MASK,0,limit)) return HY_BOOT_SWITCH_MSI;
    modify(h,HY_RCC_APB1ENR1,0,HY_PWR_ENABLE);
    (void)h->read(h->ctx,HY_RCC_APB1ENR1);
    modify(h,HY_PWR_CR1,HY_VOS_MASK,HY_VOS_RANGE1);
    if(!wait_for(h,HY_PWR_SR2,HY_VOS_BUSY,0,limit)) return HY_BOOT_VOS;
    modify(h,HY_FLASH_ACR,HY_FLASH_MASK,HY_FLASH_4WS_CACHE);
    if(!wait_for(h,HY_FLASH_ACR,HY_FLASH_MASK,HY_FLASH_4WS_CACHE,limit)) return HY_BOOT_FLASH;
    modify(h,HY_RCC_CR,HY_PLL_ON,0);
    if(!wait_for(h,HY_RCC_CR,HY_PLL_READY,0,limit)) return HY_BOOT_PLL_OFF;
    modify(h,HY_RCC_CR,HY_HSE_ON|HY_HSE_CSS,0);
    if(!wait_for(h,HY_RCC_CR,HY_HSE_READY,0,limit)) return HY_BOOT_HSE_OFF;
    /* Bypass selection changes only while HSE is off. */
    modify(h,HY_RCC_CR,0,HY_HSE_BYPASS);
    modify(h,HY_RCC_CR,0,HY_HSE_ON);
    if(!wait_for(h,HY_RCC_CR,HY_HSE_READY,HY_HSE_READY,limit)) return HY_BOOT_HSE;
    modify(h,HY_RCC_CR,0,HY_HSE_CSS);
    h->write(h->ctx,HY_RCC_PLLCFGR,STM32_WIRED_RCC_PLLCFGR);
    modify(h,HY_RCC_CFGR,HY_BUS_MASK,0);
    modify(h,HY_RCC_CCIPR,HY_SAI_MASK,STM32_WIRED_RCC_CCIPR_SAI1_VALUE);
    modify(h,HY_RCC_CR,0,HY_PLL_ON);
    if(!wait_for(h,HY_RCC_CR,HY_PLL_READY,HY_PLL_READY,limit)) return HY_BOOT_PLL;
    modify(h,HY_RCC_CFGR,HY_SW_MASK,HY_SW_PLL);
    if(!wait_for(h,HY_RCC_CFGR,HY_SWS_MASK,HY_SWS_PLL,limit)) return HY_BOOT_SWITCH_PLL;
    return HY_BOOT_OK;
}
