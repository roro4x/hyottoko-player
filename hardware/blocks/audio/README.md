# Проводной аудиоблок B-audio-02

Инженерный черновик для новой версии плеера. **Не полный прототип и не комплект для производства.** Старый Bluetooth Rev A не изменён.

- `hyottoko-audio.kicad_pro` / `hyottoko-audio.kicad_sch` — отдельный проект KiCad.
- `preview/hyottoko-audio.png` и SVG — просмотр листа.
- `bom-draft.csv` — 22 физических компонента: codec, LDO, 13 конденсаторов, 6 резисторов и двунаправленная TVS D201. Точные MPN пассивов пока открыты.
- `audio.net`, `connection-check.json` — нативный netlist и проверка 63 назначений контактов/NC.
- `erc.json` — одна ошибка отсутствующего внешнего драйвера I2S_DOUT, три предупреждения открытых I2S интерфейсов; TVS не заменяет отсутствующий jack. Ошибки не исключены. Схема пока не проходит полный ERC.
- `libraries/` — локальный символ RSB и footprint TI RSB0040B. 41 нумерованная площадка, 16 окон пасты по примеру TI; тепловые vias не добавлены. Footprint прочитан штатным pcbnew.

Принцип работы: RP2354A должен передавать PCM через I2S; TLV320AIC3206 выполняет преобразование и усиление для наушников. TPS7A2018PDBVR формирует 1,8 В от общей шины 3,3 В. Выходы HPL/HPR работают относительно земли при включённом charge pump и правильно настроенном ground-centered режиме. [Драйвер и PLL](../../../docs/audio-clock-and-driver.md) реализованы в отдельном muted codec-probe; объединения прошивки с MP3/SD пока нет; полный схемный черновик находится в `hardware/rev-b`.

Обоснования, порядок включения и ограничения: [аудиотракт](../../../docs/audio-design.md). Разъём, квалификация ESD на плате, полный power path, маршрутизация и измерения остаются открытыми.

Воспроизведение из корня проекта:

```sh
python3 scripts/build_audio_block.py
"/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli" sch erc --format json --severity-all --output hardware/blocks/audio/erc.json hardware/blocks/audio/hyottoko-audio.kicad_sch
"/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli" sch export netlist --output hardware/blocks/audio/audio.net hardware/blocks/audio/hyottoko-audio.kicad_sch
python3 scripts/check_audio_block.py
```

Генератор перезаписывает этот черновик и его локальные библиотеки. Ручные правки сначала переносить в генератор. Операции KiCad CLI выполнять последовательно: экземпляры используют общий временный lock.
