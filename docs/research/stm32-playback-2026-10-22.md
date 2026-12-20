# STM32: поток MP3 от файла до DMA и нормальное завершение

Дата:22.10.2026. После слоя FatFs добавлен настоящий streaming decoder/producer. [Образ](../../firmware/stm32-wired/playback/README.md) проходит путь файл→minimp3→FIR→очередь→SAI/DMA, управляет unmute и EOF/stop. В модели сравниваются фактически выведенные DMA-слова, а не только промежуточный checksum. Физическая плата/звук не проверялись; полный прототип ещё не завершён.

## Поток и владение

`audio_file.c/.h` — переносимая state machine с injected read/emit callbacks. Compressed buffer16КиБ, один decoded MP3 frame максимум1152×2 samples, FIR state и pending256 стереокадров. Read callback вызывается из foreground и должен сам иметь bounded timeout; короткие reads поддерживаются,0 означает EOF. Emit false означает backpressure: pending block и позиция конвертера сохраняются, повторное декодирование/чтение не требуется. AF_DONE означает принятие всех samples sink-очередью, а не их физическое проигрывание.

Используется существующий неизменённый [minimp3](https://github.com/lieff/minimp3), закреплённый хешем проектного `firmware/third_party/minimp3/minimp3.h`, MP3-only/scalar build. Условия CC0 сохранены рядом с исходником. Декодер остаётся floating point, SIMD NEON/SSE на STM32 не включается. MP3 rate/channels фиксируются после первого decoded frame; неподдерживаемая частота или изменение формата внутри трека завершают engine ошибкой. I/O error защёлкивается. Повреждённые MP3 могут resynchronize/drop frames: строгого классификатора всех случаев truncation здесь нет. Xing/LAME gapless trimming не добавлено, encoder delay/padding сохраняются.

Производитель пишет в отдельную SPSC-очередь64×256 stereo frames. Восемь блоков прежнего слоя давали лишь46,44мс; теперь nominal reserve371,52мс, sample storage65536байт. Логика acquire/release и отдельная DMA-memory сохранены. Consumer IRQ копирует только освобождённую половину с прежними CNDTR/cycle-budget checks. FIFO/half-copy условия по-прежнему требуют ограниченной CPU/bus latency; программные проверки не блокируют физический DMA от произвольной остановки CPU.

После последнего accepted PCM block producer публикует ending flag. Когда IRQ исчерпывает очередь при ending, он заполняет освободившиеся половины нулями вместо starvation fault. После двух таких событий режим SILENCE означает, что последний музыкальный блок уже потреблён. Foreground закрывает файл, выполняет codec stop при продолжающемся BCLK, затем останавливает DMA/SAI и переводит player в DONE. Пустая очередь без ending остаётся underrun/fault, а не молчаливым повтором старого звука.

Основной запуск: boot и нулевой SAI, muted codec startup, SD/FatFs, prefill до64 blocks либо EOF, unmute на −30дБ ещё на нулях, enable FEED. Так начало MP3 не проигрывается скрыто во время позднего unmute. Ошибка engine/file latch переводит codec в reset и останавливает поток с fault16; это аварийное выключение, не обещание отсутствия щелчка. Кнопки и автоматический выбор следующего трека пока не подключены.

## FIR и доказательство диапазона

Используется прежний96-tap filter design и те же output phase positions. Чтобы убрать вычисление blend и64-bit bounds внутри каждого tap, [генератор](../../scripts/generate_stm32_fir_cache.py) вычисляет все достижимые коэффициенты из замороженных float tables. Common family имеет444 фазы,48кГц downsample family147; всего226944байта flash. Прошивка остаётся в512КиБ STM32L496RE.

Cache хранит коэффициенты Q30. History содержит упакованные signed16 L/R; Cortex-M4 SMLAWB/T умножают коэффициент на low/high sample, используют старшую часть48-битного произведения и добавляют к32-bit accumulator. Семантика сверена с [Arm ACLE, accumulating multiplications](https://arm-software.github.io/acle/main/acle.html#accumulating-multiplications). В этой шкале accumulator Q14. Inner loop развёрнут по4 samples; final output округляется и насыщается в signed16. На host отдельная целочисленная реализация повторяет arithmetic truncation инструкции.

Для каждой из591 фаз генератор проверяет абсолютную границу всех partial sums:

```text
B = ceil(sum(abs(Ck)) * 32768 / 65536) + 96
max(B) = 1 291 829 326 < INT32_MAX
```

Запас покрывает и прибавление8192 при rounding Q14→s16. Это проверка числового диапазона при любых signed16 input values для текущих таблиц, а не вывод из тестовой синусоиды. [Cache report](../../firmware/artifacts/stm32-wired-playback/fir-cache.json) связывает результат с хешами source/cache. Новые коэффициенты не заявляются bit-exact float-алгоритму: host comparison по9 rates×mono/stereo×5000 random inputs даёт max1LSB; все четыре MP3 и длинный поток на ARM также max1LSB относительно прежнего float-тракта.

## Память и работа CPU

[Linked memory evidence](../../firmware/artifacts/stm32-wired-playback/memory-evidence.json): BIN265348байт, data1032/bss98400байт. SRAM1 используется из256КиБ; SRAM2 не выделяется. Stack reserve увеличен8→32КиБ, linker assert защищает reserved distance от static allocations. После data/bss и32КиБ резерва остаётся129944байта SRAM1 для дальнейшей интеграции. У minimp3 largest individual compiler frame16640байт; maximum observed SP depth в ARM-прогонах16936байт, sentinel под32КиБ не изменён. Реальные exception frames/lazy FPU stacking и все MP3 inputs этим не квалифицированы.

Профиль basic blocks оценивает инструкции именно внутри decoder/FIR, включая их helpers, без IRQ bodies. Виртуальное время продвигается на условный один такт за такую инструкцию, поэтому DMA IRQ могут прервать математику. Это оптимистичная модель, не Cortex-M4 cycle timing: Flash stalls, loads, divides/FPU latency, bus arbitration и аппаратный exception entry не посчитаны как WCET.

| Файл | Output frames при44,1кГц | Оценка math instructions/сек звука |
|---|---:|---:|
| stereo44100_128 |17280|17,69млн|
| stereo48000_320 |16935|46,45млн|
| stereo32000_192 |17464|39,82млн|
| mono22050_64 |18432|33,04млн|
| repeated44100 |207360|17,64млн|

Таблица не является загрузкой CPU в процентах и не закрывает real-time gate на79,0272МГц. Длинный тест проверяет функциональную интеграцию/буферизацию при заданном времени. Reserve371,5мс не обещает переносимость любых последовательностей SD stalls; worst-case нескольких операций и полная нагрузка будущего UI ещё открыты.

## Проверки

[Host engine suite](../../firmware/artifacts/stm32-wired-playback/host-check.txt), ASan/UBSan: пять streams, read chunks1/37/4096байт, repeated backpressure, exact output length, EOF idempotence, I/O latch и empty-file error. Эталонный host engine компилируется с прежним float FIR и отдельным reference header; новый DSP FIR не создаёт собственный эталон.

[FIR comparison](../../firmware/artifacts/stm32-wired-playback/fir-cache-host-check.txt) проверяет all9 rates/mono/stereo against frozen reference через opaque wrappers с независимыми layouts. [Boundary suite](../../firmware/artifacts/stm32-wired-playback/fir-boundary-host-check.txt) проверяет короткие длины, chunk/capacity invariance, DC, channel isolation и EOF/reset. [64-block queue suite](../../firmware/artifacts/stm32-wired-playback/pcm-queue-host-check.txt) проверяет full/empty, index wrap и20000 concurrent blocks.

[ARM model](../../firmware/artifacts/stm32-wired-playback/emulation-report.json):9 случаев PASS. Четыре исходных fixtures и repeated stream проходят через настоящий FatFs/SD/SPI, decoder, DSP FIR, IRQ refill и normal stop. DMA stores контролируются по активной половине; реально выведенные samples сравниваются с host PCM. Before/after music только нули; last partial block дополняется нулями. Модель включает codec unmute и последующий mute/reset. Oversized FAT и early CRC дают error; late CRC после начала FEED также reset/stops. Отдельный полный repeated run выдержал injected120мс data-token delay с точным PCM и EOF.

Repeated diagnostic source —12 последовательных копий CC0 fixture,75228 compressed bytes и207360 output frames (~4,70с). Это тест SD-refill за пределами16КиБ buffer, не gapless master или исчерпывающий compatibility corpus. Все5 FAT-томов дополнительно прошли [read-only native fsck](../../firmware/artifacts/stm32-playback-images/independent-check.json), исходные images не менялись.

Unicorn исполняет linked target instructions и сохраняет context при IRQ bodies, но peripheral events/codec statuses идеальные. Hardware NVIC entry, аналоговый выход, питание, ESD и реальная microSD не моделируются. [Build](../../firmware/artifacts/stm32-wired-playback/build-report.json) имеет0 undefined symbols; physical hardware execution не заявляется.

Следующие обязательные работы — UI/кнопки/playlist/seek/resume, общий timing/RAM/power audit, окончательная батарея, основная PCB и общая CAD. Первый полный прототип остаётся активной целью; этот слой закрывает software playback path в модели.
