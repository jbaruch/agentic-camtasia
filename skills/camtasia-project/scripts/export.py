#!/usr/bin/env python3
"""Render a saved Mac format-10 project to MP4 with Camtasia's headless exporter.

export.py PROJECT --output OUT.mp4 [--app APP] [--width W] [--height H]
[--start SECONDS] [--duration SECONDS] [--timeout SECONDS] [--font-folder DIR ...]
[--font-handoff PATH] [--lut-folder DIR ...]

PROJECT is a .cmproj bundle or project JSON whose authoring identity passes
the Mac 2027.0.2 format-10 check. APP (default /Applications/Camtasia.app)
must match native_roundtrip.SUPPORTED_BUILD. Its bundled
Contents/Resources/CLExporter renders without the editor window. The command
passes the same resource search paths the editor gives that exporter, an H.264
High/AAC AVF settings plist and the system sRGB profile. Width and height
default to the project canvas; start/duration are rational seconds converted to
the project editRate, defaulting to the whole timeline. Loudness normalization
follows the project's own targetLoudness and shouldApplyLoudnessNormalization.
Each --font-folder adds an existing directory to the bundled font search path
for this render. --font-handoff verifies a staged directory with
font_resources.verify_handoff and requires its saved project hash to match.
The renderer uses re-verified private copies of the handoff fonts after any
explicit --font-folder entries. Choose an output outside the handoff directory.
Timeline source references and supported local PNG dependencies inside SVG
sources used on the timeline must resolve to existing files.
Each --lut-folder adds an existing directory to the Color LUT search path for
this render. Every timeline LutEffect must name a CUBE in the installed Color
LUTs, the user's Color LUTs or an explicit --lut-folder.

The exporter writes into a private temporary directory beside the output; the
file is hard-linked into place (never replacing an existing file) only after it exits
with code 0 or 3, reports its production summary, leaves a nonempty file and
emits no missing-file diagnostic on stderr. Any other result, a timeout or
an existing output refuses and removes the temporary directory. The project, media and
app are never modified. Stdout schema_version 1 owner camtasia-export contains
the project hash, app identity, settings, additional fontFolders and lutFolders, output
path/hash/bytes, exporter exit code and production seconds.
renderVerified is always false: decode the output
and inspect frames and audio. Exit 0 success, 1 refusal or I/O error, 2 syntax.
Errors are JSON on stderr; --help is human-readable.
"""

from __future__ import annotations

import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any
from xml.parsers.expat import ExpatError

import font_resources
import luts
import native_roundtrip
import project
import svg_images

DEFAULT_APP = Path("/Applications/Camtasia.app")
SRGB_PROFILE = Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc")
WHOLE_TIMELINE = 9223372036854775807
SUCCESS_CODES = frozenset({0, 3})
PRODUCTION = re.compile(r"Total production time in seconds: ([0-9.]+)")
NOISE = ("[PLCrashReporter]", "[OTLP", "otlp_http")
DEFAULT_TIMEOUT = 3600


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.exit(2, json.dumps(dict(ok=False, error=message, action="run --help")) + "\n")


def app_identity(app: Path) -> dict[str, Any]:
    app = app.expanduser().resolve(strict=True)
    try:
        info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    except (plistlib.InvalidFileException, ExpatError) as exc:
        raise ValueError(f"{app}: repair Info.plist or select a complete native app") from exc
    version = info.get("CFBundleShortVersionString") if isinstance(info, dict) else None
    build = info.get("CFBundleVersion") if isinstance(info, dict) else None
    if (
        not isinstance(info, dict)
        or info.get("CFBundleIdentifier") != "com.techsmith.camtasia"
        or not isinstance(version, str)
        or (version, build) != native_roundtrip.SUPPORTED_BUILD
    ):
        raise ValueError(
            "select the verified Camtasia Mac 2027.0.2 build 2027.147 for headless export"
        )
    exporter = app / "Contents/Resources/CLExporter"
    if not exporter.is_file() or not os.access(exporter, os.X_OK):
        raise ValueError(f"{app}: the app has no executable Contents/Resources/CLExporter")
    return {"path": str(app), "version": version, "build": build, "exporter": exporter}


