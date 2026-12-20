# STM32: очередь PCM и заполнение DMA

Связанный образ **8532 байта** добавляет SPSC-очередь8×256 стереокадров к проверенному запуску кодека. Main заполняет очередь диагностическим L/R-сигналом, HT/TC IRQ копирует данные только в освободившуюся DMA-половину. Кодек остаётся в mute. Это подготовка транспорта для декодера, ещё не музыкальный плеер.

Host ASan/UBSan:512 сочетаний длины mono/stereo, full/empty, index wrap, ошибки аргументов и20000 блоков между двумя потоками — PASS. ARM/MMIO: **12 сценариев PASS**, включая64 заполнения DMA-половин, голодание, сроки, ошибки DMA и переход PCM→нули→codec stop.

- [Подробный отчёт и пределы гарантий](../../../docs/research/stm32-pcm-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-pcm/hyottoko-stm32-pcm.elf), [BIN](../../artifacts/stm32-wired-pcm/hyottoko-stm32-pcm.bin), [HEX](../../artifacts/stm32-wired-pcm/hyottoko-stm32-pcm.hex)
- [Build](../../artifacts/stm32-wired-pcm/build-report.json), [ARM](../../artifacts/stm32-wired-pcm/emulation-report.json), [host](../../artifacts/stm32-wired-pcm/host-check.txt), [I2S VCD](../../artifacts/stm32-wired-pcm/queued-pcm-i2s.vcd)

Из корня: `python3 scripts/build_stm32_pcm.py`, затем `.venv-stm32-boot/bin/python scripts/emulate_stm32_pcm.py`. Зависимости Unicorn — соседний `boot/requirements-emulation.txt`; JIT в Codex требует разрешённого запуска вне sandbox.

Проверки CNDTR и CYCCNT предполагают ограниченную задержку CPU/шины. Модель не доказывает аппаратный WCET; запоздалый IRQ может обнаружить ошибку уже после вывода старых данных. До полного приложения нужны SPI/card/FatFs, MP3/FIR, управление воспроизведением и resume. Батарея, основная PCB, питание и общая CAD остаются в работе.
