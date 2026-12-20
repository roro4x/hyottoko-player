# STM32: I2C и запуск AIC3206 в mute

Связанный диагностический образ запускает нулевой SAI/DMA, затем I2C1 PB6/PB7 AF4 и существующий AIC3206-драйвер. Кодек выходит из reset только при состоянии потока RUNNING и остаётся цифровым образом заглушённым на −30дБ. Заряд во время работы остаётся запрещённым.

BIN — **7372 байта**. **53 host-сценария ASan/UBSan** и **18 ARM/MMIO-сценариев** проходят. Нормальный запуск модели передал137826 нулевых DMA-слов, обработал135 HT/134 TC и52 I2C-сообщения. Модель задаёт идеальные ответы кодека; это ещё не физический запуск или звук.

- [Подробный отчёт и ограничения](../../../docs/research/stm32-i2c-codec-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-codec/hyottoko-stm32-codec.elf), [BIN](../../artifacts/stm32-wired-codec/hyottoko-stm32-codec.bin), [HEX](../../artifacts/stm32-wired-codec/hyottoko-stm32-codec.hex)
- [Build report](../../artifacts/stm32-wired-codec/build-report.json), [ARM report](../../artifacts/stm32-wired-codec/emulation-report.json), [host](../../artifacts/stm32-wired-codec/host-check.txt), [TIMINGR](../../artifacts/stm32-wired-codec/i2c-timing-check.json)

Из корня: `python3 scripts/build_stm32_codec.py`, `python3 scripts/check_stm32_i2c_timing.py`, `.venv-stm32-boot/bin/python scripts/emulate_stm32_codec.py`. Для Unicorn JIT в Codex нужен разрешённый запуск вне sandbox. Зависимости — соседний `boot/requirements-emulation.txt`.

Это приложение для проверки запуска в mute. MP3, обновления PCM-буферов, SPI/card/FatFs, UI и resume ещё не подключены. Обработчик `aic3206_stop` намеренно сохранён при линковке для проверки штатного выключения; основной путь этого образа остаётся в idle после muted startup. Новая основная PCB и полный прототип ещё не готовы.
