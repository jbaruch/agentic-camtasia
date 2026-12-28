"""Run one headless Camtasia export in the logged-in Mac owner's GUI domain.

Stdout is a line-oriented evidence transcript for the operator.
"""

import argparse
import json
import math
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/camtasia-project/scripts"))
import bundles
import export
import native_health
import project
import timeline


def fixture(root: Path, template: Path) -> Path:
    doc, raw = project.load(template, for_write=True)
    if doc.get("sourceBin") or project.clip_paths(doc) or doc.get("videoFormatFrameRate") != 30:
        raise ValueError("supply an empty 30 fps bundle saved by Camtasia Mac 2027.0.2")
    bundle = root / "Smoke.cmproj"
    staged = bundles.stage_bundle(template, bundle, project.digest(raw), [])
    path = bundle / "project.tscproj"
    media = bundle / "pattern.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=size=640x360:rate=30",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=1000:sample_rate=48000",
            "-t",
            "2",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(media),
        ],
        check=True,
        timeout=30,
    )
    doc, source = timeline.add_source(doc, media, path)
    doc, _ = timeline.place(
        doc,
        {
            "schema_version": 1,
            "canvas": {"width": 640, "height": 360},
            "clips": [
                {"track": lane, "source": source, "stream": stream, "duration": 2}
                for lane, stream in enumerate(("video", "audio"))
            ],
        },
    )
    candidate = root / "candidate.tscproj"
    candidate.write_bytes(project.encode_document(doc))
    applied = project.apply_candidate(path, candidate, staged["candidateSha256"], [], [])
    if not applied["changed"]:
        raise ValueError(f"check the fixture before export: {applied['validation']}")
    return path


def launch(source: Path, output: Path) -> dict:
    root = output.parent
    domain = f"gui/{os.getuid()}"
    label = f"local.camtasia.smoke.{uuid4().hex}"
    service = f"{domain}/{label}"
    stdout, stderr = root / "stdout", root / "stderr"
    plist = root / f"{label}.plist"
    plist.write_bytes(
        plistlib.dumps(
            {
                "Label": label,
                "ProgramArguments": [
                    sys.executable,
                    "-B",
                    str(Path(export.__file__).resolve()),
                    str(source),
                    "--output",
                    str(output),
                    "--timeout",
                    "90",
                ],
                "EnvironmentVariables": {"TMPDIR": str(root)},
                "RunAtLoad": True,
                "StandardOutPath": str(stdout),
                "StandardErrorPath": str(stderr),
            }
        )
    )
    subprocess.run(["launchctl", "bootstrap", domain, str(plist)], check=True)
    try:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            status = subprocess.check_output(["launchctl", "print", service], text=True)
            if re.search(r"^\tlast exit code = 0$", status, re.MULTILINE):
                report = json.loads(stdout.read_text())
                if not isinstance(report, dict):
                    raise ValueError("expected an export.py JSON object")
                return report
            if re.search(
                r"^\tlast exit code = -?\d+|^\tlast terminating signal =", status, re.MULTILINE
            ):
                raise ValueError(f"export.py failed under launchd: {stderr.read_text()}")
            time.sleep(0.5)
        raise ValueError("LaunchAgent timed out; check activation and macOS permissions")
    finally:
        subprocess.run(["launchctl", "bootout", service], check=True)


def verify(report: dict, output: Path) -> None:
    if (
        report.get("owner") != "camtasia-export"
        or report.get("schema_version") != 1
        or report.get("ok") is not True
        or report.get("renderVerified") is not False
        or type(report.get("exporterExit")) is not int
        or report.get("exporterExit") not in export.SUCCESS_CODES
        or type(report.get("productionSeconds")) not in (float, int)
        or not 0 <= report["productionSeconds"] < math.inf
        or report.get("output") != str(output)
        or output.stat().st_size == 0
        or report.get("bytes") != output.stat().st_size
        or report.get("outputSha256") != export.digest(output)
    ):
        raise ValueError(f"check export.py report and new MP4: {report}")

    streams = timeline.probe(output)["streams"]
    print([(s["codec_name"], s["duration"]) for s in streams])
    if {s["codec_type"]: s["codec_name"] for s in streams} != {"video": "h264", "audio": "aac"}:
        raise ValueError(f"expected H.264 and AAC: {streams}")
    if any(abs(float(s["duration"]) - 2) > 0.15 for s in streams):
        raise ValueError(f"expected two seconds per stream: {streams}")

    decode = ["ffmpeg", "-v", "error", "-xerror", "-i", str(output)]
    video = subprocess.check_output(
        [*decode, "-map", "0:v:0", "-vf", "scale=16:9", "-pix_fmt", "gray", "-f", "rawvideo", "-"],
        timeout=30,
    )
    frame_size = 16 * 9  # One gray byte per pixel after downscaling.
    frames = {video[i : i + frame_size] for i in range(0, len(video), frame_size)}
    audio = subprocess.check_output(
        [*decode, "-map", "0:a:0", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
        timeout=30,
    )
    samples = memoryview(audio).cast("h")
    peak = max(map(abs, samples), default=0)
    seconds = len(samples) / 8000
    if len(video) != 60 * frame_size or len(frames) < 2 or abs(seconds - 2) > 0.15 or peak < 100:
        raise ValueError(
            f"check decoded frames and tone: {len(video) / frame_size} frames, {len(frames)} distinct, peak {peak}"
        )
    print(
        f"H.264/AAC, 60 frames ({len(frames)} distinct), {seconds}s mono audio, peak {peak}/32768"
    )


def health(pid: int | None = None) -> int:
    report = native_health.require_healthy(pid)
    print(json.dumps(report))
    if report["editorPids"]:
        raise ValueError("Camtasia is running; keep the editor closed throughout the smoke test")
    return report["privacyService"]["pid"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path, help="closed, empty 30 fps .cmproj template")
    args = parser.parse_args()
    if sys.version_info < (3, 11) or sys.platform != "darwin":
        raise ValueError("run with Python 3.11+ on macOS")
    for tool in ("launchctl", "ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise ValueError(f"install {tool} and add it to PATH")
    export.app_identity(export.DEFAULT_APP)
    if not export.SRGB_PROFILE.is_file():
        raise ValueError(f"restore {export.SRGB_PROFILE}")
    root = Path(tempfile.mkdtemp(prefix="camtasia-launchagent-")).resolve()
    print(f"Inspect {root} if the smoke test fails.", file=sys.stderr, flush=True)
    source = fixture(root, args.template)
    output = root / "export.mp4"
    pid = health()
    try:
        report = launch(source, output)
    finally:
        launch_error = sys.exception()
        try:
            health(pid)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            if launch_error is None:
                raise
            launch_error.add_note(f"Native postflight also failed: {exc}")
    print(json.dumps(report))
    verify(report, output)
    shutil.rmtree(root)


if __name__ == "__main__":
    main()
