from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/camtasia-project/scripts"))
import record  # noqa: E402

TREC = b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"
STUB = r"""
import os
from pathlib import Path
import signal
import sys

mode = os.environ["RECORDER_STUB_MODE"]
args = sys.argv[1:]
assert args[:6] == ["-F30", "-ctsc2", "-x-10", "-y2", "-w64", "-h32"], args
assert args[6].startswith("-f") and args[7] == "-nTake 1.trec", args
assert args[8:] == (["--systemAudio"] if mode == "audio" else []), args
directory = Path(args[6][2:])
assert directory.is_dir() and directory.is_absolute()
Path(os.environ["RECORDER_STUB_PID"]).write_text(str(os.getpid()))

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
payload = b"invalid recording" if mode == "invalid" else b"\x00\x00\x00\x10ftypisom\x00\x00\x00\x00"
(directory / args[7][2:]).write_bytes(payload)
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
        self.output = self.root / "Take 1.trec"
        self.pid_file = self.root / "stub.pid"
        self.args = {
            "--output": str(self.output),
            "--region": "-10,2,64,32",
            "--seconds": "0.01",
            "--editor-app": str(self.app),
        }

    def invoke(self, mode: str = "silent", *flags: str) -> tuple[int, str, str]:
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

    def test_records_trec_with_system_audio(self) -> None:
        status, stdout, stderr = self.invoke("audio", "--system-audio")
        self.assertEqual(status, 0, stderr)
        self.assertEqual(
            json.loads(stdout),
            {
                "ok": True,
                "schema_version": 1,
                "owner": "camtasia-record",
                "output": str(self.output),
                "bytes": len(TREC),
                "recorderExit": 0,
            },
        )
        self.assertEqual(self.output.read_bytes(), TREC)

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

    def test_refuses_invalid_inputs_before_launch(self) -> None:
        for flag, value, error in (
            ("--output", str(self.root / "missing" / self.output.name), "output directory"),
            ("--output", str(self.output.with_suffix(".mp4")), "ending in .trec"),
            ("--region", "10,2,0,32", "width and height"),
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
