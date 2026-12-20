# STM32: файл → MP3/FIR → PCM/DMA → codec

Связанный образ **265348 байт** читает `/TRACK.MP3` через FatFs/SD/SPI, декодирует minimp3, приводит частоту к44,1кГц и передаёт стерео в DMA. После предварительного заполнения очереди кодек снимается с mute на прежнем уровне −30дБ. При EOF очередь доигрывается, вывод переходит к нулям, затем codec штатно выключается с продолжающимся BCLK.

**9 ARM-сценариев PASS**: четыре исходных MP3, длинный диагностический поток, ошибки FAT/CRC и120мс задержки SD во время вывода. Все пять PCM-потоков совпадают с независимым прежним host-трактом в пределах1LSB. Математика в модели прерывается настоящими DMA IRQ bodies; hardware exception entry/stacking и физический звук не моделируются.

- [Подробный отчёт, память и сроки](../../../docs/research/stm32-playback-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-playback/hyottoko-stm32-playback.elf), [BIN](../../artifacts/stm32-wired-playback/hyottoko-stm32-playback.bin), [HEX](../../artifacts/stm32-wired-playback/hyottoko-stm32-playback.hex)
- [Build](../../artifacts/stm32-wired-playback/build-report.json), [ARM](../../artifacts/stm32-wired-playback/emulation-report.json), [memory](../../artifacts/stm32-wired-playback/memory-evidence.json), [FIR](../../artifacts/stm32-wired-playback/fir-cache-host-check.txt)

Воспроизведение из корня проекта:

```sh
python3 scripts/make_stm32_playback_images.py
.venv-simulation/bin/python scripts/generate_stm32_fir_cache.py
python3 scripts/build_stm32_playback.py
.venv-stm32-boot/bin/python scripts/emulate_stm32_playback.py
```

Генератор FIR использует NumPy из существующего simulation venv; firmware от него не зависит. Unicorn JIT в Codex требует разрешённого запуска вне sandbox. Стек зарезервирован32КиБ, очередь64×256 кадров хранит номинально371,5мс PCM. DSP FIR использует Q30-cache и SMLAWB/T; отличие от исходного float-фильтра проверено на всех9 частотах.

Это bring-up одного файла. UI/кнопки, playlist/seek/resume и полная квалификация real-time/power ещё не интегрированы. Виртуальная оценка инструкций не является измерением CPU cycles/WCET. Батарея, основная PCB и общая CAD остаются открытыми; полный прототип ещё не готов.
