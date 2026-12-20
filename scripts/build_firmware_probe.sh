#!/bin/sh
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
TASK_CMAKE="$TASK_ROOT/tools/firmware-python/bin/cmake"
"$TASK_CMAKE" -S "$TASK_ROOT/firmware/bringup" -B "$TASK_ROOT/firmware/bringup/build" -G Ninja \
  -DCMAKE_MAKE_PROGRAM="$TASK_ROOT/tools/firmware-python/bin/ninja" \
  -DPICO_SDK_PATH="$TASK_ROOT/tools/pico-sdk" \
  -DPICO_TOOLCHAIN_PATH="$TASK_ROOT/tools/xpack-arm-none-eabi-gcc-15.2.1-1.1" \
  -DPython3_EXECUTABLE="$TASK_ROOT/tools/firmware-python/bin/python"
"$TASK_CMAKE" --build "$TASK_ROOT/firmware/bringup/build" --parallel 4
"$TASK_ROOT/tools/firmware-python/bin/python" "$TASK_ROOT/scripts/collect_probe_artifacts.py"
