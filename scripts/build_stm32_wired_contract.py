"""Wired STM32 clock/pin contract from primary vendor files; no MMIO writes."""
from pathlib import Path
from fractions import Fraction
import hashlib,json,re
from native_schematic import native
from sexp import children,child
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'docs/research/sources/stm32-wired-clock-2026-10-22'
OUT=ROOT/'hardware/stm32-jack25/interface-contract';OUT.mkdir(exist_ok=True)
FW=ROOT/'firmware/stm32-wired';FW.mkdir(exist_ok=True)
old=ROOT/'hardware/bm83-stm32/interface-contract/pin-allocation.json'
base=json.loads(old.read_text())
symbol=native('MCU_ST_STM32L4','STM32L496RETx')
pins={str(child(p,'number')[1]):str(child(p,'name')[1]) for sub in children(symbol,'symbol') for p in children(sub,'pin')}
assert pins==base['all_native_pins'] and len(pins)==64
assign=[]
for row in base['assignments']:
    if row['port'] in {'PA2','PA3','PB0','PB1','PB2'}:continue
    r={k:v for k,v in row.items() if k!='bm83_pin'}
    if r['port'] in {'PA8','PA9','PA10'}:
        r['codec_net']={'PA8':'I2S_BCLK','PA9':'I2S_LRCLK','PA10':'I2S_DOUT'}[r['port']]
        r['net']='MCU_'+r['codec_net'];r['series_resistor_ohms']=33
    assign.append(r)
assign += [dict(port='PB6',pin='58',net='I2C_SCL',function='I2C1_SCL',alternate_function='AF4'),
           dict(port='PB7',pin='59',net='I2C_SDA',function='I2C1_SDA',alternate_function='AF4'),
           dict(port='PB0',pin='26',net='AUDIO_RESET_N',function='GPIO output; low/reset at boot',alternate_function=None),
           dict(port='PH0',pin='5',net='HSE_IN',function='HSE bypass input from 22.5792MHz oscillator',alternate_function=None)]
assert len({r['port'] for r in assign})==len(assign)
for row in assign:assert pins[row['pin']]==row['port']

# Nominal integer tree; the real reference clock tolerance propagates to all
# these frequencies. SAI uses PLL P, not Q. L496 has the older 4-bit MCKDIV.
hse=Fraction(22579200);m,n,p,r=4,28,7,2
fin=hse/m;vco=fin*n;sysclk=vco/r;sai=vco/p;mckdiv=1
mclk=sai/(2*mckdiv);fs=mclk/256;bclk=fs*128
assert fs==44100 and bclk==5644800 and sysclk==79027200
assert 4e6<=fin<=16e6 and 64e6<=vco<=344e6
assert sysclk*Fraction(1000050,1000000)<80e6
assert (sai,mclk)==(22579200,11289600)
header=(SRC/'stm32l496xx.h').read_text()
def field(name,value):
    pos=int(re.search(r'^#define\s+'+re.escape(name)+r'_Pos\s+\((\d+)U\)',header,re.M)[1])
    mask=re.search(r'^#define\s+'+re.escape(name)+r'_Msk\s+\((0x[0-9A-Fa-f]+)UL\s*<<',header,re.M)
    assert mask and value<=int(mask[1],16),(name,value)
    return value<<pos
assert 'MCKDIV[3:0]' in header
registers={
 'RCC_PLLCFGR':field('RCC_PLLCFGR_PLLSRC',3)|field('RCC_PLLCFGR_PLLM',m-1)|field('RCC_PLLCFGR_PLLN',n)|field('RCC_PLLCFGR_PLLPEN',1)|field('RCC_PLLCFGR_PLLREN',1),
 'RCC_CCIPR_SAI1_VALUE':field('RCC_CCIPR_SAI1SEL',2),
 'SAI_CR1_DISABLED':field('SAI_xCR1_DS',4)|field('SAI_xCR1_MCKDIV',mckdiv),
 'SAI_CR2':field('SAI_xCR2_FTH',1),
 'SAI_FRCR':field('SAI_xFRCR_FRL',127)|field('SAI_xFRCR_FSALL',63)|field('SAI_xFRCR_FSDEF',1)|field('SAI_xFRCR_FSOFF',1),
 'SAI_SLOTR':field('SAI_xSLOTR_SLOTSZ',2)|field('SAI_xSLOTR_NBSLOT',3)|field('SAI_xSLOTR_SLOTEN',5)}