def settings(width: int, height: int, start: int, duration: int) -> dict[str, Any]:
    """The AVF MP4 settings plist the editor hands its exporter."""
    return {
        "AVFSettings": {
            "audioBitRate": 0,
            "audioBitRateMode": 0,
            "bitRate": 0,
            "bitRateMode": 0,
            "codec": "avc1",
            "encodeAsMono": False,
            "encodeAudio": True,
            "frameRate": 0,
            "h264Profile": "H264_High_AutoLevel",
            "keyFrameRate": 24,
            "useClippingReduction": True,
            "useHardwareAcceleration": False,
        },
        "commonSettings": {
            "exporterID": "AVF",
            "exporterSettingsVersion": 2,
            "forceKeyframesAtTOCEntries": False,
            "height": height,
            "rangeDuration": duration,
            "rangeStartTime": start,
            "scaleMethod": 0,
            "shouldRenderData": True,
            "width": width,
        },
    }


def search_arguments(app: Path) -> list[str]:
    resources = app / "Contents/Resources"
    support = Path.home() / "Library/Application Support/TechSmith/Camtasia"
    pairs = [
        ("--fontSearchFolder", resources / "fonts"),
        ("--deviceFrameSearchPath", resources),
        ("--colorLUTSearchPath", resources),
        ("--colorLUTSearchPath", support / "Color LUTs"),
        ("--colorLUTSearchPath", resources / "EffectLogoResources"),
        ("--addOnSearchPath", resources / "ClickEffects"),
        ("--addOnSearchPath", resources / "CursorEffects"),
        ("--addOnSearchPath", resources / "Transitions"),
        ("--addOnSearchPath", resources / "VisualEffects"),
        ("--cursorSoundFXPath", resources),
        ("--keystrokeImagesPath", resources),
        ("--cursorImagesFolder", resources / "Cursors"),
        ("--cursorImagePacksFolder", support / "CursorPacks"),
    ]
    return [item for flag, path in pairs for item in (flag, str(path))]


def ticks(seconds: Fraction, rate: int, name: str) -> int:
    value = seconds * rate
    if seconds < 0 or value.denominator != 1:
        raise ValueError(f"--{name} must be nonnegative and whole at the project editRate {rate}")
    return int(value)


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(project.HASH_CHUNK_BYTES), b""):
            sha.update(chunk)
    return sha.hexdigest()


def diagnostics(text: str) -> str:
    lines = text.splitlines()
    kept = [line for line in lines if line.strip() and not any(mark in line for mark in NOISE)]
    return "\n".join(kept)[-1200:]


def check_source_files(doc: dict[str, Any], media_root: Path) -> None:
    sources = doc.get("sourceBin", [])
    if not isinstance(sources, list):
        raise ValueError("/sourceBin must be an array; repair the project before exporting")
    source_ids = {
        entry["id"] for entry in sources if isinstance(entry, dict) and type(entry.get("id")) is int
    }
    referenced_ids: set[int] = set()
    clips = project.clip_paths(doc)
    for path, node in project.objects(doc.get("timeline", {}), "/timeline"):
        if path not in clips:
            continue
        error = project.source_reference_error(path, node, source_ids)
        if error is not None:
            raise ValueError(f"{error}; correct the clip source ID in the project JSON")
        if "src" in node:
            referenced_ids.add(node["src"])

    for index, entry in enumerate(sources):
        if not isinstance(entry, dict):
            raise ValueError(f"/sourceBin/{index} must be an object; repair it before exporting")
        stored = entry.get("src")
        if not isinstance(stored, str) or not stored:
            raise ValueError(
                f"/sourceBin/{index}/src must name a file; correct the path in the project JSON"
            )
        source_id = entry.get("id")
        if type(source_id) is not int or source_id not in referenced_ids:
            continue
        source = media_root / stored
        if not source.is_file():
            raise ValueError(
                f"/sourceBin/{index}/src: missing media {stored!r}; correct the path in the project JSON"
            )
        if source.suffix.lower() == ".svg":
            svg_images.local_png_references(source, svg_images.read_document(source))


