"""Tests for the remote file transfer threads."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from qtpy.QtCore import QCoreApplication, QEventLoop, QTimer

from seeed_jetson_develop.modules.remote.file_download_thread import FileDownloadThread
from seeed_jetson_develop.modules.remote.file_transfer_thread import FileTransferThread


@pytest.fixture(scope="session")
def qapp() -> QCoreApplication:
    app = QCoreApplication.instance()
    if app is None:
        app = QCoreApplication(sys.argv)
    return app


class _Attr:
    """Stand-in for paramiko.SFTPAttributes."""

    def __init__(self, name: str, is_dir: bool = False, size: int = 0) -> None:
        self.filename = name
        self.st_mode = (0o040000 if is_dir else 0o100000) | 0o644
        self.st_size = size


class _FakeSFTP:
    """In-memory SFTP server: files map remote paths to byte sizes."""

    def __init__(
        self,
        files: dict[str, int] | None = None,
        dirs: set[str] | None = None,
    ) -> None:
        self.files = dict(files or {})
        self.dirs = set(dirs or ())
        self.put_calls: list[tuple[str, str]] = []
        self.get_calls: list[tuple[str, str]] = []
        self.mkdir_calls: list[str] = []
        self.closed = False

    def mkdir(self, path: str) -> None:
        # Real SFTP raises when the directory exists; the callers treat that as
        # "mkdir -p" success, so record the attempt either way.
        self.mkdir_calls.append(path)
        if path in self.dirs:
            raise OSError("directory already exists")
        self.dirs.add(path)

    def put(self, local: str, remote: str, callback: Any = None) -> None:
        self.put_calls.append((local, remote))
        size = Path(local).stat().st_size
        if callback:
            callback(0, size)
            callback(size, size)

    def get(self, remote: str, local: str, callback: Any = None) -> None:
        self.get_calls.append((remote, local))
        Path(local).parent.mkdir(parents=True, exist_ok=True)
        Path(local).write_text("payload", encoding="utf-8")
        if callback:
            size = self.files.get(remote, 100)
            callback(0, size)
            callback(size, size)

    def stat(self, path: str) -> _Attr:
        if path in self.files:
            return _Attr(Path(path).name, is_dir=False, size=self.files[path])
        if path in self.dirs:
            return _Attr(Path(path).name, is_dir=True)
        raise FileNotFoundError(path)

    def listdir_attr(self, path: str) -> list[_Attr]:
        parent = path.rstrip("/")
        entries = [
            _Attr(Path(remote).name, is_dir=False, size=size)
            for remote, size in self.files.items()
            if str(Path(remote).parent) == parent
        ]
        entries += [
            _Attr(Path(child).name, is_dir=True)
            for child in self.dirs
            if str(Path(child).parent) == parent
        ]
        return entries

    def close(self) -> None:
        self.closed = True


def _make_runner(sftp: _FakeSFTP) -> MagicMock:
    runner = MagicMock()
    runner.open_sftp.return_value = (MagicMock(), sftp)
    return runner


def _wait_for_thread(thread: FileTransferThread | FileDownloadThread, timeout_ms: int = 5000) -> None:
    loop = QEventLoop()
    thread.finished.connect(loop.quit)
    QTimer.singleShot(timeout_ms, loop.quit)
    thread.start()
    loop.exec_()


def _is_monotonic(values: list[int]) -> bool:
    return all(before <= after for before, after in zip(values, values[1:]))


# ── upload ────────────────────────────────────────────────────────────────


def test_upload_single_file(tmp_path: Path, qapp: QCoreApplication) -> None:
    source = tmp_path / "hello.txt"
    source.write_text("hello", encoding="utf-8")

    sftp = _FakeSFTP()
    thread = FileTransferThread(_make_runner(sftp), [source], "/home/seeed")

    logs: list[str] = []
    progress: list[int] = []
    done_results: list[tuple[bool, str]] = []
    thread.log.connect(logs.append)
    thread.progress.connect(progress.append)
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert sftp.put_calls == [(str(source), "/home/seeed/hello.txt")]
    assert any("hello.txt" in log for log in logs)
    # The callback reports 0% first, every later tick must not go backwards.
    assert progress[0] == 0
    assert progress[-1] == 100
    assert _is_monotonic(progress)
    assert done_results == [(True, "upload completed (1 items)")]
    assert sftp.closed


def test_upload_directory_keeps_structure(tmp_path: Path, qapp: QCoreApplication) -> None:
    folder = tmp_path / "folder"
    (folder / "nested").mkdir(parents=True)
    (folder / "nested" / "deep.txt").write_text("deep", encoding="utf-8")
    (folder / "top.txt").write_text("top", encoding="utf-8")
    loose = tmp_path / "loose.txt"
    loose.write_text("loose", encoding="utf-8")

    sftp = _FakeSFTP()
    thread = FileTransferThread(_make_runner(sftp), [folder, loose], "/home/seeed")

    file_done: list[tuple[str, bool]] = []
    done_results: list[tuple[bool, str]] = []
    thread.file_done.connect(lambda path, ok: file_done.append((path, ok)))
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    uploaded = sorted(remote for _local, remote in sftp.put_calls)
    assert uploaded == [
        "/home/seeed/folder/nested/deep.txt",
        "/home/seeed/folder/top.txt",
        "/home/seeed/loose.txt",
    ]
    assert "/home/seeed/folder/nested" in sftp.mkdir_calls
    assert all(ok for _path, ok in file_done)
    assert done_results == [(True, "upload completed (3 items)")]


def test_skip_missing_local_file(tmp_path: Path, qapp: QCoreApplication) -> None:
    missing = tmp_path / "missing.txt"

    sftp = _FakeSFTP()
    thread = FileTransferThread(_make_runner(sftp), [missing], "/home/seeed")

    logs: list[str] = []
    file_done: list[tuple[str, bool]] = []
    done_results: list[tuple[bool, str]] = []
    thread.log.connect(logs.append)
    thread.file_done.connect(lambda path, ok: file_done.append((path, ok)))
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert not sftp.put_calls
    assert any("not found" in log for log in logs)
    assert file_done == [(str(missing), False)]
    # Nothing was uploadable, so the batch must not report success.
    assert done_results == [(False, "no valid files to upload")]


def test_remote_dir_created_recursively(tmp_path: Path, qapp: QCoreApplication) -> None:
    source = tmp_path / "data.bin"
    source.write_bytes(b"\x00" * 1024)

    sftp = _FakeSFTP(dirs={"tmp"})
    thread = FileTransferThread(_make_runner(sftp), [source], "/tmp/uploads/jetson")

    done_results: list[tuple[bool, str]] = []
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    # mkdir -p order, absolute prefix kept, then the per-file parent (already
    # created, so the repeat is ignored).
    assert sftp.mkdir_calls[:3] == ["/tmp", "/tmp/uploads", "/tmp/uploads/jetson"]
    assert set(sftp.mkdir_calls) == {"/tmp", "/tmp/uploads", "/tmp/uploads/jetson"}
    assert sftp.put_calls[0][1] == "/tmp/uploads/jetson/data.bin"
    assert done_results == [(True, "upload completed (1 items)")]


def test_upload_progress_logged_per_file(tmp_path: Path, qapp: QCoreApplication) -> None:
    source = tmp_path / "chunked.bin"
    source.write_bytes(b"a" * 100)

    progress_log: list[str] = []

    class _HalfwaySFTP(_FakeSFTP):
        def put(self, local: str, remote: str, callback: Any = None) -> None:
            self.put_calls.append((local, remote))
            if callback:
                callback(0, 100)
                callback(50, 100)
                callback(100, 100)

    sftp = _HalfwaySFTP()
    thread = FileTransferThread(
        _make_runner(sftp), [source], "/home/seeed", on_log=progress_log.append
    )

    done_results: list[tuple[bool, str]] = []
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert any("[progress] chunked.bin: 50%" in log for log in progress_log)
    assert done_results == [(True, "upload completed (1 items)")]


def test_relative_remote_dir_stays_relative(tmp_path: Path, qapp: QCoreApplication) -> None:
    source = tmp_path / "rel.txt"
    source.write_text("x", encoding="utf-8")

    sftp = _FakeSFTP()
    thread = FileTransferThread(_make_runner(sftp), [source], "uploads/jetson")

    _wait_for_thread(thread)

    assert sftp.mkdir_calls[:2] == ["uploads", "uploads/jetson"]
    assert sftp.put_calls == [(str(source), "uploads/jetson/rel.txt")]


def test_upload_open_sftp_failure_emits_done(qapp: QCoreApplication) -> None:
    runner = MagicMock()
    runner.open_sftp.side_effect = RuntimeError("ssh unreachable")

    thread = FileTransferThread(runner, [Path("/tmp/x.txt")], "/home/seeed")

    done_results: list[tuple[bool, str]] = []
    logs: list[str] = []
    thread.log.connect(logs.append)
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert done_results == [(False, "ssh unreachable")]
    assert any("ssh unreachable" in log for log in logs)


# ── download ──────────────────────────────────────────────────────────────


def test_download_single_file(tmp_path: Path, qapp: QCoreApplication) -> None:
    local_dir = tmp_path / "downloads"
    sftp = _FakeSFTP(files={"/home/seeed/log.txt": 100})

    thread = FileDownloadThread(_make_runner(sftp), ["/home/seeed/log.txt"], local_dir)

    progress: list[int] = []
    done_results: list[tuple[bool, str]] = []
    thread.progress.connect(progress.append)
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert sftp.get_calls == [("/home/seeed/log.txt", str(local_dir / "log.txt"))]
    assert (local_dir / "log.txt").exists()
    assert progress[0] == 0
    assert progress[-1] == 100
    assert _is_monotonic(progress)
    assert done_results == [(True, "download completed (1 items)")]
    assert sftp.closed


def test_download_directory_keeps_structure(tmp_path: Path, qapp: QCoreApplication) -> None:
    local_dir = tmp_path / "downloads"
    sftp = _FakeSFTP(
        files={"/home/tmp/opencv/b.log": 20, "/home/tmp/opencv/c.log": 30},
        dirs={"/home/tmp/opencv"},
    )

    thread = FileDownloadThread(
        _make_runner(sftp), ["/home/tmp/opencv"], local_dir
    )

    file_done: list[tuple[str, bool]] = []
    done_results: list[tuple[bool, str]] = []
    thread.file_done.connect(lambda path, ok: file_done.append((path, ok)))
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert sorted(sftp.get_calls) == [
        ("/home/tmp/opencv/b.log", str(local_dir / "opencv" / "b.log")),
        ("/home/tmp/opencv/c.log", str(local_dir / "opencv" / "c.log")),
    ]
    assert sorted(file_done) == [
        ("/home/tmp/opencv/b.log", True),
        ("/home/tmp/opencv/c.log", True),
    ]
    assert done_results == [(True, "download completed (2 items)")]


def test_download_skip_missing_remote_file(tmp_path: Path, qapp: QCoreApplication) -> None:
    local_dir = tmp_path / "downloads"
    sftp = _FakeSFTP(files={"/home/seeed/exists.txt": 10})

    thread = FileDownloadThread(
        _make_runner(sftp),
        ["/home/seeed/missing.txt", "/home/seeed/exists.txt"],
        local_dir,
    )

    file_done: list[tuple[str, bool]] = []
    done_results: list[tuple[bool, str]] = []
    thread.file_done.connect(lambda path, ok: file_done.append((path, ok)))
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert [remote for remote, _local in sftp.get_calls] == ["/home/seeed/exists.txt"]
    assert ("/home/seeed/missing.txt", False) in file_done
    assert done_results == [(True, "download completed (1 items)")]


def test_download_all_missing_reports_failure(tmp_path: Path, qapp: QCoreApplication) -> None:
    local_dir = tmp_path / "downloads"
    sftp = _FakeSFTP()

    thread = FileDownloadThread(_make_runner(sftp), ["/home/seeed/nope.txt"], local_dir)

    done_results: list[tuple[bool, str]] = []
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert not sftp.get_calls
    assert done_results == [(False, "no valid files to download")]


def test_download_local_dir_created(tmp_path: Path, qapp: QCoreApplication) -> None:
    local_dir = tmp_path / "nested" / "save" / "here"
    assert not local_dir.exists()

    sftp = _FakeSFTP(files={"/tmp/data.bin": 42})
    thread = FileDownloadThread(_make_runner(sftp), ["/tmp/data.bin"], local_dir)

    done_results: list[tuple[bool, str]] = []
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert local_dir.exists()
    assert done_results == [(True, "download completed (1 items)")]


def test_download_sftp_failure_emits_done(qapp: QCoreApplication) -> None:
    runner = MagicMock()
    runner.open_sftp.side_effect = RuntimeError("connection lost")

    thread = FileDownloadThread(runner, ["/home/seeed/a.txt"], Path("/tmp/out"))

    done_results: list[tuple[bool, str]] = []
    thread.done.connect(lambda ok, msg: done_results.append((ok, msg)))

    _wait_for_thread(thread)

    assert done_results == [(False, "connection lost")]
