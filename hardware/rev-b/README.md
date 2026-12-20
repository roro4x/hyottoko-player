> Архив проводной версии. Пользователь вернул Bluetooth; актуальная архитектура — [v0.4](../../docs/concept-bluetooth-v0.4.md). Ограничение закрытого FDM-корпуса 4,9 мм сохраняется.

# Проводной плеер — Rev B, системный черновик

Актуальная объединённая схема: **RP2354A A4 + microSD + TLV320AIC3206 + питание**. ESP32/Bluetooth в этом проекте отсутствуют. Rev A сохранён как исторический черновик; из него перенесены только питание и microSD/кнопки.

**Не выпускать плату по этому черновику.** Jack, проверка ESD на плате, аккумулятор, физическое управление и часть закупок остаются открытыми. Корпус 86 × 54,7 × 4,9 мм, полностью закрытый FDM, ещё не подтверждён.

- `hyottoko-wired-rev-b.kicad_pro` / `hyottoko-wired-rev-b.kicad_sch` — открыть в KiCad; корневой лист и четыре функциональных листа.
- `power.kicad_sch` — BQ24074/TPS63031, зарядка USB100 по умолчанию; USB-C только зарядка.
- `controller.kicad_sch` — 61 контакт RP2354A, питание ядра, кварц, battery ADC и внутренний programming fixture. Лист A2 для читаемого размещения.
- `audio.kicad_sch` — codec + LDO 1,8 В; добавлена двунаправленная TVS D201; HP_L/HP_R ожидают jack.
- `storage_controls.kicad_sch` — microSD DM3D-SF, пять активных низким уровнем кнопок, LED.
- `preview/` — SVG/PNG всех пяти страниц; `review.pdf` — общий PDF, если экспортирован.
- `bom-draft.csv` — 106 строк предполагаемых устанавливаемых компонентов; **не закупочный BOM**. Программирующие площадки J101 — медь платы, отдельно не покупаются.
- `connection-check.json`, `wired.net`, `erc.json` — результаты проверки.

Последняя проверка: **378 назначений контактов** (351 соединённых, 27 NC), 61 идентификатор контакта MCU, 23 GPIO. ERC: **0 ошибок / 0 предупреждений**. После добавления TVS предупреждения HP_L/HP_R исчезли; jack всё ещё отсутствует, нулевой ERC не подтверждает готовность выхода. Пользовательские исключения ERC не добавлялись. Проверка выявляла и помогла исправить ложные соединения при размещении обвязки; текущий netlist совпадает с контрактами всех исходных блоков.

Отсутствующие footprints: **J2, SW1, SW3–SW7**. J1 получил кандидатный USB4500 footprint; контур выреза PCB и сборочная квалификация остаются открытыми. Помимо них, exact MPN/DC-bias большинства пассивов и физическая квалификация всех footprints ещё открыты. Нулевой ERC не проверяет эти условия.

GPIO задаются в `config/wired-pinmap.json`; генератор создаёт `firmware/bringup/hyottoko_pinmap.h`. Подробнее: [MCU и объединение схемы](../../docs/controller-design.md), [аудиотракт](../../docs/audio-design.md), [прошивка](../../firmware/README.md).

Воспроизведение из корня проекта, последовательно:

```sh
python3 scripts/build_audio_block.py
python3 scripts/build_controller_block.py
python3 scripts/build_usb_footprint.py
python3 scripts/build_wired_project.py
"/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli" sch erc --format json --severity-all --output hardware/rev-b/erc.json hardware/rev-b/hyottoko-wired-rev-b.kicad_sch
"/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli" sch export netlist --output hardware/rev-b/wired.net hardware/rev-b/hyottoko-wired-rev-b.kicad_sch
python3 scripts/check_wired_project.py
sh scripts/build_firmware_probe.sh
```

Генераторы перезаписывают свои артефакты. Ручные изменения сначала переносить в исходники генераторов. `build_wired_project.py` использует сохранённые Rev A power/storage, **не запускает** устаревший генератор ESP32.
