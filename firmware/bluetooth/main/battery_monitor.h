/* SPDX-License-Identifier: BSD-3-Clause */
#pragma once
#include <stdbool.h>
#include <stdint.h>
#include "esp_err.h"
/* Voltage estimate uses factory ADC calibration and nominal 100k/100k divider.
 * No SOC percentage or automatic shutdown. Thresholds await pack qualification. */
#define BATTERY_SETTLE_MS 80u
#define BATTERY_PERIOD_MS 10000u
#define BATTERY_STALE_MS 25000u
#define BATTERY_WARNING_MV 3500
#define BATTERY_RECOVER_MV 3650
typedef struct {
 bool valid,low;
 int millivolts;
 uint32_t sampled_at;
 esp_err_t error;
} battery_reading;
/* Single owner: app_main; call once, then service on every event-loop pass. */
esp_err_t battery_monitor_init(uint32_t now);
bool battery_monitor_service(uint32_t now);
battery_reading battery_monitor_get(uint32_t now);