for key,val in registers.items():assert val<2**32
clock=dict(hse_hz=int(hse),reference_mpn='KC3225K22.5792C10E00',reference_tolerance_ppm=50,
    reference_vcc_V=[1.60,3.63],reference_icc_max_at_3v3_mA=3.5,reference_height_max_mm=.8,
    voltage_scaling='Range1',hse_mode='bypass',pll=dict(M=m,N=n,P=p,R=r,Q_enabled=False,
    PLLPDIV=0,PLLP_bit=0,input_hz=int(fin),vco_hz=int(vco)),
    sysclk_hz=int(sysclk),ahb_divider=1,apb1_divider=1,apb2_divider=1,
    sai_kernel='main PLL P',sai_kernel_hz=int(sai),sai_mckdiv=mckdiv,
    mclk_internal_hz=int(mclk),mclk_external_pin_used=False,
    pcm_nominal_hz=int(fs),bclk_nominal_hz=int(bclk),nominal_rounding_error_ppm=0,
    reference_frequency_limits_hz=[float(fs*Fraction(999950,1000000)),float(fs*Fraction(1000050,1000000))],
    sd_spi_init_hz=int(sysclk/256),sd_spi_transfer_hz=int(sysclk/8),
    format=dict(protocol='I2S',data_bits=16,frame_bits=128,fs_active_bits=64,
                slots=4,slot_bits=32,enabled_slots=[0,2],slot_mask=5,
                dma_samples_per_frame=2,dma_memory_and_peripheral_width_bits=16,
                fifo_order='L,R signed 16-bit interleaved',MSB_first=True,FS_one_bit_early=True,
                left_FS_level=0,transmit_on='falling BCLK',codec_samples_on='rising BCLK'),
    codec=dict(mclk_pin='GND; PLL input selects BCLK',P=1,R=1,J=16,D=0,NDAC=8,MDAC=4,DOSR=64,
               pll_hz=int(bclk*16),processing_block=8,existing_driver='firmware/src/aic3206.c'),
    registers=registers)
sources=[Path(__file__),old,SRC/'stm32l496xx.h',SRC/'stm32l4xx_hal_sai.c',SRC/'stm32l4xx_hal_sai.h',
         SRC/'stm32l4xx_hal_rcc_ex.h',SRC/'stm32l4xx_hal_gpio_ex.h',SRC/'kc3225k.pdf',
         SRC/'af-page-101.txt',ROOT/'docs/research/sources/stm32-bm83-feasibility-2026-10-22/l496-af-page-109.txt']
report=dict(status='WIRED_PIN_CLOCK_CONTRACT_CHECKED_NOT_COMPLETE_PORT',design_ready=False,
    controller='STM32L496RET6',codec='TLV320AIC3206IRSBR',assignments=assign,all_native_pins=pins,
    power_pins=base['power_pins'],clock=clock,
    startup_order=['Start from MSI; keep codec reset low via external pull-down',
        'Set Range1/flash latency, configure HSE bypass, wait for readiness with timeout',
        'Configure main PLL while off; wait lock and switch SYSCLK with bounded checks',
        'Start zero-filled continuous SAI/DMA before codec PLL initialization',
        'Run existing codec muted startup/calibration; unmute only when PCM stream is ready'],
    stop_order=['Mute codec while zero PCM and clocks continue',
        'Stop/reset codec, then stop SAI/DMA; do not remove BCLK during codec shutdown'],
    limits=['Configuration contract only: no startup, DMA IRQ, FatFs or linked STM32 application yet',
            'Registers are disabled-state payloads, not an executable MMIO sequence',
            'Full PLL startup/flash/DMA/underrun handling and errata audit remain open',
            'Integer ratios are exact nominally, not an assertion of zero physical clock error or jitter',
            'Full reference manual download failed; device datasheet, exact device header and official HAL reviewed',
            'No physical clock/audio operation or full PCB validation claimed'],
    sha256={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sources})
(OUT/'pin-clock-contract.json').write_text(json.dumps(report,indent=2)+'\n')
constants={**{k.upper():clock[k] for k in ['hse_hz','sysclk_hz','sai_kernel_hz','pcm_nominal_hz','bclk_nominal_hz']},**registers}
lines=['/* Generated by scripts/build_stm32_wired_contract.py. Configuration only. */',
       '#ifndef HYOTTOKO_STM32_WIRED_CLOCK_CONTRACT_H','#define HYOTTOKO_STM32_WIRED_CLOCK_CONTRACT_H','#include <stdint.h>']
lines += [f'#define STM32_WIRED_{key} UINT32_C({value})' for key,value in constants.items()]
lines += ['#endif','']
(FW/'clock_contract.h').write_text('\n'.join(lines))
print(json.dumps(dict(status=report['status'],pins=len(assign),sysclk_hz=int(sysclk),fs_hz=int(fs),registers=registers),indent=2))
