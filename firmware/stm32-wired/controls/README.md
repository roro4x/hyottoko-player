# STM32: кнопки, плейлист и пауза

Отдельный образ **268084 байта** расширяет [file playback](../playback/README.md): пять кнопок, рекурсивный плейлист, циклические prev/next и автоматический следующий трек, pause/resume в RAM, громкость и LED. Текущая аппаратная основа — STM32L496RET6 + TLV320AIC3206, проводной TRS 2,5 мм. Это следующий программный слой, не полный прототип.

- [Поведение, ресурсы и границы проверки](../../../docs/research/stm32-controls-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-controls/hyottoko-stm32-controls.elf), [BIN](../../artifacts/stm32-wired-controls/hyottoko-stm32-controls.bin), [HEX](../../artifacts/stm32-wired-controls/hyottoko-stm32-controls.hex)
- [Build](../../artifacts/stm32-wired-controls/build-report.json), [ARM](../../artifacts/stm32-wired-controls/emulation-report.json)
- [UI host](../../artifacts/stm32-wired-controls/ui-host-check.txt), [FatFs playlist host](../../artifacts/stm32-wired-controls/playlist-host-check.txt), [playlist limits](../../artifacts/stm32-wired-controls/playlist-limits-host-check.txt)

Три ARM-сценария проверяют настоящие функции STM32 из ELF. Длинный поток после GPIO pause/resume совпал с прежним host-эталоном в пределах 1 LSB; queued PCM и decoder state сохраняются на паузе. Проверены paused prev/next, wrap, mute/громкость и переполнение очереди команд. Модель контролирует stores в неактивную половину DMA и первые 16384 word writes в SRAM2. Это проверки цифровой модели, не физического звука, parity circuitry или CPU WCET.

Сборка использует неизменённые общие decoder/FIR/FatFs/SD/codec-исходники прежних ревизий; изменённые stream/producer/target находятся в этом каталоге. Предыдущие артефакты не перезаписываются.

```sh
python3 scripts/build_stm32_controls.py
.venv-stm32-boot/bin/python scripts/emulate_stm32_controls.py
```

Нужны уже сохранённые FatFs/playback fixtures, GCC в `tools/` и существующий Unicorn venv. Повторная генерация прежних fixtures не требуется. В Codex Unicorn JIT запускается с разрешённым исполнением вне sandbox.

Не интегрированы сохранение позиции после выключения, восстановление после извлечения/возврата карты, общий realtime/power audit. Батарея, основная PCB и общая CAD остаются открытыми; изготовление не заявляется.
