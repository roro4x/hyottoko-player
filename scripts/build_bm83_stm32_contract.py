"""Allocate the approved architecture's interfaces, not a finished schematic.

Check physical MCU pins against the installed native KiCad symbol. Electrical
limits, alternate functions, startup and board routing remain separate gates.
"""
from pathlib import Path
import json, hashlib
from native_schematic import native
from sexp import children, child

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'hardware/bm83-stm32/interface-contract'
OUT.mkdir(parents=True, exist_ok=True)
symbol = native('MCU_ST_STM32L4', 'STM32L496RETx')
native_pins = {str(child(p, 'number')[1]): str(child(p, 'name')[1])
               for unit in children(symbol, 'symbol') for p in children(unit, 'pin')}
assert len(native_pins) == 64
by_name = {name:[number for number,value in native_pins.items() if value==name]
           for name in set(native_pins.values())}
pins = {name:numbers[0] for name,numbers in by_name.items() if len(numbers)==1}
assignments = [
    ('PA8', 'AUDIO_SCK', 'SAI1_SCK_A', 'AF13', 3),
    ('PA9', 'AUDIO_FS', 'SAI1_FS_A', 'AF13', 2),
    ('PA10', 'AUDIO_DATA', 'SAI1_SD_A', 'AF13', 1),
    ('PA2', 'MCU_UART_TX', 'USART2_TX', 'AF7', 29),
    ('PA3', 'MCU_UART_RX', 'USART2_RX', 'AF7', 30),
    ('PA5', 'SD_SCK', 'SPI1_SCK', 'AF5', None),
    ('PA6', 'SD_MISO', 'SPI1_MISO', 'AF5', None),
    ('PA7', 'SD_MOSI', 'SPI1_MOSI', 'AF5', None),
    ('PA4', 'SD_CS_N', 'GPIO', None, None),
    ('PC4', 'SD_DETECT_N', 'GPIO input; external pull-up', None, None),
    ('PB0', 'BM83_MFB_CONTROL', 'GPIO; interface circuit pending', None, 26),
    ('PB1', 'BM83_RESET_CONTROL', 'GPIO; interface circuit pending', None, 43),
    ('PB2', 'BM83_TX_IND', 'GPIO wake input', None, 49),
    ('PC6', 'BTN_PLAY_N', 'GPIO input', None, None),
    ('PC7', 'BTN_PREV_N', 'GPIO input', None, None),
    ('PC8', 'BTN_NEXT_N', 'GPIO input', None, None),
    ('PC9', 'BTN_VOL_UP_N', 'GPIO input', None, None),
    ('PC10', 'BTN_VOL_DOWN_N', 'GPIO input', None, None),
    ('PC11', 'STATUS_LED_CONTROL', 'GPIO; driver pending', None, None),
    ('PC0', 'BATTERY_ADC', 'Analog input; ADC channel/filter pending', None, None),
    ('PC1', 'BATTERY_SENSE_ENABLE', 'GPIO; switch circuit pending', None, None),
    ('PC2', 'CHARGE_N', 'GPIO input', None, None),
    ('PC3', 'USB_PGOOD_N', 'GPIO input', None, None),
    ('PB12', 'TEMPERATURE_OK', 'GPIO input; hardware guard pending', None, None),
    ('PB13', 'CHARGE_INHIBIT', 'GPIO; hardware guard must dominate', None, None),
]
rows = [dict(port=p, pin=pins[p], net=n, function=f, alternate_function=af,
             bm83_pin=str(b) if b is not None else None)
        for p,n,f,af,b in assignments]
assert len({r['pin'] for r in rows}) == len(rows)
assert len({r['net'] for r in rows}) == len(rows)
bm_pins=[r['bm83_pin'] for r in rows if r['bm83_pin']]
assert len(set(bm_pins))==len(bm_pins)
reserved = {p:pins[p] for p in ['PA13','PA14','NRST','PH3','PH0','PH1','PC14','PC15','PA11','PA12']}
assert not set(reserved).intersection(r['port'] for r in rows)
expected = {'PA8':'41','PA9':'42','PA10':'43','PA2':'16','PA3':'17',
            'PA5':'21','PA6':'22','PA7':'23','PA13':'46','PA14':'49'}
assert all(pins[p]==number for p,number in expected.items())
sources = [Path(__file__), ROOT/'docs/research/sources/stm32-bm83-feasibility-2026-10-22/stm32l496xx-retail-mirror.pdf',
           ROOT/'docs/research/sources/architecture-rework-2026-10-22/bm83-datasheet-H.pdf']
report = dict(status='PIN_ALLOCATION_DRAFT_NATIVE_SYMBOL_CHECKED',
              architecture_approved=True, design_ready=False, electrical_qualification=False,
              controller='STM32L496RET6', module='BM83SM1-00TB',
              mcu_symbol='MCU_ST_STM32L4:STM32L496RETx',
              package='LQFP64 normal regulator pinout; NOT LQFP64_SMPS',
              assignments=rows, reserved=reserved,
              power_pins={p:by_name[p] for p in ['VBAT','VSSA','VDDA','VSS','VDDUSB','VDD']},
              all_native_pins=native_pins,
              bm83_internal_only_pins={'24':'SYS_PWR','25':'VDD_IO'},
              bm83_test_access={'31':'P3_4 Application/Test strap','36':'USB_DM','37':'USB_DP'},
              clock_role='Pending AT configuration review; SCK/FS pins support either role. No clock-master assumption qualified.',
              alternate_function_review={'source':'ST DS11585 Rev15',
                                         'SAI1_AF13_page':109,
                                         'USART2_AF7_and_SPI1_AF5_page':100},
              native_library_sha256=hashlib.sha256(Path('/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols/MCU_ST_STM32L4.kicad_sym').read_bytes()).hexdigest(),
              limits=['Pins assigned by allocation, not proof of a working MCU port',
                      'GPIO circuit polarity, safe reset levels and power sequencing unqualified',
                      'Power tree, battery, regulator limits and analog connections pending',
                      'Package pads and power pins must be checked individually in the schematic',
                      'No schematic/ERC, PCB/DRC or mechanical placement is claimed'],
              source_sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(OUT/'pin-allocation.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'allocated_interfaces':len(rows),'native_pins':len(native_pins),'reserved_pins':len(reserved),'design_ready':False}))
