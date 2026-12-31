"""Smoke tests for the installer build script.

These tests avoid the heavy full-archive creation and only check the
exclusion logic and generated source compilation.
"""

import io
import sys
import zipfile
from pathlib import Path

import pytest

# scripts/build_installer.py is not inside a package, so load it directly.
BUILD_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "build_installer.py"
spec = __import__("importlib.util").util.spec_from_file_location("build_installer", BUILD_SCRIPT)
build_installer = __import__("importlib.util").util.module_from_spec(spec)
sys.modules["build_installer"] = build_installer
spec.loader.exec_module(build_installer)


class TestShouldExclude:
    def test_duplicate_assets_are_excluded(self):
        # Any byte-identical file that lives in both assets/ and
        # seeed_jetson_develop/assets/ should be excluded from the root copy.
        dup = build_installer._ASSET_DUPLICATES
        assert dup, "expected at least one duplicated asset in the repo"
        for rel in dup:
            root_rel = Path("assets") / rel
            assert build_installer.should_exclude(root_rel), (
                f"expected root asset {root_rel} to be excluded"
            )

    def test_unique_root_assets_are_kept(self):
        # Assets that only exist at the top level must remain in the archive.
        root_only = [
            Path("assets") / "Reference-UI.png",
            Path("assets") / "downloads-chart.svg",
        ]
        for rel in root_only:
            if (build_installer.ROOT / rel).exists():
                assert not build_installer.should_exclude(rel), (
                    f"expected unique root asset {rel} to be kept"
                )

    def test_package_assets_are_kept(self):
        # The package copy of duplicated assets must stay in the archive.
        dup = build_installer._ASSET_DUPLICATES
        for rel in dup:
            pkg_rel = Path("seeed_jetson_develop") / "assets" / rel
            assert not build_installer.should_exclude(pkg_rel), (
                f"expected package asset {pkg_rel} to be kept"
            )

    def test_video_covers_excluded(self):
        assert build_installer.should_exclude(Path("assets/video-cover-en.png"))


class TestGeneratedWindowsInstaller:
    @staticmethod
    def _render_ps1() -> str:
        zip_bytes = io.BytesIO()
        with zipfile.ZipFile(zip_bytes, "w") as zf:
            zf.writestr("requirements.txt", "requests\n")
        return build_installer.build_windows_ps1(zip_bytes.getvalue())

    def test_ps1_template_renders_without_format_escapes(self):
        source = self._render_ps1()
        # Every literal brace in the PowerShell body is escaped in the template.
        assert "{{" not in source
        assert "}}" not in source
        assert source.count("{") == source.count("}")

    def test_pip_flags_present(self):
        source = self._render_ps1()
        assert "--no-input" in source
        assert "--disable-pip-version-check" in source

    def test_missing_python_bootstraps_with_pinned_installer(self):
        # Issue #31: a machine without Python used to dead-end here.
        source = self._render_ps1()
        assert 'param(\n    [string]$PythonInstallerPath = ""\n)' in source
        assert "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-amd64.exe" in source
        assert "5ee42c4eee1e6b4464bb23722f90b45303f79442df63083f05322f1785f5fdde" in source
        # Download goes through the Windows trust store, not Python's TLS stack.
        assert "Invoke-WebRequest" in source
        assert "curl.exe" in source
        assert "Get-FileHash" in source

    def test_bootstrap_failure_guides_manual_install(self):
        # Automatic bootstrap must still tell the user what to do by hand when
        # the download itself is blocked (offline, or a TLS-inspecting proxy).
        source = self._render_ps1()
        assert "https://www.python.org/downloads/" in source
        assert "Add Python to PATH" in source
        assert "-PythonInstallerPath" in source

    def test_python_probe_covers_per_user_install_locations(self):
        source = self._render_ps1()
        assert 'Programs\\Python\\Python311\\python.exe' in source
        assert "function Find-Python" in source
        # Join-Path throws on a null env var, so probe roots are guarded.
        assert "if ($env:LOCALAPPDATA)" in source
        assert "if ($env:ProgramFiles)" in source


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
