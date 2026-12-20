/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_BOOT_SEQUENCE_H
#define HY_BOOT_SEQUENCE_H
#include <stdint.h>
#include <stdbool.h>
typedef enum { HY_RCC_CR, HY_RCC_CFGR, HY_RCC_PLLCFGR, HY_RCC_CCIPR,
               HY_RCC_APB1ENR1, HY_PWR_CR1, HY_PWR_SR2, HY_FLASH_ACR,
               HY_REGISTER_COUNT } hy_boot_reg;
typedef struct {
    void *ctx;
    uint32_t (*read)(void *, hy_boot_reg);
    void (*write)(void *, hy_boot_reg, uint32_t);
    bool (*safe_outputs)(void *);
} hy_boot_io;
typedef enum { HY_BOOT_OK=0, HY_BOOT_GPIO, HY_BOOT_MSI, HY_BOOT_SWITCH_MSI,
               HY_BOOT_VOS, HY_BOOT_FLASH, HY_BOOT_PLL_OFF, HY_BOOT_HSE_OFF,
               HY_BOOT_HSE, HY_BOOT_PLL, HY_BOOT_SWITCH_PLL, HY_BOOT_ARGUMENT } hy_boot_result;
hy_boot_result hy_boot_run(const hy_boot_io *io, uint32_t poll_limit);
/* Portable values are compile-time compared with the official device header
 * in target.c; host tests execute the same sequencing code. */
#define HY_MSI_ON UINT32_C(1)
#define HY_MSI_READY UINT32_C(2)
#define HY_MSI_RANGE_MASK UINT32_C(0xf0)
#define HY_MSI_4MHZ UINT32_C(0x68)
#define HY_HSE_ON UINT32_C(0x10000)
#define HY_HSE_READY UINT32_C(0x20000)
#define HY_HSE_BYPASS UINT32_C(0x40000)
#define HY_HSE_CSS UINT32_C(0x80000)
#define HY_PLL_ON UINT32_C(0x1000000)
#define HY_PLL_READY UINT32_C(0x2000000)
#define HY_SW_MASK UINT32_C(3)
#define HY_SWS_MASK UINT32_C(12)
#define HY_SW_PLL UINT32_C(3)
#define HY_SWS_PLL UINT32_C(12)
#define HY_BUS_MASK UINT32_C(0x3ff0)
#define HY_PWR_ENABLE UINT32_C(0x10000000)
#define HY_VOS_MASK UINT32_C(0x600)
#define HY_VOS_RANGE1 UINT32_C(0x200)
#define HY_VOS_BUSY UINT32_C(0x400)
#define HY_FLASH_MASK UINT32_C(0x607)
#define HY_FLASH_4WS_CACHE UINT32_C(0x604)
#define HY_SAI_MASK UINT32_C(0xc00000)
#endif
