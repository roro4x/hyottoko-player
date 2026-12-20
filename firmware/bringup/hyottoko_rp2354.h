/* Raspberry Pi board-header conventions, original project configuration.
 * SPDX-License-Identifier: BSD-3-Clause
 * Pin map matches the Rev B schematic draft; PCB placement is not frozen.
 */
#ifndef HYOTTOKO_RP2354_H
#define HYOTTOKO_RP2354_H
#include "hyottoko_pinmap.h"
pico_board_cmake_set(PICO_PLATFORM, rp2350-arm-s)
#define HYOTTOKO_RP2354 1
#define PICO_RP2350A 1
#define PICO_DEFAULT_UART 0
#define PICO_DEFAULT_UART_TX_PIN HYOTTOKO_UART_TX_PIN
#define PICO_DEFAULT_UART_RX_PIN HYOTTOKO_UART_RX_PIN
#define PICO_DEFAULT_I2C HYOTTOKO_I2C_INSTANCE
#define PICO_DEFAULT_I2C_SDA_PIN HYOTTOKO_I2C_SDA_PIN
#define PICO_DEFAULT_I2C_SCL_PIN HYOTTOKO_I2C_SCL_PIN
#define PICO_DEFAULT_SPI HYOTTOKO_SPI_INSTANCE
#define PICO_DEFAULT_SPI_SCK_PIN HYOTTOKO_SD_SCK_PIN
#define PICO_DEFAULT_SPI_TX_PIN HYOTTOKO_SD_MOSI_PIN
#define PICO_DEFAULT_SPI_RX_PIN HYOTTOKO_SD_MISO_PIN
#define PICO_DEFAULT_SPI_CSN_PIN HYOTTOKO_SD_CS_PIN
#define PICO_FLASH_SIZE_BYTES (2 * 1024 * 1024)
pico_board_cmake_set_default(PICO_FLASH_SIZE_BYTES, (2 * 1024 * 1024))
/* The prototype BOM requires A4; do not claim support for A2 silicon. */
#define PICO_RP2350_A2_SUPPORTED 0
pico_board_cmake_set_default(PICO_RP2350_A2_SUPPORTED, 0)
#endif
