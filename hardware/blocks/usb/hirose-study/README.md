# Hirose CX90M-16P: отдельные диагностические купоны

Не компонент утверждённого BOM и не производственный выпуск. Основная PCB не изменена.

[Исследование, закупка и ограничения](../../../../docs/research/usb-midmount-candidates-2026-10-22.md).

- [Native-сводка](comparison.json): каталожные площадки дают 22/2/0 ошибки при правилах 0,5/0,2/0,15 мм. Собственные SH шириной 1,00 мм — 0 ошибок при 0,20 мм. Во всех купонах остаются три неразведённых SH-связи.
- [SVG изменённого купона](native-custom-preview.svg), [сравнение площадок](shell-land-comparison.png).
- [STEP тела платы](native-custom-board.step), [FCStd](native-custom-board.FCStd), [проверка FreeCAD](native-step-check.json). Модель разъёма отсутствует, посадка не подтверждена.

Воспроизведение из корня:

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 scripts/build_cx90m_candidate.py

Затем выполнить native DRC с JSON-выводом отдельно для четырёх папок edge-*: каждый проект имеет собственный явно заданный отступ. После этого:

    /Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 scripts/check_cx90m_candidate.py
    MPLCONFIGDIR=/tmp/hyottoko-matplotlib .venv-simulation/bin/python scripts/render_cx90m_candidate.py
    /Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli pcb export step --board-only --force --output hardware/blocks/usb/hirose-study/native-custom-board.step hardware/blocks/usb/hirose-study/edge-0.2-shell-1.0/cx90m-coupon.kicad_pcb
    .venv-freecad-mcp/bin/python scripts/run_freecad_headless.py mechanical/check_cx90m_coupon.py
    .venv-freecad-mcp/bin/python scripts/collect_cx90m_candidate.py

FreeCAD helper использует свой cache и обычный разрешённый запуск. Отдельные официальные чертежи/STEP не скачались (HTTP 403). Собственный R0,5 не объявлен радиусом Hirose. Все профили — эксперимент купона, не изменение правил основной PCB.
