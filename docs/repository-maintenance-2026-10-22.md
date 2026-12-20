# Обслуживание репозитория — 22.10.2026

## Область работы

Изучены структура каталогов, актуальные документы STM32 recovery/system-guard, исходники сборки и ARM-эмуляции, предыдущие прошивки и отчёты симуляции. Проект представляет разработку MP3-плеера; актуальное направление — проводной STM32L496 с кодеком TLV320AIC3206 и TRS 2,5 мм. Выбор батареи, новая основная PCB, общий корпус и квалификация питания/реального времени остаются открытыми.

Корневой README заменён актуальным саммари с результатами, трудностями, структурой и командами проверки. Прежний текст полностью сохранён в `DEVELOPMENT_HISTORY.md` в корне, поэтому его относительные ссылки продолжают указывать на прежние пути.

## Очистка

Удалён **61 файл**, суммарно **2,819,724 байта** (около 2.69 МиБ).

| Категория | Файлов |
|---|---:|
| Метаданные macOS | 5 |
| Локальные настройки интерфейса KiCad | 23 |
| Резервные копии FreeCAD | 9 |
| Кэш Python | 24 |

Перед удалением CAD-копий проверено существование соответствующих основных FCStd. Поиск ссылок в Markdown/JSON исключил из удаления файлы, участвующие в манифестах. Большие SDK, виртуальные окружения, сохранённые трассы SPICE, тестовые образы карт, паспорта и исследовательские варианты оставлены: они обеспечивают сборку и проверку результатов.

Сохранены семь файлов, которые выглядят служебными, но входят в исторические наборы артефактов; для них предусмотрены точечные исключения в `.gitignore`:

- `hardware/stm32-jack25/mechanical-retainers/Retainer-Left.kicad_prl`
- `hardware/stm32-jack25/mechanical-retainers/Retainer-Right.kicad_prl`
- `hardware/stm32-jack25/controller/hyottoko-stm32-core.kicad_prl`
- `hardware/stm32-jack25/system/hyottoko-stm32-wired.kicad_prl`
- `hardware/layout-study/hyottoko-xy-study.kicad_prl`
- `hardware/integrated-draft/hyottoko-player-draft.kicad_prl`
- `mechanical/pwm-draft/pwm-draft.20261022-135955.FCBak`

Остальные локальные настройки KiCad и резервные копии не нужны для чтения основных проектов. Очистка не меняет исходный код прошивки, электрические схемы или геометрию.

## Git

Создан локальный репозиторий `.git`, начальная ветка `main`. Коммиты и удалённые репозитории не создавались. Файлы проекта пока не отслеживаются: перед первым коммитом можно просмотреть `git status --short` и выбрать состав `git add`.

Обновлён `.gitignore`: исключены локальные Python-окружения, скачанные SDK/компиляторы, сборочные деревья ESP32/RP2354A, кэши, CAD-backup, настройки интерфейса и приватные `.env`. Сохранён lock-файл инструментов; исходники, лицензии и доказательные артефакты не исключены общими масками бинарных файлов. Репозиторий содержит крупные исследовательские данные, поэтому будущий первый коммит может быть объёмным.

## Повторные проверки

| Команда / проверка | Итог |
|---|---|
| `python3 scripts/build_stm32_recovery.py` | PASS: ELF/BIN/HEX; 269964 байта, undefined symbols = 0 |
| Host-наборы внутри этой сборки, ASan/UBSan | PASS: UI/очередь событий, FatFs-плейлист FAT16/FAT32/MBR, 128/129 треков, глубина и длина пути, очистка после ошибок |
| `.venv-stm32-boot/bin/python scripts/emulate_stm32_recovery.py` | PASS: 7 ARM-сценариев; 3 полных PCM-потока, ошибка ≤1 LSB; частичные чтения по 4096 байт с CRC-ошибками |
| `python3 scripts/verify_playlist.py` | PASS: настоящий C-сканер ESP32, ASan/UBSan, рекурсия, UTF-8, сортировка, лимиты и отказ выделения памяти |
| `python3 scripts/collect_stm32_recovery.py` | PASS: актуальный манифест 148 файлов, проверены 6 родительских манифестов |
| Git | Проверены `main`, отсутствие remote, правила исключений и доступность сохраняемых артефактов для Git |

ARM-эмулятор в песочнице завершился SIGILL; повторный локальный запуск с расширенными разрешениями прошёл. Это особенность запуска проверки, не обнаруженная ошибка прошивки. После пересборки изменились три host-executable (в том числе из-за временных путей/метаданных сборки); штатный collector обновил их SHA256 в текущем recovery-манифесте. SHA256 прошивочного BIN сохранился: `c610a95fc3df0a10a8566e7c1b32d0cc12e10a3f71461c4af0f03a94ca851a2a`.

Схемы KiCad, CAD и SPICE в рамках обслуживания заново не рассчитывались: соответствующие численные итоги в README взяты из сохранённых отчётов и обозначены как результаты отдельных ревизий. Физическое исполнение и готовность полного устройства не заявляются.

## Удалённые пути

### Метаданные macOS

