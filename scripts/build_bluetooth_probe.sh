#!/bin/sh
set -eu
TASK_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
export IDF_PATH="$TASK_ROOT/tools/esp-idf"
export IDF_TOOLS_PATH="$TASK_ROOT/tools/esp-idf-tools"
export IDF_PYTHON_ENV_PATH="$IDF_TOOLS_PATH/python_env/idf5.4_py3.12_env"
export PATH="$IDF_PYTHON_ENV_PATH/bin:$TASK_ROOT/tools/firmware-python/bin:$PATH"
# IDF's generic check downloads submodules for every SoC. Check the pinned
# ESP32 dependencies explicitly before bypassing that all-target downloader.
"$IDF_PYTHON_ENV_PATH/bin/python" "$TASK_ROOT/scripts/check_idf_esp32_dependencies.py"
export IDF_SKIP_CHECK_SUBMODULES=1
. "$IDF_PATH/export.sh" >/tmp/hyottoko-idf-export.log
"$IDF_PYTHON_ENV_PATH/bin/python" "$IDF_PATH/tools/idf.py" -C "$TASK_ROOT/firmware/bluetooth" build
"$IDF_PYTHON_ENV_PATH/bin/python" "$TASK_ROOT/scripts/verify_bluetooth_fixture_build.py"
"$IDF_PYTHON_ENV_PATH/bin/python" "$TASK_ROOT/scripts/collect_bluetooth_artifacts.py"
