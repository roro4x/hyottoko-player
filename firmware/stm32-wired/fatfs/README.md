# STM32: FatFs и чтение MP3-файла

Связанный образ **20256 байт** содержит официальный FatFs R0.16 с patch-1/patch-2, read-only SD adapter, UTF-8/LFN и diagnostic file reader. Через настоящий SD/SPI backend в ARM-модели прочитан фрагментированный MP3-файл6269байт; checksum совпадает с исходным fixture. Декодирования и звука ещё нет, кодек остаётся в mute.

**12 ARM-сценариев PASS**: FAT16, FAT32, FAT32/MBR, Unicode/LFN255, subdirectory, missing file, broken signature/FAT-size и SD CRC. Host ASan/UBSan дополнительно проверяет seek/EOF, partial disk failure, removal/remount и invalidated handles. Три файловых тома независимо проверены read-only `fsck_msdos -n`.

- [Исследование и ограничения](../../../docs/research/stm32-fatfs-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-fatfs/hyottoko-stm32-fatfs.elf), [BIN](../../artifacts/stm32-wired-fatfs/hyottoko-stm32-fatfs.bin), [HEX](../../artifacts/stm32-wired-fatfs/hyottoko-stm32-fatfs.hex)
- [Build](../../artifacts/stm32-wired-fatfs/build-report.json), [ARM](../../artifacts/stm32-wired-fatfs/emulation-report.json), [host](../../artifacts/stm32-wired-fatfs/host-check.txt), [fsck](../../artifacts/stm32-fatfs-images/independent-check.json)

Из корня проекта:

```sh
python3 scripts/make_stm32_fat_images.py
python3 scripts/build_stm32_fatfs.py
python3 scripts/check_stm32_fat_images.py
.venv-stm32-boot/bin/python scripts/emulate_stm32_fatfs.py
```

Последняя команда требует разрешённого запуска Unicorn JIT вне Codex sandbox; fsck-команда использует штатный macOS `/sbin/fsck_msdos`. Firmware не зависит от fsck/Python. FatFs работает только из одного foreground caller: статическая LFN workspace, без heap/RTOS/доступа из IRQ. Основной diagnostic path — `/TRACK.MP3`, доступный в RAM `hy_fs_path`; это ещё не пользовательский выбор трека.

Следующий слой — MP3/FIR producer и совместная буферизация SD/decoder/PCM, затем UI/resume и общий real-time/memory audit. Полный прототип, батарея, питание, PCB и общая CAD остаются в работе.
