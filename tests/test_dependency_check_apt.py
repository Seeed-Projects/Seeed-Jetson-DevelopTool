"""apt resolution and install fallback (issue #36).

Ubuntu 24.04 dropped ``libgl1-mesa-glx``. Asking apt for a name without a
candidate aborts the whole ``apt-get install`` transaction, so the dependency
bootstrap must (a) not request such names and (b) not let one such name block
the rest of the batch.
"""
from __future__ import annotations

import subprocess

import pytest

from seeed_jetson_develop import dependency_check as deps


def _policy(outputs: dict[str, str]):
    def fake_run(cmd, **kwargs):
        assert cmd[:2] == ["apt-cache", "policy"]
        return subprocess.CompletedProcess(cmd, 0, outputs.get(cmd[2], ""), "")

    return fake_run


def test_package_known_requires_installation_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        deps.subprocess,
        "run",
        _policy(
            {
                "libgl1": "libgl1:\n  Installed: 1.6.0\n  Candidate: 1.6.0\n  Version table:\n",
                "libgl1-mesa-glx": (
                    "libgl1-mesa-glx:\n  Installed: (none)\n"
                    "  Candidate: (none)\n  Version table:\n"
                ),
            }
        ),
    )

    assert deps._apt_package_known("libgl1") is True
    assert deps._apt_package_known("libgl1-mesa-glx") is False
    assert deps._apt_package_known("no-such-package") is False


def test_package_known_reads_english_candidate_label(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict = {}

    def fake_run(cmd, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(cmd, 0, "somepkg:\n  Candidate: 1.0\n", "")

    monkeypatch.setattr(deps.subprocess, "run", fake_run)

    assert deps._apt_package_known("somepkg") is True
    assert seen["env"]["LC_ALL"] == "C"


def test_installable_drops_names_without_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deps, "_apt_package_known", lambda name: name != "libgl1-mesa-glx")

    assert deps._installable(["libgl1", "libgl1-mesa-glx"]) == ["libgl1"]


def test_installable_keeps_list_when_apt_index_is_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    # Before the first `apt-get update` nothing resolves; installing anyway is
    # correct, installing nothing is not.
    monkeypatch.setattr(deps, "_apt_package_known", lambda name: False)

    assert deps._installable(["libgl1", "xvfb"]) == ["libgl1", "xvfb"]


def test_startup_packages_skip_names_without_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(deps.sys, "platform", "linux")
    monkeypatch.setattr(deps, "_has_apt", lambda: True)
    monkeypatch.setattr(
        deps,
        "_required_system_packages",
        lambda: ["xvfb", "libgl1-mesa-glx"],
    )
    monkeypatch.setattr(deps, "_apt_package_installed", lambda name: False)
    monkeypatch.setattr(
        deps,
        "_apt_package_known",
        lambda name: name in {deps._APT_INDEX_PROBE, "xvfb"},
    )

    # xvfb installs; the removed libgl1-mesa-glx must not be requested at all.
    assert deps.check_system_packages() == ["xvfb"]


def test_explicit_packages_are_never_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    # Flash host dependencies must surface even when apt cannot resolve them:
    # skipping them would start a flash without sshpass.
    monkeypatch.setattr(deps.sys, "platform", "linux")
    monkeypatch.setattr(deps, "_has_apt", lambda: True)
    monkeypatch.setattr(deps, "_apt_package_installed", lambda name: False)
    monkeypatch.setattr(
        deps,
        "_apt_package_known",
        lambda name: name == deps._APT_INDEX_PROBE,
    )

    assert deps.check_system_packages(["sshpass"]) == ["sshpass"]


def test_batch_install_failure_retries_per_package(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_check_call(cmd):
        calls.append(cmd)
        if cmd[:3] == ["sudo", "apt-get", "update"]:
            return 0
        requested = cmd[4:]
        if len(requested) > 1 or requested == ["libgl1-mesa-glx"]:
            # apt fails the whole transaction on one unresolvable name.
            raise subprocess.CalledProcessError(100, cmd)
        return 0

    monkeypatch.setattr(deps.subprocess, "check_call", fake_check_call)
    monkeypatch.setattr(deps, "_apt_package_installed", lambda name: False)

    assert deps.install_system_packages(["libgl1", "libgl1-mesa-glx"]) is False
    assert ["sudo", "apt-get", "install", "-y", "libgl1"] in calls
    assert ["sudo", "apt-get", "install", "-y", "libgl1-mesa-glx"] in calls


def test_batch_install_success_skips_per_package_retry(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_check_call(cmd):
        calls.append(cmd)
        return 0

    monkeypatch.setattr(deps.subprocess, "check_call", fake_check_call)

    assert deps.install_system_packages(["libgl1", "xvfb"]) is True
    assert calls == [
        ["sudo", "apt-get", "update"],
        ["sudo", "apt-get", "install", "-y", "libgl1", "xvfb"],
    ]


def test_install_without_apt_reports_manual_install(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(deps, "_has_apt", lambda: False)

    assert deps.install_system_packages(["xvfb"]) is False
    assert "apt-get" in capsys.readouterr().out
