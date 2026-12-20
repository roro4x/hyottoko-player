/* SPDX-License-Identifier: BSD-3-Clause */
#ifndef HYOTTOKO_BUTTON_H
#define HYOTTOKO_BUTTON_H
#include <stdbool.h>
#include <stdint.h>
typedef enum {BUTTON_NONE,BUTTON_SHORT,BUTTON_LONG} button_event;
typedef struct {bool raw,stable,long_sent;uint32_t changed,pressed;} button_state;
void button_init(button_state *s,uint32_t now);
button_event button_update(button_state *s,bool down,uint32_t now);
#endif
