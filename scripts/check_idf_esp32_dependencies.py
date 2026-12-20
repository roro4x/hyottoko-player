"""Verify installed ESP32 submodules against the superproject's gitlinks."""
from pathlib import Path
import subprocess
root=Path(__file__).resolve().parents[1]/'tools/esp-idf'
idf_expected='ea1c174c1cbb7348bd8ba0ff1eb306246938dd80'
idf_actual=subprocess.check_output(['git','-C',str(root),'rev-parse','HEAD'],text=True).strip()
if idf_actual!=idf_expected:raise SystemExit(f'Wrong ESP-IDF revision: {idf_actual}')
required=['components/bt/controller/lib_esp32','components/esp_coex/lib',
 'components/esp_phy/lib','components/heap/tlsf','components/json/cJSON',
 'components/lwip/lwip','components/mbedtls/mbedtls',
 'components/bootloader/subproject/components/micro-ecc/micro-ecc',
 'components/mqtt/esp-mqtt','components/spiffs/spiffs','components/protobuf-c/protobuf-c',
 'components/esp_wifi/lib']
for rel in required:
 expected=subprocess.check_output(['git','-C',str(root),'ls-tree','HEAD',rel],text=True).split()[2]
 actual=subprocess.check_output(['git','-C',str(root/rel),'rev-parse','HEAD'],text=True).strip()
 if expected!=actual:raise SystemExit(f'Wrong or missing ESP32 dependency {rel}: {actual} != {expected}')
print(f'ESP32 dependency pins: {len(required)} PASS; other-SoC submodules excluded')
