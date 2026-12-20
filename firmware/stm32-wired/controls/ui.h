/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HY_UI_H
#define HY_UI_H
#include <stdint.h>
extern volatile uint32_t hy_ui_overruns,hy_ui_events;
void hy_ui_init(void);
void hy_ui_tick(uint32_t now);
void hy_ui_poll(void);
void hy_ui_led(uint32_t now);
#endif
