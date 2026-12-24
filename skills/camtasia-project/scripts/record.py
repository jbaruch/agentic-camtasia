#!/usr/bin/env python3
"""Record a fresh screen-region TREC with Camtasia Mac 2027.0.2's CLRecorder2."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
import json
import math
import os
from pathlib import Path
import plistlib
from selectors import DefaultSelector, EVENT_READ
import signal
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from typing import BinaryIO
from xml.parsers.expat import ExpatError

import project

DEFAULT_APP = Path("/Applications/Camtasia.app")
RECORDER = Path("Contents/Resources/CLRecorder2")
STEP_TIMEOUT = 15.0
TERMINATE_TIMEOUT = 2.0
OUTPUT_TAIL = 2000
REGION_STREAM = bytes.fromhex("2b7b6af67a1f11e283d00017f200be7f")
ACTIVE: list[subprocess.Popen[bytes]] = []


def wait_for_output(
    child: subprocess.Popen[bytes],
    selector: DefaultSelector,
    step: str,
    seconds: float,
    seen: bytearray,
    marker: bytes | None = None,
) -> None:
    deadline = monotonic() + seconds
    pending = b""
    while (remaining := deadline - monotonic()) > 0:
        events = selector.select(min(remaining, STEP_TIMEOUT))
        if not events:
            continue
        key, _ = events[0]
        chunk = os.read(key.fd, 65536)
        seen.extend(chunk)
        del seen[:-OUTPUT_TAIL]
        if not chunk:
            status = child.poll()
            suffix = "" if status is None else f" (exit code {status})"
            raise ValueError(f"{step}: recorder closed stdout{suffix}{tail(seen)}")
        if marker is not None:
            *lines, pending = (pending + chunk).split(b"\n")
            if any(marker in line for line in lines):
                return
    if marker is not None:
        raise ValueError(f"{step}: timed out waiting for {marker.decode()}{tail(seen)}")


def tail(seen: bytearray) -> str:
    text = seen.decode(errors="replace").strip()
    return f"; recorder output: {text}" if text else ""


def run_recorder(command: list[str], seconds: float) -> int:
    step = "launch"
    seen = bytearray()
    try:
        child = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        ACTIVE.append(child)
        assert child.stdin is not None and child.stdout is not None
        try:
            with DefaultSelector() as selector:
                selector.register(child.stdout, EVENT_READ)
                for step, marker in (
                    ("prepare", b"%prepared"),
                    ("start", b"%running"),
                    ("record", None),
                    ("stop", b"%stopped"),
                ):
                    if marker is None:
                        wait_for_output(child, selector, step, seconds, seen)
                        continue
                    child.stdin.write(f"!!!{step}!!!\n".encode())
                    child.stdin.flush()
                    wait_for_output(child, selector, step, STEP_TIMEOUT, seen, marker)
            step = "quit"
            child.stdin.write(b"!!!quit!!!\n")
            child.stdin.flush()
            child.communicate(timeout=STEP_TIMEOUT)
            if child.returncode != 0:
                raise ValueError(
                    f"{step}: recorder exited with code {child.returncode}{tail(seen)}"
                )
            return child.returncode
        finally:
            try:
                if child.poll() is None:
                    # A failed take is discarded, so kill outright; SIGKILL cannot be ignored.
                    child.kill()
                    child.wait(timeout=TERMINATE_TIMEOUT)
            finally:
                ACTIVE.remove(child)
                for pipe in (child.stdin, child.stdout):
                    try:
                        pipe.close()
                    except BrokenPipeError:
                        # The recorder already exited, so its stdin has no reader;
                        # the step's own diagnostic is the one to report.
                        continue
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{step}: timed out waiting for recorder exit") from exc
    except OSError as exc:
        raise ValueError(f"{step}: {exc}") from exc


def boxes(stream: BinaryIO, start: int, end: int) -> Iterator[tuple[bytes, int, int]]:
    while start < end:
        stream.seek(start)
        header = stream.read(8) if end - start >= 8 else b""
        if len(header) != 8:
            raise ValueError(
                "output: recorder metadata has a truncated box header; record again, and report the Camtasia build if it recurs"
            )
        size, kind = struct.unpack(">I4s", header)
        header_size = 8
        if size == 1:
            extended = stream.read(8) if end - start >= 16 else b""
            if len(extended) != 8:
                raise ValueError(
                    "output: recorder metadata has a truncated extended box header; record again, and report the Camtasia build if it recurs"
                )
            size = int.from_bytes(extended, "big")
            header_size = 16
        elif size == 0:
            size = end - start
        if not header_size <= size <= end - start:
            raise ValueError(
                "output: recorder metadata has an invalid box size; record again, and report the Camtasia build if it recurs"
            )
        yield kind, start + header_size, start + size
        start += size


def correct_recording_region(
    stream: BinaryIO, size: int, x: int, y: int, width: int, height: int
) -> None:
    for kind, start, end in boxes(stream, 0, size):
        if kind != b"TSCM":
            continue
        for child_kind, payload, child_end in boxes(stream, start, end):
            if child_kind != b"DATA" or child_end - payload != 48:
                continue
            data = stream.read(48)
            if data[:16] != REGION_STREAM:
                continue
            record_size, left, top, stored_x, _, stored_width, stored_height = struct.unpack_from(
                "<I6i", data, 20
            )
            if (record_size, left, top, stored_x, stored_width, stored_height) == (
                24,
                0,
                0,
                x,
                width,
                height,
            ):
                # The renderer compares the region and cursor in top-left coordinates.
                stream.seek(payload + 36)
                stream.write(struct.pack("<i", y))
                return
    raise ValueError(
        f"output: recorder metadata has no recording region matching the requested "
        f"{x},{y},{width},{height}; record again with a region inside the display"
    )


def record(
    output: Path, region: str, seconds: float, fps: int, system_audio: bool, editor_app: Path
) -> dict[str, object]:
    output = output.expanduser().absolute()
    if output.suffix != ".trec":
        raise ValueError("choose an output path ending in .trec")
    if output.exists() or output.is_symlink():
        raise ValueError(f"{output} already exists, choose a new output path")
    if not output.parent.is_dir():
        raise ValueError(f"create the output directory first: {output.parent}")
    try:
        x, y, width, height = map(int, region.split(","))
    except ValueError as exc:
        raise ValueError("specify --region as four integers X,Y,W,H") from exc
    if width <= 0 or height <= 0:
        raise ValueError("set region width and height to positive integers")
    if not -(2**31) <= y < 2**31:
        raise ValueError("set the region Y coordinate to a signed 32-bit integer")
    if not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("set --seconds to a finite positive number")
    if fps <= 0:
        raise ValueError("set --fps to a positive integer")
    app = editor_app.expanduser().absolute()
    recorder = app / RECORDER
    if not recorder.is_file() or not os.access(recorder, os.X_OK):
        raise ValueError(f"no executable recorder at {recorder}, check --editor-app")
    try:
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    except (FileNotFoundError, plistlib.InvalidFileException, ExpatError) as exc:
        raise ValueError(f"{app}: select a complete Camtasia bundle with --editor-app") from exc
    if (
        not isinstance(info, dict)
        or info.get("CFBundleIdentifier") != "com.techsmith.camtasia"
        or (info.get("CFBundleShortVersionString"), info.get("CFBundleVersion"))
        != project.SUPPORTED_BUILD
    ):
        raise ValueError(f"{app}: select Camtasia Mac 2027.0.2 build 2027.147 with --editor-app")

    with TemporaryDirectory(prefix=".camtasia-record-", dir=output.parent) as directory:
        staged = Path(directory) / output.name
        command = [
            str(recorder),
            f"-F{fps}",
            "-ctsc2",
            f"-x{x}",
            f"-y{y}",
            f"-w{width}",
            f"-h{height}",
            f"-f{directory}",
            f"-n{output.name}",
        ]
        if system_audio:
            command.append("--systemAudio")
        status = run_recorder(command, seconds)
        if not staged.is_file():
            raise ValueError("output: recorder produced no TREC")
        with staged.open("r+b") as stream:
            header = stream.read(8)
            size = os.fstat(stream.fileno()).st_size
            if header[4:] != b"ftyp":
                raise ValueError(
                    "output: recorder did not produce a TREC starting with an ftyp box"
                )
            correct_recording_region(stream, size, x, y, width, height)
        try:
            os.link(staged, output)
        except FileExistsError as exc:
            raise ValueError(
                f"{output} appeared during recording, choose a new output path"
            ) from exc

    return {
        "schema_version": 1,
        "owner": "camtasia-record",
        "ok": True,
        "output": str(output),
        "bytes": size,
        "recorderExit": status,
    }


def stop_on_signal(signum: int, frame: object) -> None:
    # Kill CLRecorder2 here, so a SIGTERM arriving at any point, including during
    # cleanup, never leaves it capturing the screen.
    for child in ACTIVE:
        if child.poll() is None:
            child.kill()
    sys.exit(128 + signum)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--region", required=True, metavar="X,Y,W,H")
    parser.add_argument("--seconds", type=float, required=True)
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--system-audio", action="store_true")
    parser.add_argument("--editor-app", type=Path, default=DEFAULT_APP)
    args = parser.parse_args(argv)
    signal.signal(signal.SIGTERM, stop_on_signal)
    try:
        result = record(
            args.output, args.region, args.seconds, args.fps, args.system_audio, args.editor_app
        )
    except (OSError, ValueError) as exc:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": str(exc),
                    "action": "Fix the reported problem and record again. If the recorder stalls "
                    "or exits early, check macOS Screen Recording permission.",
                }
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
