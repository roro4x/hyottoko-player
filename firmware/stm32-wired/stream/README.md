# STM32: непрерывный нулевой поток SAI/DMA

Связанный образ Cortex-M4F запускает SAI1_A с циклическим DMA2 Channel1/request1. Номинально 44,1 кГц, стерео 16 бит, четыре 32-битных слота с активными 0 и 2. Буфер 2048 байт содержит только нули; кодек остаётся в reset.

BIN — **2776 байт**, неопределённых символов нет. Настоящий ELF выполнен в Unicorn с идеальной MMIO-моделью: **16 сценариев PASS**, включая ошибки DMA/SAI, NMI/HardFault и отрицательные проверки порядка слотов/MINC. Это не проверка физического звука или временных характеристик STM32.

- [Подробный отчёт](../../../docs/research/stm32-stream-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-stream/hyottoko-stm32-stream.elf), [BIN](../../artifacts/stm32-wired-stream/hyottoko-stm32-stream.bin), [HEX](../../artifacts/stm32-wired-stream/hyottoko-stm32-stream.hex)
- [Сборка](../../artifacts/stm32-wired-stream/build-report.json), [ARM-модель](../../artifacts/stm32-wired-stream/emulation-report.json), [VCD](../../artifacts/stm32-wired-stream/dma-to-i2s.vcd)

Из корня проекта: `python3 scripts/build_stm32_stream.py`, затем `.venv-stm32-boot/bin/python scripts/emulate_stm32_stream.py`. Зависимости модели зафиксированы в соседнем `boot/requirements-emulation.txt`. В ограниченном Codex sandbox JIT Unicorn требует разрешённого запуска вне sandbox.

До живого PCM нужны владение половинами буфера и контроль сроков заполнения. До звука нужны I2C и согласованный запуск кодека. SPI/FatFs/MP3/UI/resume в этот образ ещё не включены. Полный прототип остаётся в разработке.
