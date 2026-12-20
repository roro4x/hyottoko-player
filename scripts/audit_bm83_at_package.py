#!/usr/bin/env python3
"""Read-only audit of the vendor AT package; does not flash or run vendor tools."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/research/sources/bm83-at-package-2026-10-22"
ARCHIVE = SOURCE / "IS2083-Turnkey-Software-and-Tools-v1.3.1.zip"
PREFIX = "IS2083_Turnkey_1.3.1/AT v1.0.1/"
IMAGE_DIR = PREFIX + "Software/IS2083 Image/AT v1.0.1/Host mode/"
IMAGES = [
    "AT_v1.00.0100_20210526.hex",
    "MSPK2.0_DSP_FW_V1.03.000A.HEX",
    "AT_IS208x_UI_1.2.25_Demo_Package_MCU_Mode_DualLink_LinkbackLast_05292020.hex",
]
REQUIRED = [
    "Document/AudioUARTCommandSet_v2.10.pdf",
    "Document/BM83 AT v1.0.1 Release Notes.pdf",
    "Tools/Config GUI Tool/IS208x_Config_GUI_Tool v1.2.25.exe",
    "Tools/isUpdate/isupdate.exe",
    "Tools/SPKCommandSetTool/SPKCommandSetTool 206.009.exe",
]


def inspect_hex(data):
    """Validate Intel HEX records while retaining vendor semicolon metadata."""
    counts = Counter()
    memory = {}
    upper = 0
    eof = False
    metadata = []
    for number, raw in enumerate(data.splitlines(), 1):
        line = raw.strip(b" \t\r\n\0")
        if not line:
            continue
        if line.startswith(b";"):
            metadata.append(line.decode("ascii"))
            continue
        if not line.startswith(b":") or eof:
            raise ValueError(f"Unexpected record at line {number}")
        record = bytes.fromhex(line[1:].decode("ascii"))
        if len(record) < 5 or len(record) != record[0] + 5 or sum(record) % 256:
            raise ValueError(f"Invalid length/checksum at line {number}")
        length, kind = record[0], record[3]
        address = int.from_bytes(record[1:3], "big")
        payload = record[4:-1]
        counts[kind] += 1
        if kind == 0:
            if address + length > 65536:
                raise ValueError(f"Record crosses address window at line {number}")
            for offset, value in enumerate(payload):
                absolute = upper + address + offset
                if absolute in memory:
                    raise ValueError(f"Overlapping address {absolute:#x}")
                memory[absolute] = value
        elif kind == 4:
            if length != 2 or address:
                raise ValueError("Invalid extended linear address record")
            upper = int.from_bytes(payload, "big") << 16
        elif kind == 1:
            if length or address:
                raise ValueError("Invalid EOF record")
            eof = True
        else:
            raise ValueError(f"Unreviewed record type {kind}")
    if not eof or not memory:
        raise ValueError("Missing EOF or image data")
    return {
        "record_counts": dict(sorted(counts.items())),
        "payload_bytes": len(memory),
        "first_address": hex(min(memory)),
        "last_address_inclusive": hex(max(memory)),
        "metadata_lines": metadata,
        "record_checksums_valid": True,
        "overlapping_addresses": 0,
    }


def main():
    archive_data = ARCHIVE.read_bytes()
    assert len(archive_data) == 113327565, "Different archive; review expected contents first"
    with ZipFile(ARCHIVE) as archive:
        bad_entry = archive.testzip()
        assert bad_entry is None, bad_entry
        names = archive.namelist()
        for relative in REQUIRED:
            assert PREFIX + relative in names, relative
        images = []
        for name in IMAGES:
            entry = IMAGE_DIR + name
            data = archive.read(entry)
            saved = SOURCE / "selected" / name
            assert saved.read_bytes() == data, "Extracted copy differs from archive"
            images.append({
                "entry": entry, "file_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest(), **inspect_hex(data),
            })
    result = {
        "archive": str(ARCHIVE.relative_to(ROOT)),
        "archive_sha256": hashlib.sha256(archive_data).hexdigest(),
        "archive_bytes": len(archive_data), "zip_entries": len(names),
        "all_zip_crc_valid": True, "required_at_documents_and_tools_present": REQUIRED,
        "host_mode_images": images,
        "tools_installed_or_run": False,
        "flash_or_radio_operation_verified": False,
        "power_and_mechanical_qualification": False,
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
