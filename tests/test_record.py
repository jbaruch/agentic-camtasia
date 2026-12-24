from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import plistlib
import signal
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/camtasia-project/scripts"))
import record  # noqa: E402


def box(kind: bytes, payload: bytes, *, extended: bool = False) -> bytes:
    if extended:
        return struct.pack(">I4sQ", 1, kind, 16 + len(payload)) + payload
    return struct.pack(">I4s", 8 + len(payload), kind) + payload


TREC_PREFIX = box(b"ftyp", b"isom\0\0\0\0") + box(b"mdat", b"media" * 200_000, extended=True)
OTHER_DATA = box(b"DATA", b"\x01" * 16 + struct.pack("<III", 1, 4, 123))
REGION_HEADER = bytes.fromhex("2b7b6af67a1f11e283d00017f200be7f") + struct.pack("<II", 1, 24)
REGION_Y_OFFSET = len(TREC_PREFIX) + 16 + len(OTHER_DATA) + 16 + len(REGION_HEADER) + 12


def trec(width: int = 64) -> bytes:
    region = REGION_HEADER + struct.pack("<6i", 0, 0, -10, 1080 - 2 - 32, width, 32)
    return TREC_PREFIX + box(
        b"TSCM", OTHER_DATA + box(b"DATA", region, extended=True), extended=True
    )


STUB = r"""
import os
from pathlib import Path
import shutil
import signal
import sys

Path(os.environ["RECORDER_STUB_PID"]).write_text(str(os.getpid()))
mode = os.environ["RECORDER_STUB_MODE"]
args = sys.argv[1:]
assert args[:6] == ["-F30", "-ctsc2", "-x-10", "-y2", "-w64", "-h32"], args
assert args[6].startswith("-f") and args[7] == "-nTake 1.trec", args
assert args[8:] == (["--systemAudio"] if mode == "audio" else []), args
directory = Path(args[6][2:])
assert directory.is_dir() and directory.is_absolute()

assert input() == "!!!prepare!!!"
if mode in ("timeout", "hang"):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    print("stub: screen capture not permitted", flush=True)
    if mode == "hang":
        signal.pause()
else:
    print("noise before %prepared acknowledgement", flush=True)
assert input() == "!!!start!!!"
print("%running", flush=True)
assert input() == "!!!stop!!!"
output = directory / args[7][2:]
if mode == "invalid":
    output.write_bytes(b"invalid recording")
else:
    shutil.copyfile(directory.parent / "stub.trec", output)
print("Couldn't open meta data file", flush=True)
print("%stopped", flush=True)
assert input() == "!!!quit!!!"
sys.exit(7 if mode == "nonzero" else 0)
"""


class RecordTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.app = self.root / "Stub Camtasia.app"
        self.recorder = self.app / "Contents/Resources/CLRecorder2"
        self.recorder.parent.mkdir(parents=True)
        self.recorder.write_text(f"#!{sys.executable}\n{STUB}", encoding="utf-8")
        self.recorder.chmod(0o755)
        self.write_app_identity("2027.0.2", "2027.147")
        self.output = self.root / "Take 1.trec"
        self.pid_file = self.root / "stub.pid"
        self.stub_trec = self.root / "stub.trec"
        self.args = {
            "--output": str(self.output),
            "--region": "-10,2,64,32",
            "--seconds": "0.01",
            "--editor-app": str(self.app),
        }

    def write_app_identity(
        self,
        version: str,
        build: str,
        identifier: str = "com.techsmith.camtasia",
    ) -> None:
        (self.app / "Contents/Info.plist").write_bytes(
            plistlib.dumps(
                {
                    "CFBundleIdentifier": identifier,
                    "CFBundleShortVersionString": version,
                    "CFBundleVersion": build,
                }
            )
        )

    def invoke(self, mode: str = "silent", *flags: str) -> tuple[int, str, str]:
        self.stub_trec.write_bytes(
            TREC_PREFIX
            if mode == "missing-tscm"
            else trec(width=63 if mode == "mismatched-width" else 64)
        )
        stdout, stderr = io.StringIO(), io.StringIO()
        with (
            patch.dict(
                os.environ,
                {"RECORDER_STUB_MODE": mode, "RECORDER_STUB_PID": str(self.pid_file)},
            ),
            patch.object(record, "STEP_TIMEOUT", 1.0),
            patch.object(record, "TERMINATE_TIMEOUT", 0.05),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = record.main([*(f"{key}={value}" for key, value in self.args.items()), *flags])
        return status, stdout.getvalue(), stderr.getvalue()

    def test_refuses_unsupported_build_before_launch(self) -> None:
        wrong = {
            "identifier": {"identifier": "com.example.other"},
            "short version": {"version": "2026.2.5"},
            "build": {"build": "2026.136"},
        }
        with patch.object(record, "DEFAULT_APP", self.app):
            for name, change in wrong.items():
                for use_default in (False, True):
                    with self.subTest(wrong=name, use_default=use_default):
                        self.write_app_identity(
                            **{"version": "2027.0.2", "build": "2027.147", **change}
                        )
                        self.pid_file.unlink(missing_ok=True)
                        self.output.unlink(missing_ok=True)
                        saved = dict(self.args)
                        if use_default:
                            del self.args["--editor-app"]
                        status, stdout, stderr = self.invoke()
                        self.args = saved
                        self.assertFalse(self.pid_file.exists(), "recorder stub ran")
                        self.assertFalse(self.output.exists())
                        self.assertEqual(status, 1)
                        self.assertEqual(stdout, "")
                        self.assertIn("Camtasia Mac 2027.0.2 build 2027.147", stderr)

    def test_records_trec_with_system_audio(self) -> None:
        status, stdout, stderr = self.invoke("audio", "--system-audio")
        self.assertEqual(status, 0, stderr)
        original = self.stub_trec.read_bytes()
        self.assertEqual(
            json.loads(stdout),
            {
                "ok": True,
                "schema_version": 1,
                "owner": "camtasia-record",
                "output": str(self.output),
                "bytes": len(original),
                "recorderExit": 0,
            },
        )
        offset = REGION_Y_OFFSET
        self.assertEqual(
            self.output.read_bytes(),
            original[:offset] + struct.pack("<i", 2) + original[offset + 4 :],
        )

    def test_missing_marker_times_out_and_reaps_recorder(self) -> None:
        status, stdout, stderr = self.invoke("timeout")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("prepare: timed out waiting for %prepared", stderr)
        self.assertIn("recorder output: stub: screen capture not permitted", stderr)
        self.assertFalse(self.output.exists())
        with self.assertRaises(ProcessLookupError):
            os.kill(int(self.pid_file.read_text()), 0)

    def test_sigterm_stops_recorder(self) -> None:
        script = Path(record.__file__)
        env = {**os.environ, "RECORDER_STUB_MODE": "hang", "RECORDER_STUB_PID": str(self.pid_file)}
        child = subprocess.Popen(
            [sys.executable, "-B", str(script), *(f"{k}={v}" for k, v in self.args.items())],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        assert child.stderr is not None
        stderr_pipe = child.stderr

        def stop_processes() -> None:
            child.kill()
            child.wait(timeout=10)
            self.kill_stub()
            stderr_pipe.close()

        self.addCleanup(stop_processes)
        deadline = time.monotonic() + 10
        while not self.pid_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        time.sleep(0.3)
        child.send_signal(signal.SIGTERM)
        _, stderr = child.communicate(timeout=10)
        self.assertEqual(child.returncode, 128 + signal.SIGTERM, stderr)
        with self.assertRaises(ProcessLookupError):
            os.kill(int(self.pid_file.read_text()), 0)
        self.assertFalse(self.output.exists())

    def test_signal_handler_kills_active_recorder(self) -> None:
        sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
        self.addCleanup(sleeper.wait)
        self.addCleanup(sleeper.kill)
        record.ACTIVE.append(sleeper)
        self.addCleanup(record.ACTIVE.clear)
        with self.assertRaises(SystemExit) as raised:
            record.stop_on_signal(signal.SIGTERM, None)
        self.assertEqual(raised.exception.code, 128 + signal.SIGTERM)
        self.assertEqual(sleeper.wait(timeout=5), -signal.SIGKILL)

    def kill_stub(self) -> None:
        try:
            os.kill(int(self.pid_file.read_text()), signal.SIGKILL)
        except (FileNotFoundError, ProcessLookupError):
            return

    def test_nonzero_exit_does_not_publish(self) -> None:
        status, stdout, stderr = self.invoke("nonzero")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("quit: recorder exited with code 7", stderr)
        self.assertFalse(self.output.exists())

    def test_invalid_trec_does_not_publish(self) -> None:
        status, stdout, stderr = self.invoke("invalid")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("ftyp", stderr)
        self.assertFalse(self.output.exists())

    def test_existing_output_is_preserved(self) -> None:
        self.output.write_bytes(b"existing contents")
        status, _, stderr = self.invoke()
        self.assertEqual(status, 1)
        self.assertIn("already exists", stderr)
        self.assertEqual(self.output.read_bytes(), b"existing contents")
        self.assertFalse(self.pid_file.exists())

    def test_missing_or_mismatched_region_does_not_publish(self) -> None:
        for mode in ("missing-tscm", "mismatched-width"):
            with self.subTest(mode=mode):
                status, stdout, stderr = self.invoke(mode)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, "")
                self.assertIn(
                    "output: recorder metadata has no recording region matching the request", stderr
                )
                self.assertFalse(self.output.exists())

    def test_refuses_invalid_inputs_before_launch(self) -> None:
        for flag, value, error in (
            ("--output", str(self.root / "missing" / self.output.name), "output directory"),
            ("--output", str(self.output.with_suffix(".mp4")), "ending in .trec"),
            ("--region", "10,2,0,32", "width and height"),
            ("--region", "10,2147483648,64,32", "signed 32-bit integer"),
            ("--seconds", "0", "finite positive number"),
            ("--seconds", "nan", "finite positive number"),
            ("--fps", "0", "positive integer"),
            ("--editor-app", str(self.root / "missing.app"), "no executable recorder"),
        ):
            with self.subTest(flag=flag, value=value), patch.dict(self.args, {flag: value}):
                status, stdout, stderr = self.invoke()
                self.assertEqual(status, 1)
                self.assertEqual(stdout, "")
                self.assertIn(error, stderr)
                self.assertFalse(self.pid_file.exists())
