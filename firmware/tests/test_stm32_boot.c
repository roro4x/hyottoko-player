/* SPDX-License-Identifier: BSD-3-Clause */
#include "boot_sequence.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {uint32_t regs[HY_REGISTER_COUNT];unsigned fault,reads,writes;bool safe;} model;
static bool safe(void *ctx) {
    model *m=ctx;assert(!m->reads&&!m->writes);m->safe=true;
    return m->fault!=HY_BOOT_GPIO;
}
static uint32_t rd(void *ctx,hy_boot_reg r) {
    model *m=ctx;m->reads++;assert(m->safe);
    uint32_t *cr=&m->regs[HY_RCC_CR];
    *cr&=~(HY_MSI_READY|HY_HSE_READY|HY_PLL_READY);
    if((*cr&HY_MSI_ON)&&m->fault!=HY_BOOT_MSI)*cr|=HY_MSI_READY;
    if(((*cr&HY_HSE_ON)&&m->fault!=HY_BOOT_HSE)||m->fault==HY_BOOT_HSE_OFF)*cr|=HY_HSE_READY;
    if(((*cr&HY_PLL_ON)&&m->fault!=HY_BOOT_PLL)||m->fault==HY_BOOT_PLL_OFF)*cr|=HY_PLL_READY;
    m->regs[HY_PWR_SR2]=m->fault==HY_BOOT_VOS?HY_VOS_BUSY:0;
    uint32_t *cf=&m->regs[HY_RCC_CFGR];*cf&=~HY_SWS_MASK;
    if(m->fault==HY_BOOT_SWITCH_MSI)*cf|=4;
    else if((*cf&HY_SW_MASK)==HY_SW_PLL && m->fault!=HY_BOOT_SWITCH_PLL)*cf|=HY_SWS_PLL;
    return m->regs[r];
}
static void wr(void *ctx,hy_boot_reg r,uint32_t value) {
    model *m=ctx;m->writes++;assert(m->safe);
    if(r==HY_RCC_PLLCFGR) {
        assert(!(m->regs[HY_RCC_CR]&(HY_PLL_ON|HY_PLL_READY)));
        assert(value==16849971u);
    }
    if(r==HY_RCC_CR) {
        if((value^m->regs[r])&HY_HSE_BYPASS)assert(!(m->regs[r]&(HY_HSE_ON|HY_HSE_READY)));
        if((value&HY_PLL_ON)&&!(m->regs[r]&HY_PLL_ON)) {
            assert(m->regs[HY_RCC_CR]&HY_HSE_READY);
            assert(m->regs[HY_RCC_CR]&HY_HSE_BYPASS);
            assert((m->regs[HY_FLASH_ACR]&7)==4);
            assert((m->regs[HY_PWR_CR1]&HY_VOS_MASK)==HY_VOS_RANGE1);
        }
    }
    if(r==HY_RCC_CFGR&&(value&HY_SW_MASK)==HY_SW_PLL)assert(m->regs[HY_RCC_CR]&HY_PLL_READY);
    if(r!=HY_FLASH_ACR||m->fault!=HY_BOOT_FLASH)m->regs[r]=value;
}
int main(void) {
    assert(hy_boot_run(0,8)==HY_BOOT_ARGUMENT);
    for(unsigned fault=0;fault<=HY_BOOT_SWITCH_PLL;fault++) {
        model m;memset(&m,0,sizeof m);m.fault=fault;
        hy_boot_io io={&m,rd,wr,safe};
        assert(hy_boot_run(&io,0)==HY_BOOT_ARGUMENT);
        hy_boot_result result=hy_boot_run(&io,8);
        assert((unsigned)result==fault);
        assert(m.safe && m.reads<200);
        if(!fault) {
            assert((m.regs[HY_RCC_CFGR]&HY_SWS_MASK)==HY_SWS_PLL);
            assert((m.regs[HY_RCC_CFGR]&HY_BUS_MASK)==0);
            assert((m.regs[HY_RCC_CCIPR]&HY_SAI_MASK)==0x800000);
            assert(m.regs[HY_RCC_CR]&HY_HSE_CSS);
        }
    }
    puts("actual boot sequence: 11 success/fault paths and argument checks PASS");
}
