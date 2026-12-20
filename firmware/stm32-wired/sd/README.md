# STM32: microSD по SPI, чтение секторов

Связанный диагностический образ **12636 байт** запускает кодек в mute, инициализирует microSD через SPI1 и читает сектор0 с CRC16. После успешного чтения работает прежний muted PCM producer. Файловая система и MP3 ещё не подключены.

**21 ARM/MMIO-сценариев PASS**: SDSC v1/v2 и SDHC, адресация/границы, CRC, извлечение, зависания и ошибки SPI, остановленный CYCCNT. Host ASan/UBSan:3 режима карты,59 init I/O и10 read I/O injections,8 protocol и6 read faults — PASS.

- [Подробный отчёт](../../../docs/research/stm32-sd-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-sd/hyottoko-stm32-sd.elf), [BIN](../../artifacts/stm32-wired-sd/hyottoko-stm32-sd.bin), [HEX](../../artifacts/stm32-wired-sd/hyottoko-stm32-sd.hex)
- [Build](../../artifacts/stm32-wired-sd/build-report.json), [ARM](../../artifacts/stm32-wired-sd/emulation-report.json), [host](../../artifacts/stm32-wired-sd/host-check.txt)

Из корня: `python3 scripts/build_stm32_sd.py`, затем `.venv-stm32-boot/bin/python scripts/emulate_stm32_sd.py`. Зависимости — соседний `boot/requirements-emulation.txt`; Unicorn JIT в Codex требует разрешённого запуска вне sandbox.

SPI1 PA5/PA6/PA7 AF5, CS PA4, detect PC4 active LOW. Номинально308,7кГц при init и9,8784МГц после CSD с достаточным TRAN_SPEED. Модель не проверяет физическую карту/PCB, питание, фронты и реальные задержки. Полный прототип остаётся в работе.