def check_lut_files(doc: dict[str, Any], app: Path, folders: list[Path]) -> None:
    roots = []
    for path, effect in project.objects(doc.get("timeline", {}), "/timeline"):
        if effect.get("effectName") != "LutEffect":
            continue
        parameters = effect.get("parameters")
        source = parameters.get("lutSource") if isinstance(parameters, dict) else None
        try:
            name = luts.source_filename(source)
        except ValueError as exc:
            raise ValueError(f"{path}/parameters/lutSource: {exc}") from exc
        if not roots:
            roots = [*luts.lookup_roots(app), *folders]
        if not any((root / name).is_file() for root in roots):
            raise ValueError(
                f"{path}/parameters/lutSource: missing LUT {name!r}; restore the installed "
                "or user Color LUTs file, or pass --lut-folder DIR with the named CUBE"
            )


def export(
    project_path: Path,
    output: Path,
    app: Path = DEFAULT_APP,
    width: int | None = None,
    height: int | None = None,
    start: Fraction | None = None,
    duration: Fraction | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    *,
    font_folders: tuple[Path, ...] = (),
    font_handoff: Path | None = None,
    lut_folders: tuple[Path, ...] = (),
) -> dict[str, Any]:
    source = project.project_file(project_path)
    doc, raw = project.load(source)
    if not project.is_native_format10(doc):
        raise ValueError("export a verified Mac format-10 project saved by Camtasia 2027.0.2")
    identity = app_identity(app)
    try:
        rate = int(doc["editRate"])
        canvas = (int(doc["width"]), int(doc["height"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("the project needs numeric editRate, width and height") from exc
    size = (canvas[0] if width is None else width, canvas[1] if height is None else height)
    if min(size) <= 0:
        raise ValueError("--width and --height must be positive")
    first = ticks(start or Fraction(0), rate, "start")
    span = WHOLE_TIMELINE if duration is None else ticks(duration, rate, "duration")
    if span <= 0:
        raise ValueError("--duration must be positive")
    check_source_files(doc, source.parent)
    lut_paths = luts.folder_paths(lut_folders)
    check_lut_files(doc, Path(identity["path"]), lut_paths)
    project_sha256 = project.digest(raw)
    handoff = None
    if font_handoff is not None:
        font_handoff = font_handoff.expanduser().absolute()
        handoff = font_resources.verify_handoff(font_handoff)
        if handoff["manifest"]["projectSha256"] != project_sha256:
            raise ValueError(
                "font handoff project hash mismatch; restage it for this saved project"
            )
    font_paths = []
    for directory in font_folders:
        directory = directory.expanduser().absolute()
        if not directory.is_dir():
            raise ValueError(f"--font-folder {directory} must be an existing directory")
        font_paths.append(str(directory))
    if output.suffix.lower() != ".mp4":
        raise ValueError("--output must name an .mp4 file")
    output = output.expanduser().absolute()
    if output.exists() or output.is_symlink():
        raise ValueError(f"{output} exists; choose a new output path")
    if not output.parent.is_dir():
        raise ValueError(f"{output.parent} is not a directory")
    destination = output
    if font_handoff is not None:
        destination = output.parent.resolve(strict=True) / output.name
        if any(ancestor.samefile(font_handoff) for ancestor in destination.parents):
            raise ValueError("choose an output path outside the font handoff directory")
    if not SRGB_PROFILE.is_file():
        raise ValueError(f"{SRGB_PROFILE} is missing; restore the macOS sRGB profile")
    with tempfile.TemporaryDirectory(prefix=".camtasia-export-", dir=destination.parent) as work:
        folder = Path(work)
        render_font_paths = font_paths
        if font_handoff is not None and handoff is not None:
            snapshots = font_resources.snapshot_fonts(
                font_handoff, folder / "font-handoff", handoff["manifest"]
            )
            render_font_paths = font_paths + snapshots
            font_paths += handoff["fontFolders"]
        partial = folder / "partial.mp4"
        plist = folder / "settings.plist"
        plist.write_bytes(plistlib.dumps(settings(*size, first, span)))
        profile = folder / "srgb.icc"
        shutil.copyfile(SRGB_PROFILE, profile)
        command = [
            str(identity["exporter"]),
            "--project",
            str(source.absolute()),
            "--outputFile",
            str(partial),
            "--combinedSettings",
            str(plist),
            "--renderColorSpacePath",
            str(profile),
            "--fileColorSpacePath",
            str(profile),
            "--isPreview",
            "false",
            *search_arguments(Path(identity["path"])),
            *(item for path in render_font_paths for item in ("--fontSearchFolder", path)),
            *(item for path in lut_paths for item in ("--colorLUTSearchPath", str(path))),
        ]
        try:
            result = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError(f"the exporter did not finish within {timeout} seconds") from exc
        if "No such file or directory" in result.stderr:
            raise ValueError(
                f"the exporter failed with exit code {result.returncode}: "
                "No such file or directory; restore the missing file before exporting"
            )
        produced = PRODUCTION.search(result.stdout)
        if (
            result.returncode not in SUCCESS_CODES
            or produced is None
            or not partial.is_file()
            or partial.stat().st_size == 0
        ):
            detail = diagnostics(result.stderr + "\n" + result.stdout)
            raise ValueError(f"the exporter failed with exit code {result.returncode}: {detail}")
        try:
            os.link(partial, destination)
        except FileExistsError:
            message = f"{output} appeared during export; choose a new output path"
            raise ValueError(message) from None
    return {
        "schema_version": 1,
        "owner": "camtasia-export",
        "ok": True,
        "project": str(source),
        "projectSha256": project_sha256,
        "app": {key: identity[key] for key in ("path", "version", "build")},
        "fontFolders": font_paths,
        "lutFolders": [str(path) for path in lut_paths],
        "settings": {
            "width": size[0],
            "height": size[1],
            "rangeStartTicks": first,
            "rangeDurationTicks": span,
            "editRate": rate,
        },
        "output": str(output),
        "outputSha256": digest(destination),
        "bytes": destination.stat().st_size,
        "exporterExit": result.returncode,
        "productionSeconds": float(produced[1]),
        "renderVerified": False,
        "limits": "Decode the output and inspect frames, captions and audio before delivery.",
    }


def seconds(value: str) -> Fraction:
    return project.number(value)


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("project", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--app", type=Path, default=DEFAULT_APP)
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument("--start", type=seconds)
    parser.add_argument("--duration", type=seconds)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--font-folder", type=Path, action="append", default=[], metavar="DIR")
    parser.add_argument("--font-handoff", type=Path, metavar="PATH")
    parser.add_argument("--lut-folder", type=Path, action="append", default=[], metavar="DIR")
    args = parser.parse_args(argv)
    try:
        result = export(
            args.project,
            args.output,
            args.app,
            args.width,
            args.height,
            args.start,
            args.duration,
            args.timeout,
            font_folders=tuple(args.font_folder),
            font_handoff=args.font_handoff,
            lut_folders=tuple(args.lut_folder),
        )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        action = (
            "preserve diagnostics and check the project, app, LUT folder, font folder, font handoff "
            "and output path"
        )
        print(json.dumps(dict(ok=False, error=str(exc), action=action)), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
