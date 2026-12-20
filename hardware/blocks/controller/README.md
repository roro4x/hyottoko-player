# RP2354A controller block

Самостоятельный черновик для разработки. В составе плеера использовать объединённый [Rev B](../../rev-b/README.md).

Локальный символ переупорядочивает контакты стандартного KiCad RP2354A только на рисунке: физические номера и функции сохранены, все 61 контакт видны. Генератор — `scripts/build_controller_block.py`; общий helper — `scripts/native_schematic.py`. Источник GPIO — `config/wired-pinmap.json`.

Реализованы обвязка MCU, внутренний buck 1,1 В, ABM8-272-T3, switched battery ADC и 10 программирующих площадок. Standalone ERC имеет предупреждения на внешних интерфейсах; актуальная электрическая проверка объединения — `hardware/rev-b/connection-check.json`.

Footprints дросселя и кварца извлечены без поворота из официального RP2350A Minimal R4-S1 2026 под MIT; лицензия в `libraries/LICENSE-RaspberryPi.txt`. Неиспользуемые встроенные STEP-ссылки удалены, footprint ещё не содержит самостоятельной 3D-модели. Дроссель pad1/dot подключён к CORE, pad2 к LX, как в референсе Raspberry Pi; это не произвольная взаимозаменяемая катушка 3,3 мкГн.

Закупка единичного дросселя и MCU, пассивы, сборочный процесс и PCB не квалифицированы. Полное обоснование — [controller-design](../../../docs/controller-design.md).