- `.DS_Store`
- `hardware/.DS_Store`
- `hardware/blocks/.DS_Store`
- `hardware/blocks/usb/.DS_Store`
- `mechanical/.DS_Store`

### Локальные настройки интерфейса KiCad

- `hardware/blocks/controller/hyottoko-controller.kicad_prl`
- `hardware/blocks/usb/milling-study/usb4500-r050.kicad_prl`
- `hardware/blocks/usb/hirose-study/edge-0.2-shell-1.0/cx90m-coupon.kicad_prl`
- `hardware/blocks/usb/hirose-study/edge-0.2/cx90m-coupon.kicad_prl`
- `hardware/blocks/usb/hirose-study/edge-0.5/cx90m-coupon.kicad_prl`
- `hardware/blocks/usb/hirose-study/edge-0.15/cx90m-coupon.kicad_prl`
- `hardware/blocks/usb/fit-study/usb4500-demo-row.kicad_prl`
- `hardware/blocks/usb/fit-study/usb4500-current-row.kicad_prl`
- `hardware/blocks/audio/hyottoko-audio.kicad_prl`
- `hardware/blocks/temperature_guard/hyottoko-temperature-guard.kicad_prl`
- `hardware/oem-edge-usb-study/oem-edge/hyottoko-usb-cut.kicad_prl`
- `hardware/stm32-jack25/system-guard/hyottoko-stm32-wired.kicad_prl`
- `hardware/stm32-jack25/system-passives/hyottoko-stm32-wired.kicad_prl`
- `hardware/rev-a/hyottoko-rev-a.kicad_prl`
- `hardware/stackup-study/stackup-coupon.kicad_prl`
- `hardware/pwm-draft/hyottoko-player-draft.kicad_prl`
- `hardware/alps-rc-study/hyottoko-alps-rc.kicad_prl`
- `hardware/alps-rc-study/schematic/hyottoko-bt-rev-c.kicad_prl`
- `hardware/alps-button-study/hyottoko-alps.kicad_prl`
- `hardware/rev-b/hyottoko-wired-rev-b.kicad_prl`
- `hardware/native-usb-cut-study/oem-row/hyottoko-usb-cut.kicad_prl`
- `hardware/native-usb-cut-study/clearance-row/hyottoko-usb-cut.kicad_prl`
- `hardware/rev-c/hyottoko-bt-rev-c.kicad_prl`

### Резервные копии FreeCAD

- `mechanical/sd-card-access-study/sd-card-access.20261022-061948.FCBak`
- `mechanical/closed-case-study/whole-card-case-study.20261022-073017.FCBak`
- `mechanical/closed-case-study/unchanged-board-usb-conflict.20261022-073018.FCBak`
- `mechanical/side-fastener-study/side-fastener-study.20261022-080827.FCBak`
- `mechanical/right-hook-study/right-hook-study.20261022-084436.FCBak`
- `mechanical/pcb-spring-retention/pcb-spring-retention.20261022-125250.FCBak`
- `mechanical/mount-site-study/bottom-support-study.20261022-075345.FCBak`
- `mechanical/reports/usb4500-diagnostic-assembly.20261022-002318.FCBak`
- `mechanical/alps-actuator-study/alps-actuator-study.20261022-122052.FCBak`

### Кэш Python

- `scripts/__pycache__/linear_elasticity_2d.cpython-312.pyc`
- `scripts/__pycache__/pcb_power_layout.cpython-39.pyc`
- `scripts/__pycache__/selected_passives.cpython-312.pyc`
- `scripts/__pycache__/pcb_button_next.cpython-39.pyc`
- `scripts/__pycache__/pcb_ui_routes.cpython-39.pyc`
- `scripts/__pycache__/schematic_connections.cpython-312.pyc`
- `scripts/__pycache__/pcb_power_control.cpython-39.pyc`
- `scripts/__pycache__/pcb_button_play.cpython-39.pyc`
- `scripts/__pycache__/pcb_remaining_signals.cpython-39.pyc`
- `scripts/__pycache__/sexp.cpython-312.pyc`
- `scripts/__pycache__/pcb_stackup.cpython-39.pyc`
- `scripts/__pycache__/sexp.cpython-311.pyc`
- `scripts/__pycache__/native_schematic.cpython-312.pyc`
- `scripts/__pycache__/sexp.cpython-39.pyc`
- `scripts/__pycache__/pcb_usb_cc.cpython-39.pyc`
- `scripts/__pycache__/pcb_sd_routes.cpython-39.pyc`
- `scripts/__pycache__/status_led.cpython-312.pyc`
- `scripts/__pycache__/pcb_temperature_guard.cpython-39.pyc`
- `scripts/__pycache__/pcb_battery_sense.cpython-39.pyc`
- `scripts/__pycache__/pcb_esp_service.cpython-39.pyc`
- `scripts/__pycache__/build_ti_guard_footprints.cpython-312.pyc`
- `scripts/__pycache__/pcb_module_ground.cpython-39.pyc`
- `scripts/__pycache__/battery_connection.cpython-312.pyc`
- `scripts/__pycache__/pcb_button_volume.cpython-39.pyc`

