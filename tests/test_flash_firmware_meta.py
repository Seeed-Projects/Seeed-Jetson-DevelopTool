"""Firmware metadata handling: placeholder checksums and carrier folder names.

Issue #35: the j601 BSP record shipped ``"sha256": "TBD"``, which made
verification fail on a correct download. Issue #30: the j30mini archive ships a
``j40mini`` top-level folder because both SKUs share a carrier BSP.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from seeed_jetson_develop import flash as flash_module
from seeed_jetson_develop.flash import JetsonFlasher, _normalized_sha256

SHA = "4c8a5832dcaf9e12220c3ffd6767142f6240a6f5427f46b1157470cd4f5d0fc1"
ARCHIVE = "mfi_recomputer-mini-orin-nano-8g-j30-6.2-36.4.3.tar.gz"


def _flasher(tmp_path, monkeypatch, *, sha256, foldername="mfi_recomputer-orin-j40mini"):
    record = {
        "product": "j601",
        "l4t": "39.2.0",
        "mainlink": "https://example.invalid/fw.tar.gz",
        "filename": ARCHIVE,
        "foldername": foldername,
        "sha256": sha256,
    }
    data = tmp_path / "l4t_data.json"
    data.write_text(json.dumps([record]), encoding="utf-8")
    monkeypatch.setattr(flash_module, "get_data_file", lambda name: data)
    monkeypatch.setattr(flash_module, "load_json_data", lambda name, default=None: [record])
    download_dir = tmp_path / "downloads"
    download_dir.mkdir()
    return JetsonFlasher("j601", "39.2.0", download_dir=download_dir)


class TestNormalizedSha256:
    def test_placeholders_count_as_missing(self) -> None:
        for value in (None, "", "   ", "TBD", "Not provided", "abc123", "z" * 64):
            assert _normalized_sha256(value) == ""

    def test_real_digest_is_normalized(self) -> None:
        assert _normalized_sha256(f"  {SHA.upper()}\n") == SHA


class TestVerifyFirmware:
    def test_skipped_when_metadata_has_no_checksum(self, tmp_path, monkeypatch) -> None:
        flasher = _flasher(tmp_path, monkeypatch, sha256="TBD")
        (flasher.download_dir / ARCHIVE).write_bytes(b"x" * 2048)

        assert flasher.verify_firmware() is True

    def test_digest_mismatch_fails(self, tmp_path, monkeypatch) -> None:
        flasher = _flasher(tmp_path, monkeypatch, sha256="0" * 64)
        (flasher.download_dir / ARCHIVE).write_bytes(b"x" * 2048)

        assert flasher.verify_firmware() is False

    def test_digest_match_passes(self, tmp_path, monkeypatch) -> None:
        payload = b"firmware" * 256
        flasher = _flasher(
            tmp_path,
            monkeypatch,
            sha256=hashlib.sha256(payload).hexdigest().upper(),
        )
        (flasher.download_dir / ARCHIVE).write_bytes(payload)

        assert flasher.verify_firmware() is True


class TestExtractedDirResolution:
    def test_extraction_reports_shared_carrier_folder(self, tmp_path, monkeypatch) -> None:
        # Issue #30: extracting the j30mini archive must succeed and say why the
        # directory is named after j40mini, instead of looking like a bad download.
        flasher = _flasher(tmp_path, monkeypatch, sha256=SHA)
        (flasher.download_dir / ARCHIVE).write_bytes(b"archive")

        def fake_extract(archive, extract_dir):
            # Production runs `sudo tar xpf`; a plain mkdir keeps the test hermetic.
            (Path(extract_dir) / "mfi_recomputer-orin-j40mini" / "tools").mkdir(parents=True)

        monkeypatch.setattr(flasher, "_extract_archive_portable", fake_extract)

        logged: list[str] = []
        flasher._fmt = lambda key, **kwargs: logged.append(key) or key

        assert flasher.extract_firmware() is True
        assert flasher._extracted_dir is not None
        assert flasher._extracted_dir.name == "mfi_recomputer-orin-j40mini"
        assert "flash.flasher.extract_dir_note" in logged

    def test_archive_carrier_folder_wins_over_metadata(self, tmp_path, monkeypatch) -> None:
        flasher = _flasher(
            tmp_path,
            monkeypatch,
            sha256=SHA,
            foldername="mfi_recomputer-mini-orin",
        )
        extract_dir = tmp_path / "extracted"
        (extract_dir / "mfi_recomputer-orin-j40mini").mkdir(parents=True)

        resolved = flasher._detect_extracted_dir(extract_dir)

        assert resolved is not None
        assert resolved.name == "mfi_recomputer-orin-j40mini"

    def test_exact_foldername_match_is_preferred(self, tmp_path, monkeypatch) -> None:
        flasher = _flasher(tmp_path, monkeypatch, sha256=SHA)
        extract_dir = tmp_path / "extracted"
        (extract_dir / "mfi_recomputer-orin-j40mini").mkdir(parents=True)
        (extract_dir / "extra").mkdir()

        resolved = flasher._detect_extracted_dir(extract_dir)

        assert resolved is not None
        assert resolved.name == "mfi_recomputer-orin-j40mini"


def test_packaged_j601_record_has_a_real_checksum() -> None:
    # Issue #35 regression guard: the j601 record must not ship a placeholder
    # checksum again, otherwise verification is meaningless for that product.
    data_file = Path(flash_module.__file__).parent / "data" / "l4t_data.json"
    records = json.loads(data_file.read_text(encoding="utf-8"))
    j601 = [record for record in records if record["product"] == "j601"]

    assert j601, "j601 BSP metadata missing"
    for record in j601:
        assert _normalized_sha256(record["sha256"]) != ""
        assert "sharepoint.com" in record["mainlink"]
