# STM32: извлечение карты и восстановление в RAM

Отдельная ревизия поверх [controls](../controls/README.md). Образ **269964 байта** запускается без microSD, ждёт её установки, при извлечении сохраняет decoder/FIR и очередь PCM, после remount проверяет файл и продолжает чтение. Пауза и явный выбор следующего трека сохраняются в текущей RAM-сессии. Сохранения после отключения питания ещё нет.

- [Контракт восстановления, результаты и ограничения](../../../docs/research/stm32-recovery-2026-10-22.md)
- [ELF](../../artifacts/stm32-wired-recovery/hyottoko-stm32-recovery.elf), [BIN](../../artifacts/stm32-wired-recovery/hyottoko-stm32-recovery.bin), [HEX](../../artifacts/stm32-wired-recovery/hyottoko-stm32-recovery.hex)
- [Build](../../artifacts/stm32-wired-recovery/build-report.json), [ARM report](../../artifacts/stm32-wired-recovery/emulation-report.json)

Карточка файла проверяется по пути, длине и CRC32 первых/последних512 байт. Изменение только середины файла может остаться незамеченным; это не аутентификация и не полный hash файла. При обнаруженной замене старый PCM отбрасывается и новый файл начинается сначала. Неудачный mount ждёт PLAY/переустановки; последовательные ошибки чтения имеют только одну автоматическую попытку восстановления до явного действия пользователя.

```sh
python3 scripts/build_stm32_recovery.py
.venv-stm32-boot/bin/python scripts/emulate_stm32_recovery.py
python3 scripts/collect_stm32_recovery.py
```

Используются уже сохранённые fixtures, локальный GCC и Unicorn venv. Старые ревизии не перезаписываются. Физическая карта, аналоговый звук и WCET не проверялись; батарея, полная PCB/CAD и общий power/timing audit остаются открытыми. Полный прототип не готов.
