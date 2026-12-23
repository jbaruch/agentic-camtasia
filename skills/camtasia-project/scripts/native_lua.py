#!/usr/bin/env python3
"""Author, read back, inventory and preview projects through Camtasia's own Lua API.

native_lua.py construct PROJECT --clip-id ID (--effect NAME | --behavior NAME |
    --transition NAME --side left|right --duration SECONDS) --output CANDIDATE
native_lua.py donor --output NEW.cmproj (--effect NAME | --behavior NAME |
    --transition NAME | --callout NAME)
native_lua.py captions PROJECT --clip-id ID [--style block|scrolling] --output CANDIDATE
native_lua.py split PROJECT --clip-id ID --at SECONDS --output CANDIDATE
native_lua.py trim PROJECT --clip-id ID [--start SECONDS] [--end SECONDS] --output CANDIDATE
native_lua.py stretch PROJECT --clip-id ID --factor RATIONAL --output CANDIDATE
native_lua.py ripple PROJECT --start SECONDS --duration SECONDS [--track N] [--stitch]
    --output CANDIDATE
native_lua.py audio-range PROJECT --track N --start SECONDS --duration SECONDS
    --mode silence|volume|restore --ramp SECONDS [--volume V] --output CANDIDATE
native_lua.py hold PROJECT --track N --at SECONDS --duration SECONDS --hold-track M
    --output CANDIDATE
native_lua.py audio-split PROJECT --track N --at SECONDS --mode separate|remove --output CANDIDATE
native_lua.py place PROJECT --kind placeholder|group --track N --at SECONDS
    --duration SECONDS --output CANDIDATE
native_lua.py stitch PROJECT --track N --first-at SECONDS --second-at SECONDS --output CANDIDATE
native_lua.py group PROJECT --track N --start SECONDS --duration SECONDS
    [--width W --height H] --output CANDIDATE
native_lua.py import PROJECT --media PATH --track N --at SECONDS [--duration SECONDS]
    --output CANDIDATE
native_lua.py library-insert PROJECT --asset PATH --track N --at SECONDS --output CANDIDATE
native_lua.py smartfocus PROJECT --clip-id ID --duration SECONDS --output CANDIDATE
native_lua.py readback PROJECT
native_lua.py inventory PROJECT
native_lua.py frame PROJECT --time SECONDS --output PNG [--width W --height H]
Every command accepts [--editor-app APP] [--timeout SECONDS].

macOS only. Camtasia Mac 2027.0.2 (build 2027.147, project format 10.0) runs
Lua 5.4 scripts inside the editor through its bundled Contents/Resources/CamtasiaMCP
server. The editor must be the sole running editor and match the project's
authoring identity (native_roundtrip
select_editor), with no open documents, and its agentic workflows enabled:
defaults keys EnableAgenticWorkflows and CMACFSAgenticWorkflows in
com.techsmith.camtasia. Writing those two keys and ScriptExecutionPermission=2
with the editor closed enables Lua without a Script Execution Request, as verified
from a cleared state (references/native-lua.md, Enabling it).
If a Script Execution Request blocks automation,
report it as a residual.

Each command opens PROJECT (or the new CANDIDATE) as the only document, runs one
generated script, then saves edits or closes read-only operations unsaved
through native_lua.applescript; the project opens through
LaunchServices (`open -a`), which brings Camtasia to the front. Edits first copy a .tscproj
file byte-for-byte to CANDIDATE, a new file in the same directory, so relative
media resolve; the original is never opened or changed. Clips are located by
their scene-0 lane and position, confirmed against the JSON start/duration,
because the Lua API exposes no clip IDs. construct adds an effect, behavior or
transition by its native name (see inventory) with Camtasia's defaults; a
transition duration is whole project ticks. captions adds a native dynamic-caption
display for an audio-bearing clip's transcription. Camtasia renumbers IDs on
save, so read IDs again from the candidate.

split takes absolute timeline seconds. trim takes seconds to remove from either
end. stretch takes a rational duration multiplier. ripple deletes an absolute
timeline range and closes the gap. See split, trim, stretch and ripple
for input validation and edit and session for reporting and candidate retention.

readback compares Camtasia's loaded view of each top-level clip (lane, start,
duration, scalar translation/scale/crop, effect and visual-animation counts)
with the JSON and reports mismatches such as clips that are retimed or missing.
Effect identifiers can survive load and save even if the renderer omits them.
inventory lists the build's visual and audio effects with
parameter types, limits and defaults, behaviors, transitions by category,
canned animations and dynamic-caption styles. frame renders one composited
frame (whole-tick time) to a new PNG through Camtasia.outputSingleFrame.

Stdout is JSON schema_version 1 owner camtasia-native-lua with ok, command,
project/candidate hashes, editor and the command's result. renderVerified is
false for edits. Exit 0 success, 1 refusal, mismatch or native
failure, 2 syntax. Errors are JSON on stderr.
"""

from __future__ import annotations

import argparse
from collections import Counter
from collections.abc import Callable
from contextlib import ExitStack
from fractions import Fraction
from functools import partial
import json
import os
from pathlib import Path, PureWindowsPath
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from typing import IO, Any

import native_health
import native_roundtrip
import project
import transitions

OWNER = "camtasia-native-lua"
SENTINEL = "AGENTIC_CAMTASIA_LUA_RESULT:"
DEFAULT_TIMEOUT = 330
OPEN_WAIT = 120
# Crash-recovery snapshots that Camtasia writes while a Library asset Group is created.
CAMTASIA_AUTOSAVE_DIR = Path(
    "~/Library/Application Support/TechSmith/Camtasia/AutoSave"
).expanduser()
AUTOSAVE_FILENAME = re.compile(
    r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}-([1-9][0-9]*)-[0-9a-fA-F]+\.tscproj"
)
PREFERENCES = "com.techsmith.camtasia"
TRANSCRIPTION_CONSENT_KEY = "EnableAITranscription"
WORKFLOW_KEYS = ("EnableAgenticWorkflows", "CMACFSAgenticWorkflows")
CONSTRUCTORS = {
    "effect": ("effectLibrary.visualEffectNames", "Effect"),
    "behavior": ("behaviorLibrary.behaviorNames", "BehaviorEffect"),
}
STILL_IMAGE_SUFFIXES = {".bmp", ".heic", ".jpeg", ".jpg", ".png", ".svg", ".tif", ".tiff"}
PLACE_TYPES = {"placeholder": "PlaceholderMedia", "group": "Group"}
DONOR_KINDS = (*CONSTRUCTORS, "transition", "callout")
DONOR_ANCHOR = "32-basic-speech-bubble"
CAPTION_STYLES = ("block", "scrolling")
GEOMETRY = {
    "translation0": "xPosition",
    "translation1": "yPosition",
    "scale0": "xScale",
    "scale1": "yScale",
    "geometryCrop0": "cropLeft",
    "geometryCrop1": "cropTop",
    "geometryCrop2": "cropRight",
    "geometryCrop3": "cropBottom",
}
GEOMETRY_DEFAULTS = {"scale0": 1.0, "scale1": 1.0}
TOLERANCE = 1e-6

# A JSON encoder and result channel for the sandbox, which drops print output and
# has no io library; an error message is the only text that reaches the caller.
PRELUDE = r"""
local function encode(v)
  local t = type(v)
  if v == nil then return "null"
  elseif t == "boolean" then return tostring(v)
  elseif t == "number" then
    if math.type(v) == "integer" then return string.format("%d", v) end
    if v ~= v or v == math.huge or v == -math.huge then return "null" end
    return string.format("%.17g", v)
  elseif t == "string" then
    return '"' .. v:gsub('[%c"\\]', function(c)
      return string.format("\\u%04x", string.byte(c))
    end) .. '"'
  elseif t == "table" then
    local parts = {}
    if #v > 0 or next(v) == nil then
      for _, x in ipairs(v) do parts[#parts + 1] = encode(x) end
      return "[" .. table.concat(parts, ",") .. "]"
    end
    local keys = {}
    for k in pairs(v) do keys[#keys + 1] = tostring(k) end
    table.sort(keys)
    for _, k in ipairs(keys) do parts[#parts + 1] = encode(k) .. ":" .. encode(v[k]) end
    return "{" .. table.concat(parts, ",") .. "}"
  end
  return encode(tostring(v))
end
local function finish(result) error("AGENTIC_CAMTASIA_LUA_RESULT:" .. encode(result), 0) end
local function list(values)
  local out = {}
  for _, x in ipairs(values) do out[#out + 1] = x end
  return out
end
local P = Camtasia.currentProject
local function clip(lane, position, start, duration)
  local track = P.tracks[lane]
  local m = track and track.mediaVector[position]
  if not m then error("lane " .. lane .. " has no clip " .. position, 0) end
  local r = m.timeRange
  if r.start ~= start or r.duration ~= duration then
    error("Camtasia sees lane " .. lane .. " clip " .. position .. " at " .. r.start .. "+" ..
      r.duration .. ", not the JSON's " .. start .. "+" .. duration, 0)
  end
  return m
end
"""


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.exit(2, json.dumps(dict(ok=False, error=message, action="run --help")) + "\n")


def placeholder_size(media: dict, document: dict) -> tuple[float, float] | None:
    """Return the saved placeholder's canvas size when it has the native shape.

    The Mac 2027.0.2 native placeholder has no source, an empty ident, canvas-sized
    attribute dimensions, scalar 1, mediaStart 0 and mediaDuration equal to its duration.
    """
    attributes = media.get("attributes")
    if not isinstance(attributes, dict) or attributes.get("ident") != "" or "src" in media:
        return None
    size: list[float] = []
    for key in ("width", "height"):
        value, canvas = attributes.get(key), document.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
            return None
        if isinstance(canvas, bool) or not isinstance(canvas, (int, float)) or value != canvas:
            return None
        size.append(float(value))
    if (
        project.number(media.get("scalar", 1)) != 1
        or project.number(media.get("mediaStart", 0)) != 0
        or project.number(media.get("mediaDuration")) != project.number(media.get("duration"))
    ):
        return None
    return size[0], size[1]


def lua_string(text: str) -> str:
    """Quote any text as a Lua literal using decimal byte escapes."""
    return '"' + "".join(f"\\{byte}" for byte in text.encode("utf-8")) + '"'


def lanes(doc: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        tracks = doc["timeline"]["sceneTrack"]["scenes"][0]["csml"]["tracks"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError(
            "the project has no scene-0 timeline; supply a complete project file"
        ) from exc
    if not isinstance(tracks, list):
        raise ValueError("scene-0 tracks are not a list; repair the project JSON")
    return tracks


def top_clips(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """Top-level clips in Lua order: 1-based lane, 1-based position, ID and timing."""
    clips = []
    for lane_index, lane in enumerate(lanes(doc), start=1):
        medias = sorted(lane.get("medias", []), key=lambda m: project.number(m["start"]))
        for position, media in enumerate(medias, start=1):
            clips.append(
                {
                    "lane": lane_index,
                    "position": position,
                    "id": media.get("id"),
                    "type": media.get("_type"),
                    "media": media,
                }
            )
    return clips


def locate(doc: dict[str, Any], clip_id: int) -> dict[str, Any]:
    matches = [c for c in top_clips(doc) if c["id"] == clip_id]
    if len(matches) != 1:
        raise ValueError(
            f"clip {clip_id} is not exactly one top-level clip; check the project JSON"
        )
    return matches[0]


def whole_ticks(seconds: Fraction, edit_rate: int | Fraction, label: str) -> int:
    ticks = seconds * edit_rate
    if ticks.denominator != 1 or ticks < 0:
        raise ValueError(f"{label} must be a nonnegative whole number of project ticks")
    return int(ticks)


def rational(text: str) -> Fraction:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError) as exc:
        raise ValueError(f"{text!r} is not a rational number of seconds") from exc


def scalar(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    return None


def visual_animation_count(intervals: list[Any], effects: list[Any]) -> int:
    # A native save can materialize the visual interval for a MediaMatte intensity keyframe.
    # Matching end times and durations identify the same visual animation.
    represented = {
        (project.number(interval["endTime"]), project.number(interval["duration"]))
        for interval in intervals
        if isinstance(interval, dict) and "endTime" in interval and "duration" in interval
    }
    matte_intervals = set()
    for effect in effects:
        if not isinstance(effect, dict) or effect.get("effectName") != "MediaMatte":
            continue
        parameters = effect.get("parameters")
        intensity = parameters.get("intensity") if isinstance(parameters, dict) else None
        frames = intensity.get("keyframes") if isinstance(intensity, dict) else None
        if not isinstance(frames, list):
            continue
        for frame in frames:
            if isinstance(frame, dict) and "endTime" in frame and "duration" in frame:
                duration = project.number(frame["duration"])
                if duration > 0:
                    matte_intervals.add((project.number(frame["endTime"]), duration))
    return len(intervals) + len(matte_intervals - represented)


def expected(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """What Camtasia should report for each top-level clip, from the JSON alone."""
    rows = []
    for c in top_clips(doc):
        media = c["media"]
        # Linked UnifiedMedia keeps geometry and intervals on its video child
        # (references/animations.md); timing and effects stay on the wrapper.
        owner = media.get("video") if media.get("_type") == "UnifiedMedia" else media
        owner = owner if isinstance(owner, dict) else {}
        parameters = owner.get("parameters")
        tracks = owner.get("animationTracks")
        where = f"lane {c['lane']} clip {c['position']} (id {c['id']})"
        if parameters is not None and not isinstance(parameters, dict):
            raise ValueError(f"{where}: correct parameters to a JSON object before readback")
        if tracks is not None and not isinstance(tracks, dict):
            raise ValueError(f"{where}: correct animationTracks to a JSON object before readback")
        parameters = parameters or {}
        effects = media.get("effects") or []
        # A Motion Path drives position, so Camtasia reports its path, not the static translation.
        path = any(
            isinstance(e, dict)
            and e.get("effectName") == "MediaPath"
            and e.get("bypassed") is not True
            for e in effects
        )
        geometry = {}
        for key, name in GEOMETRY.items():
            if path and key in ("translation0", "translation1"):
                continue
            value = scalar(parameters.get(key, GEOMETRY_DEFAULTS.get(key, 0.0)))
            if value is not None:
                geometry[name] = value
        visual = (tracks or {}).get("visual") or []
        rows.append(
            {
                "lane": c["lane"],
                "position": c["position"],
                "id": c["id"],
                "start": project.number(media["start"]),
                "duration": project.number(media["duration"]),
                "effects": len(effects),
                "visualAnimations": visual_animation_count(visual, effects),
                "geometry": geometry,
            }
        )
    return rows


def compare(rows: list[dict[str, Any]], observed: list[dict[str, Any]]) -> list[str]:
    seen = {(o["lane"], o["position"]): o for o in observed}
    mismatches = []
    lanes_seen = {o["lane"] for o in observed}
    for row in rows:
        key = (row["lane"], row["position"])
        where = f"lane {row['lane']} clip {row['position']} (id {row['id']})"
        got = seen.pop(key, None)
        if got is None:
            mismatches.append(f"{where}: Camtasia did not load it")
            continue
        for field in ("start", "duration", "effects", "visualAnimations"):
            if got.get(field) is not None and got[field] != row[field]:
                mismatches.append(f"{where}: {field} JSON {row[field]} vs Camtasia {got[field]}")
        geometry = got.get("geometry")
        geometry = geometry if isinstance(geometry, dict) else {}
        visual = "visualAnimations" in got
        for name, value in row["geometry"].items():
            actual = geometry.get(name)
            if actual is None:
                if visual:
                    mismatches.append(f"{where}: Camtasia could not read {name}")
            elif abs(actual - value) > TOLERANCE * max(1.0, abs(value)):
                mismatches.append(f"{where}: {name} JSON {value} vs Camtasia {actual}")
    for (lane, position), got in sorted(seen.items()):
        mismatches.append(f"lane {lane} clip {position}: Camtasia loaded a clip the JSON lacks")
    if not lanes_seen and rows:
        mismatches.append("Camtasia reported no clips")
    return mismatches


def workflows_enabled(read=subprocess.run) -> None:
    for key in WORKFLOW_KEYS:
        result = read(
            ["defaults", "read", PREFERENCES, key], capture_output=True, text=True, check=False
        )
        if result.returncode or result.stdout.strip() not in ("1", "true", "YES"):
            raise ValueError(
                f"Camtasia agentic workflows are off: run `defaults write {PREFERENCES} {key} "
                "-bool YES` for EnableAgenticWorkflows and CMACFSAgenticWorkflows while closed. "
                "Start the matching bundle with open -a."
            )


class LuaScriptError(ValueError):
    """Camtasia reported a completed Lua script failure."""


class DonorSaveError(ValueError):
    """The donor save was refused or failed with a definite outcome."""


def parse_reply(text: str) -> Any:
    """Extract the script's result, or raise with the Lua error Camtasia returned."""
    if "Timed out" in text and SENTINEL not in text:
        raise ValueError(
            "The script timed out with an unknown outcome. If a Script Execution Request "
            "or another modal blocks automation, report it as a residual without interacting with it."
        )
    index = text.find(SENTINEL)
    if index < 0:
        message, stderr_marker, _ = text.partition("\n--- stderr ---")
        message = message.strip()
        error = f"the Lua script failed in Camtasia: {message or 'no message'}"
        if message and stderr_marker:
            raise LuaScriptError(error)
        raise ValueError(error)
    line = text[index + len(SENTINEL) :].split("\n", 1)[0]
    try:
        return json.loads(line)
    except json.JSONDecodeError as exc:
        raise ValueError("Camtasia returned an unreadable script result") from exc


def pump(stream: IO[str], lines: queue.Queue[str]) -> None:
    """Forward each line, then "" at end of stream; a thread keeps reads off the clock."""
    for line in stream:
        lines.put(line)
    lines.put("")


def call_mcp(server: Path, script: Path, timeout: float) -> str:
    """Run one script through CamtasiaMCP's stdio JSON-RPC and return its text."""
    messages = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "agentic-camtasia", "version": "1"},
            },
        },
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "run_camtasia_lua", "arguments": {"script_path": str(script)}},
        },
    ]
    process = subprocess.Popen(
        [str(server)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    assert process.stdin is not None and process.stdout is not None
    lines: queue.Queue[str] = queue.Queue()
    reader = threading.Thread(target=pump, args=(process.stdout, lines), daemon=True)
    try:
        process.stdin.write("".join(json.dumps(m) + "\n" for m in messages))
        process.stdin.flush()
        reader.start()
        deadline = time.monotonic() + timeout
        while True:
            try:
                line = lines.get(timeout=max(0.0, deadline - time.monotonic()))
            except queue.Empty:
                raise ValueError(
                    "CamtasiaMCP did not answer in time; repeat the native health check"
                ) from None
            if not line:
                raise ValueError(
                    "CamtasiaMCP exited without an answer; repeat the native health check"
                )
            try:
                reply = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(reply, dict) or reply.get("id") != 2:
                continue
            if "error" in reply:
                raise ValueError(f"CamtasiaMCP refused the call: {reply['error']}")
            content = (reply.get("result") or {}).get("content") or []
            return "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
    finally:
        process.kill()
        process.wait()
        if reader.is_alive():
            reader.join(timeout=5)
        process.stdin.close()
        process.stdout.close()


def applescript(
    action: str, path: Path, editor: dict[str, Any], scratch_identity: str | None = None
) -> bool | str:
    """Run one document action; new returns the window and project IDs and check can report loading."""
    script = Path(__file__).with_suffix(".applescript")
    command = ["osascript", str(script), action, str(path), editor["app"]]
    if scratch_identity is not None:
        command.extend(scratch_identity.split())
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False,
            timeout=90,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"Camtasia {action} did not complete: {exc}. {native_roundtrip.editor_recovery()}"
        ) from exc
    if result.returncode:
        error = result.stderr.strip()
        if action == "check" and error.endswith("(3)"):
            return False
        detail = f"Camtasia {action} failed: {error}. {native_roundtrip.editor_recovery(error)}"
        if action == "save-new" and error.endswith("(9100)"):
            raise DonorSaveError(detail)
        raise ValueError(detail)
    if action == "new":
        ids = result.stdout.split()
        if len(ids) != 2 or any(
            not value.isascii() or not value.isdecimal() or int(value) == 0 for value in ids
        ):
            raise ValueError("Donor ownership unverified. Preserve the open document state")
        return " ".join(ids)
    return True


def open_document(path: Path, editor: dict[str, Any], wait: float = OPEN_WAIT) -> None:
    """Open PATH through LaunchServices and wait until it is Camtasia's only document."""
    subprocess.run(["open", "-a", editor["app"], str(path)], check=True, timeout=30)
    deadline = time.monotonic() + wait
    while not applescript("check", path, editor):
        if time.monotonic() > deadline:
            raise ValueError(
                f"Camtasia did not finish opening the project. {native_roundtrip.editor_recovery()}"
            )
        time.sleep(1)


class PreflightError(ValueError):
    """The session failed before attempting to open the document."""


def require_valid_project(doc: dict[str, Any], media_root: Path) -> None:
    validation = project.validate(doc, media_root)
    if not validation["ok"]:
        raise ValueError(
            "the project has structural or native compatibility errors; run project.py "
            f"validate and fix them first: {'; '.join(validation['errors'][:3])}"
        )


def preflight(
    path: Path, editor_app: Path | None, *, fresh: bool = False
) -> tuple[dict[str, Any], dict[str, Any], Path]:
    doc = None
    if not fresh:
        target = project.project_file(path)
        doc, _ = project.load(target)
        require_valid_project(doc, target.parent)
        project.ensure_closed(target)
    workflows_enabled()
    health = native_health.require_healthy()
    editor = native_roundtrip.select_editor(doc, health, editor_app)
    server = Path(editor["app"]) / "Contents/Resources/CamtasiaMCP"
    if not server.is_file() or not os.access(server, os.X_OK):
        raise ValueError(
            "the running app has no executable CamtasiaMCP; "
            "use Camtasia Mac 2027.0.2 (build 2027.147, project format 10.0) "
            "with its bundled CamtasiaMCP"
        )
    applescript("empty", path, editor)
    return health, editor, server


def session(
    path: Path,
    body: str | Callable[[Path], str],
    save: bool,
    editor_app: Path | None,
    timeout: float,
) -> tuple[Any, dict[str, Any]]:
    """Run Lua in the sole document, then save or discard it."""
    fresh = callable(body)
    try:
        if callable(body):
            health, editor, server = preflight(path, editor_app, fresh=True)
            body = body(Path(editor["app"]))
        else:
            health, editor, server = preflight(path, editor_app)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise PreflightError(str(exc)) from exc
    scratch_identity = None
    try:
        if fresh:
            identity = applescript("new", path, editor)
            if not isinstance(identity, str):
                raise ValueError("Donor ownership unverified. Preserve the open document state")
            scratch_identity = identity
        else:
            open_document(path, editor)
        with tempfile.TemporaryDirectory(prefix="agentic-camtasia-lua-") as directory:
            script = Path(directory) / "command.lua"
            script.write_text(PRELUDE + body, encoding="utf-8")
            result = parse_reply(call_mcp(server, script, timeout))
        if fresh:
            if not isinstance(result, dict) or result.get("before") == result.get("after"):
                raise LuaScriptError(
                    "the donor object was not inserted; inspect the native inventory"
                )
            applescript("save-new", path, editor, scratch_identity)
        else:
            applescript("save" if save else "discard", path, editor)
        after = native_health.require_healthy(health["privacyService"]["pid"])
        if editor["pid"] not in after["editorPids"]:
            raise ValueError(
                "the editor instance changed during the Lua command; repeat the native health check"
            )
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        recovery = native_roundtrip.editor_recovery()
        detail = str(exc).removesuffix(recovery).rstrip()
        if (scratch_identity is not None and isinstance(exc, (LuaScriptError, DonorSaveError))) or (
            not fresh and save and isinstance(exc, LuaScriptError)
        ):
            discard_action = "discard-new" if fresh else "discard"
            document = "Scratch document" if fresh else "Candidate document"
            cleanup = "Donor cleanup" if fresh else "Candidate cleanup"
            try:
                applescript(discard_action, path, editor, scratch_identity)
            except ValueError as cleanup_error:
                cleanup_detail = str(cleanup_error).removesuffix(recovery).rstrip()
                detail += f" {cleanup} could not close the {document.lower()}. {cleanup_detail}"
            else:
                raise ValueError(
                    f"Preserve any output at {path}. {detail} {document} closed."
                ) from exc
        raise ValueError(f"Preserve {path} and the document state. {detail} {recovery}") from exc
    return result, editor


def candidate_path(source: Path, output: Path) -> Path:
    if source.is_dir() or source.suffix != ".tscproj":
        raise ValueError(
            "native Lua edits take a .tscproj file; supply the .tscproj file inside the bundle"
        )
    output = output.resolve()
    if output.suffix != ".tscproj" or output.parent != source.parent:
        raise ValueError("write the candidate as a new .tscproj beside the project")
    return output


def new_candidate(source: Path, output: Path) -> Path:
    source = source.resolve()
    output = candidate_path(source, output)
    with output.open("xb") as stream:
        stream.write(source.read_bytes())
    return output


def clip_binding(c: dict[str, Any]) -> str:
    m = c["media"]
    return f"local m = clip({c['lane']}, {c['position']}, {m['start']}, {m['duration']})\n"


def clip_target(doc: dict[str, Any], clip_id: int) -> str:
    return clip_binding(locate(doc, clip_id))


def named_insert(name: str, names: str, action: str, count: str) -> str:
    return (
        f"local known = false\nfor _, n in ipairs(Camtasia.{names}) do if n == {lua_string(name)} "
        "then known = true end end\n"
        f"if not known then error({lua_string(name + ' is not a native name in this build')}"
        ", 0) end\n"
        f"local before = {count}\n{action}\nfinish({{before = before, after = {count}}})\n"
    )


def effect_insert(kind: str, name: str) -> str:
    names, method = CONSTRUCTORS[kind]
    action = f"m:add{method}(P:create{method}({lua_string(name)}))"
    return named_insert(name, names, action, "m.getNumberOfEffects")


def add_effect(kind: str, doc: dict[str, Any], args: argparse.Namespace) -> str:
    return clip_target(doc, args.clip_id) + effect_insert(kind, getattr(args, kind))


def transition_insert(name: str, side: str, ticks: int | str) -> str:
    action = f"m:add{side}Transition(P:createTransition({lua_string(name)}, {ticks}))"
    return named_insert(name, "transitionLibrary.transitionNames", action, f"m.has{side}Transition")


def transition(doc: dict[str, Any], args: argparse.Namespace) -> str:
    target = clip_target(doc, args.clip_id)
    if args.side is None or args.duration is None:
        raise ValueError("a transition needs --side and --duration")
    ticks = whole_ticks(rational(args.duration), int(doc["editRate"]), "--duration")
    if ticks == 0:
        raise ValueError("a transition needs a positive --duration")
    return target + transition_insert(args.transition, args.side.capitalize(), ticks)


# The transparent zero-stroke Bold rectangle Camtasia leaves when a media Quick Property
# is cleared; media_replacement.py clear resizes it to the cleared media.
CLEARED_MEDIA = "cleared-media"
CLEARED_MEDIA_DEFINITION = {
    "kind": "remix",
    "shape": "shape-rectangle",
    "style": "bold",
    "width": 640,
    "height": 360,
    "fill-color": "00000000",
    "fill-style": "solid",
    "stroke-style": "solid",
    "stroke-width": 0.0,
}


def donor_body(kind: str, name: str, app: Path) -> str:
    resources = app / "Contents/Resources/AnnotationsBin/Callout"
    stem = name if kind == "callout" else DONOR_ANCHOR
    definition = resources / f"{stem}.json"
    if kind == "callout" and name == CLEARED_MEDIA:
        text = json.dumps(CLEARED_MEDIA_DEFINITION)
    elif not stem or Path(stem).name != stem or not definition.is_file():
        raise ValueError(
            f"select a bundled callout by filename stem in {resources} or {CLEARED_MEDIA}"
        )
    else:
        text = definition.read_text(encoding="utf-8")
    body = (
        "local t = P:createNewTrack()\n"
        f"t:addMediaAtTime(0, P:createCalloutFromJsonWithDuration("
        f"{lua_string(text)}, 2 * P.editFPS))\n"
        "local m = t.mediaVector[1]\n"
        "if not m then error('Camtasia did not insert the donor callout', 0) end\n"
    )
    if kind == "callout":
        return body + "finish({before = 0, after = 1})\n"
    if kind == "transition":
        return body + transition_insert(name, "Left", "P.editFPS")
    return body + effect_insert(kind, name)


def donor(args: argparse.Namespace) -> dict[str, Any]:
    output = args.output.expanduser()
    if output.suffix != ".cmproj":
        raise ValueError("choose a new .cmproj bundle for --output")
    output = output.parent.resolve(strict=True) / output.name
    if not output.parent.is_dir() or os.path.lexists(output):
        raise ValueError(f"choose a new .cmproj bundle in an existing directory: {output}")
    kind = next(kind for kind in DONOR_KINDS if getattr(args, kind) is not None)
    name = getattr(args, kind)
    if not name.strip():
        raise ValueError(f"supply a native name for --{kind}")
    result, editor = session(
        output, partial(donor_body, kind, name), True, args.editor_app, args.timeout
    )
    if not output.is_dir() or output.is_symlink():
        raise ValueError(f"Camtasia did not save a donor bundle at {output}; inspect editor state")
    target = project.project_file(output)
    try:
        saved, raw = project.load(target)
        validation = project.validate(saved, target.parent)
    except (OSError, ValueError) as exc:
        raise ValueError(f"Preserve {output}. Cannot read the saved donor: {exc}") from exc
    if not project.is_native_format10(saved):
        raise ValueError(f"Preserve {output}. {native_roundtrip.SUPPORTED_PROJECT}")
    if not validation["ok"]:
        raise ValueError(f"Preserve {output}. Invalid native donor: {validation['errors'][:3]}")
    return dict(
        schema_version=1,
        owner=OWNER,
        ok=True,
        command="donor",
        kind=kind,
        name=name,
        candidate=str(output),
        candidateSha256=project.digest(raw),
        editor=editor,
        result=result,
        validation=validation,
        renderVerified=False,
    )


def captions(doc: dict[str, Any], args: argparse.Namespace) -> str:
    style = f", {lua_string(args.style)}" if args.style else ""
    return clip_target(doc, args.clip_id) + (
        "if not m:hasAudio() then error('the clip carries no audio to caption', 0) end\n"
        "local before = P.numTracks\n"
        f"local added = Camtasia.speech.addDynamicCaptions(m{style})\n"
        "finish({added = added, lanesBefore = before, lanesAfter = P.numTracks})\n"
    )


CUT_TIMING = """\
local function timing(m)
  local r = m.timeRange
  return {start = r.start, duration = r.duration}
end
"""


def timing_target(doc: dict[str, Any], clip_id: int) -> dict[str, Any]:
    paths = project.clip_paths(doc)
    matches = [
        node
        for path, node in project.objects(doc.get("timeline", {}), "/timeline")
        if path in paths and node.get("id") == clip_id
    ]
    if len(matches) != 1:
        raise ValueError(f"clip {clip_id} must identify exactly one clip; check the project JSON")
    for c in top_clips(doc):
        if c["media"] is matches[0]:
            if any(isinstance(c["media"][key], str) for key in ("start", "duration")):
                raise ValueError(
                    f"clip {clip_id} has string timing; use JSON numbers for start and duration"
                )
            return c
    raise ValueError(
        f"clip {clip_id} is outside the scene-0 top level; native Lua cannot edit nested clips "
        "or clips in other scenes. Select a scene-0 top-level clip"
    )


def require_cut_frame(
    doc: dict[str, Any], media_type: str | None, seconds: Fraction, label: str
) -> None:
    if media_type == "AMFile":
        return
    fps = project.number(doc.get("videoFormatFrameRate"))
    if fps <= 0 or (seconds * fps).denominator != 1:
        raise ValueError(
            f"{label} must land on a whole project frame; check the project frame rate"
        )


def split(doc: dict[str, Any], args: argparse.Namespace) -> str:
    c = timing_target(doc, args.clip_id)
    start, duration = c["media"]["start"], c["media"]["duration"]
    seconds = rational(args.at)
    ticks = whole_ticks(seconds, project.number(doc.get("editRate")), "--at")
    if not start < ticks < start + duration:
        raise ValueError("--at must be strictly inside the clip on the timeline")
    require_cut_frame(doc, c["type"], seconds, "--at")
    lane, position = c["lane"], c["position"]
    return (
        CUT_TIMING
        + clip_binding(c)
        + f"""\
local before = timing(m)
local track = P.tracks[{lane}]
for i, other in ipairs(track.mediaVector) do
  local r = other.timeRange
  if i ~= {position} and r.start < {ticks} and r.start + r.duration > {ticks} then
    error('another clip crosses --at on this lane; move it to a different lane', 0)
  end
end
track:splitAtTime({ticks})
local left = clip({lane}, {position}, {start}, {ticks - start})
local right = clip({lane}, {position + 1}, {ticks}, {start + duration - ticks})
finish({{before = before, after = {{timing(left), timing(right)}}}})
"""
    )


def trim(doc: dict[str, Any], args: argparse.Namespace) -> str:
    c = timing_target(doc, args.clip_id)
    m = c["media"]
    edit_rate = project.number(doc.get("editRate"))
    start = whole_ticks(rational(args.start), edit_rate, "--start")
    end = whole_ticks(rational(args.end), edit_rate, "--end")
    if start + end == 0 or start + end >= m["duration"]:
        raise ValueError("trim must remove some time and leave a positive clip duration")
    if start:
        require_cut_frame(doc, c["type"], (m["start"] + start) / edit_rate, "new --start edge")
    if end:
        new_end = m["start"] + m["duration"] - end
        require_cut_frame(doc, c["type"], new_end / edit_rate, "new --end edge")
    actions = "".join(
        f"m:trim{edge}({amount})\n" for edge, amount in (("Start", start), ("End", end)) if amount
    )
    return (
        CUT_TIMING
        + clip_binding(c)
        + f"""\
local before = timing(m)
{actions}finish({{before = before, after = timing(m)}})
"""
    )


def lua_ratio(value: Fraction, label: str) -> str:
    if max(value.numerator, value.denominator) > int(sys.float_info.max):
        raise ValueError(f"{label} operands exceed Lua's numeric range; use a smaller ratio")
    return f"{value.numerator} / {value.denominator}"


def stretch(doc: dict[str, Any], args: argparse.Namespace) -> str:
    """Accept 0 < factor <= 100 and emit the rational operands for Lua division."""
    c = timing_target(doc, args.clip_id)
    if c["type"] == "StitchedMedia":
        raise ValueError("Camtasia cannot stretch StitchedMedia; select an unstitched clip")
    factor = project.number(args.factor)
    if not 0 < factor <= 100:
        raise ValueError("--factor must be greater than 0 and at most 100")
    start, duration = c["media"]["start"], c["media"]["duration"]
    new_duration = factor * duration
    if new_duration < 1:
        raise ValueError("--factor must leave at least one project tick of clip duration")
    lua_factor = lua_ratio(factor, "--factor")
    new_end = start + new_duration
    following = [
        other
        for other in top_clips(doc)
        if other["lane"] == c["lane"] and other["position"] > c["position"]
    ]
    try:
        overlaps = any(other["media"]["start"] < new_end for other in following)
    except TypeError as exc:
        raise ValueError("use JSON numbers for the following clips' start fields") from exc
    if overlaps:
        raise ValueError(
            "the stretched clip would overlap the next clip on this lane; reduce --factor"
        )
    return (
        CUT_TIMING
        + clip_binding(c)
        + f"""\
local before = timing(m)
m:stretch({lua_factor})
finish({{before = before, after = timing(m)}})
"""
    )


def single_scene_lanes(doc: dict[str, Any], command: str) -> list[dict[str, Any]]:
    tracks = lanes(doc)
    if len(doc["timeline"]["sceneTrack"]["scenes"]) > 1:
        raise ValueError(f"{command} needs a single-scene project; select a project with one scene")
    return tracks


def insertion_lane(doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    tracks = single_scene_lanes(doc, args.command)
    if not 1 <= args.track <= len(tracks):
        raise ValueError("--track must select an existing 1-based scene-0 lane")
    return tracks[args.track - 1]


def clear_insertion(
    doc: dict[str, Any], track: dict[str, Any], planned: dict[str, Any], lane: int, label: str
) -> int:
    existing = track.get("medias", [])
    if not isinstance(existing, list):
        raise ValueError("repair the target lane's medias array before inserting")
    scene = {"csml": {"tracks": [{"medias": [*existing, planned]}]}}
    if project.native_lane_collisions(doc | {"timeline": {"sceneTrack": {"scenes": [scene]}}}):
        raise ValueError(f"{label} overlaps a clip on track {lane}; choose a clear interval")
    return len(existing)


def insertion_binding(lane: int, count: int) -> str:
    return f"""\
local track = P.tracks[{lane}]
if not track then error("Camtasia cannot find the requested scene-0 lane", 0) end
local before = #list(track.mediaVector)
if before ~= {count} then error("Camtasia sees a different lane clip count", 0) end
"""


def placement_timing(doc: dict[str, Any], args: argparse.Namespace) -> dict[str, int]:
    rate = project.number(doc.get("editRate"))
    at, length = rational(args.at), rational(args.duration)
    if rate <= 0 or length <= 0:
        raise ValueError("place needs a positive project edit rate and --duration")
    start = whole_ticks(at, rate, "--at")
    duration = whole_ticks(length, rate, "--duration")
    require_cut_frame(doc, PLACE_TYPES[args.kind], at, "--at")
    require_cut_frame(doc, PLACE_TYPES[args.kind], length, "--duration")
    return {"start": start, "duration": duration}


def place(doc: dict[str, Any], args: argparse.Namespace) -> str:
    track = insertion_lane(doc, args)
    planned = placement_timing(doc, args)
    start, duration = planned["start"], planned["duration"]
    count = clear_insertion(
        doc, track, {"_type": PLACE_TYPES[args.kind], **planned}, args.track, "the placement"
    )
    constructor = (
        f"P:createPlaceholder({duration})"
        if args.kind == "placeholder"
        else f"P:createGroup(Camtasia.TimeRange({start}, {duration}))"
    )
    return (
        CUT_TIMING
        + insertion_binding(args.track, count)
        + f"""\
local item = {constructor}
if not item then error("Camtasia could not construct the requested media", 0) end
track:addMediaAtTime({start}, item)
local after = timing(item)
if #list(track.mediaVector) ~= before + 1 or after.start ~= {start} or after.duration ~= {duration} then
  error("Camtasia did not place the requested media at the requested timing", 0)
end
finish({{before = before, after = after}})
"""
    )


def structural_ticks(doc: dict[str, Any], value: str, label: str) -> int:
    seconds = rational(value)
    rate = project.number(doc.get("editRate"))
    if rate <= 0:
        raise ValueError("structural edits need a positive project edit rate")
    require_cut_frame(doc, None, seconds, label)
    return whole_ticks(seconds, rate, label)


def lane_rows(doc: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    track = insertion_lane(doc, args)
    if track.get("magnetic"):
        raise ValueError("use a nonmagnetic lane for structural edits")
    return [row for row in top_clips(doc) if row["lane"] == args.track]


def structural_binding(row: dict[str, Any], target: str) -> str:
    item = row["media"]
    start, duration = (clip_ticks(item, key) for key in ("start", "duration"))
    return f"{target} = clip({row['lane']}, {row['position']}, {start}, {duration})\n"


def clip_ticks(media: dict[str, Any], field: str) -> int:
    value = project.number(media.get(field))
    if value < 0 or value.denominator != 1:
        raise ValueError(f"clip {media.get('id')} needs nonnegative, whole-tick {field}")
    return int(value)


def refuse_transitions(
    doc: dict[str, Any], args: argparse.Namespace, rows: list[dict[str, Any]]
) -> None:
    ids = {row["id"] for row in rows}
    for transition in transitions.transition_list(insertion_lane(doc, args)):
        if ids.intersection((transition.get("leftMedia"), transition.get("rightMedia"))):
            raise ValueError(f"{args.command} cannot replace clips with lane transitions")


def stitch_selection(doc: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    rows = lane_rows(doc, args)
    rate = project.number(doc.get("editRate"))
    if rate <= 0:
        raise ValueError("stitch needs a positive project edit rate")
    starts = sorted(
        (
            whole_ticks(rational(args.first_at), rate, "--first-at"),
            whole_ticks(rational(args.second_at), rate, "--second-at"),
        )
    )
    pairs = [
        (left, right)
        for left, right in zip(rows, rows[1:])
        if [project.number(row["media"]["start"]) for row in (left, right)] == starts
    ]
    if len(pairs) != 1:
        raise ValueError("stitch needs two adjacent top-level clip starts on the selected lane")
    first, second = pairs[0]
    refuse_transitions(doc, args, [first, second])
    left, right = first["media"], second["media"]
    if starts[0] + clip_ticks(left, "duration") != starts[1]:
        raise ValueError("stitch needs touching timeline spans")
    if (
        first["type"] not in ("VMFile", "ScreenVMFile", "AMFile")
        or first["type"] != second["type"]
        or left.get("src") != right.get("src")
        or left.get("trackNumber", 0) != right.get("trackNumber", 0)
    ):
        raise ValueError(
            "stitch needs two VMFile, ScreenVMFile or AMFile clips sharing the same source stream"
        )
    for item in (left, right):
        if project.number(item.get("scalar")) != 1 or clip_ticks(
            item, "mediaDuration"
        ) != clip_ticks(item, "duration"):
            raise ValueError("stitch needs unity-speed source spans")
    if clip_ticks(left, "mediaStart") + clip_ticks(left, "duration") != clip_ticks(
        right, "mediaStart"
    ):
        raise ValueError("stitch needs contiguous source spans")
    return [first, second]


def stitch(doc: dict[str, Any], args: argparse.Namespace) -> str:
    first, second = stitch_selection(doc, args)
    left, right = first["media"], second["media"]
    start = clip_ticks(left, "start")
    duration = clip_ticks(left, "duration") + clip_ticks(right, "duration")
    return (
        CUT_TIMING
        + insertion_binding(args.track, len(lane_rows(doc, args)))
        + structural_binding(first, "local left")
        + structural_binding(second, "local right")
        + f"""\
track:stitchMedia(left, right)
if #list(track.mediaVector) ~= before - 1 then
  error("Camtasia did not replace the two clips with one stitch", 0)
end
local item = clip({args.track}, {first["position"]}, {start}, {duration})
finish({{before = before, after = timing(item)}})
"""
    )


def group_window(doc: dict[str, Any], args: argparse.Namespace) -> tuple[int, int]:
    start = structural_ticks(doc, args.start, "--start")
    duration = structural_ticks(doc, args.duration, "--duration")
    if duration == 0:
        raise ValueError("group needs a positive --duration")
    if (args.width is None) != (args.height is None) or (
        args.width is not None and (args.width <= 0 or args.height <= 0)
    ):
        raise ValueError("group size requires both positive --width and --height")
    return start, duration


def plain_group_child(media: dict[str, Any]) -> None:
    defaults = project.CLIP_GEOMETRY_DEFAULTS | {"volume": 1}
    parameters = media.get("parameters", {})
    attributes = media.get("attributes", {})
    metadata = media.get("metadata", {})
    if not all(isinstance(fields, dict) for fields in (parameters, attributes, metadata)):
        raise ValueError(
            f"group needs valid parameter and attribute objects on clip {media.get('id')}"
        )
    neutral_metadata = {
        "audiateLinkedSession": "",
        "clipSpeedAttribute": {"type": "bool", "value": False},
        "colorAttribute": {"type": "color", "value": [0, 0, 0, 0]},
        "effectApplied": "none",
    }
    for key, parameter in parameters.items():
        value = parameter
        if isinstance(parameter, dict):
            value = parameter.get("defaultValue")
            if parameter.get("keyframes"):
                value = None
        if key not in defaults or value != defaults[key]:
            raise ValueError(f"group cannot recreate clip {media.get('id')}'s edited parameters")
    if (
        any(media.get(key) for key in ("effects", "animationTracks", "sourceEffect"))
        or any(key != "ident" for key in attributes)
        or any(value != neutral_metadata.get(key) for key, value in metadata.items())
        or any(
            key
            not in {
                "_type",
                "id",
                "src",
                "trackNumber",
                "start",
                "duration",
                "mediaStart",
                "mediaDuration",
                "scalar",
                "parameters",
                "attributes",
                "metadata",
                "effects",
                "animationTracks",
                "effectApplied",
                "trimStartSum",
                "sourceEffect",
            }
            for key in media
        )
        or media.get("effectApplied", "none") != "none"
    ):
        raise ValueError(
            f"group cannot recreate clip {media.get('id')}'s edited attributes or effects"
        )


def group_selection(doc: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    start, duration = group_window(doc, args)
    end = start + duration
    selected = []
    for row in lane_rows(doc, args):
        item = row["media"]
        left = project.number(item["start"])
        right = left + project.number(item["duration"])
        if right <= start or left >= end:
            continue
        if left < start or right > end:
            raise ValueError("group range partially overlaps a clip on the selected lane")
        if row["type"] not in ("VMFile", "IMFile", "AMFile"):
            raise ValueError("group supports top-level VMFile, IMFile and AMFile clips")
        clip_ticks(item, "start")
        length = clip_ticks(item, "duration")
        offset = clip_ticks(item, "mediaStart")
        source_duration = clip_ticks(item, "mediaDuration")
        # Camtasia 2027.0.2 saves plain images with trimStartSum set to 1.
        image_trim = item.get("trimStartSum", 0)
        if (
            project.number(item.get("scalar")) != 1
            or (
                row["type"] == "IMFile"
                and (offset != 0 or image_trim is True or image_trim not in (0, 1))
            )
            or (row["type"] != "IMFile" and source_duration != length)
            or item.get("trackNumber", 0) != 0
        ):
            raise ValueError("group needs unity-speed, recreatable file clips on source track 0")
        plain_group_child(item)
        selected.append(row)
    if not selected:
        raise ValueError("group needs at least one clip inside the selected range")
    refuse_transitions(doc, args, selected)
    return selected


def local_source(root: Path, stored: str) -> Path:
    if "://" in stored or PureWindowsPath(stored).drive or "\\" in stored:
        raise ValueError(f"{stored}: use a local file source")
    return (root / stored).resolve()


def group_size(doc: dict[str, Any], args: argparse.Namespace) -> tuple[int, int]:
    if args.width is not None:
        return args.width, args.height
    size: list[int] = []
    # Native 2027.0.2 saves integral canvas sizes as floats, for example 1920.0.
    for value in (doc.get("width"), doc.get("height")):
        if type(value) is int:
            number = value
        elif type(value) is float and value.is_integer():
            number = int(value)
        else:
            number = 0
        if number <= 0:
            raise ValueError("group needs positive integer canvas dimensions or an explicit size")
        size.append(number)
    return size[0], size[1]


def group(doc: dict[str, Any], args: argparse.Namespace) -> str:
    start, duration = group_window(doc, args)
    selected = group_selection(doc, args)
    width, height = group_size(doc, args)
    root = project.project_file(args.project).resolve().parent
    sources = {source["id"]: source for source in doc["sourceBin"]}
    originals, children = [], []
    for index, row in enumerate(selected, 1):
        item = row["media"]
        entry = sources[item["src"]]
        streams = entry.get("sourceTracks")
        expected_kind = {"VMFile": 0, "IMFile": 1, "AMFile": 2}[row["type"]]
        if (
            not isinstance(streams, list)
            or not streams
            or not isinstance(streams[0], dict)
            or streams[0].get("type") != expected_kind
            or (expected_kind != 0 and len(streams) != 1)
        ):
            raise ValueError(
                "group needs a matching selected stream and single-stream images or audio"
            )
        stream = streams[0]
        span = stream.get("range")
        stream_rate = project.number(stream.get("editRate"))
        if not isinstance(span, list) or len(span) != 2 or stream_rate <= 0:
            raise ValueError("group needs a selected source stream range and positive edit rate")
        offset = clip_ticks(item, "mediaStart")
        length = clip_ticks(item, "duration")
        capacity = (project.number(span[1]) - project.number(span[0])) * (
            project.number(doc["editRate"]) / stream_rate
        )
        # A still image's stream is one frame, held for the whole clip; only its start is bounded.
        still = expected_kind == 1
        if offset < 0 or length <= 0 or (offset != 0 if still else offset + length > capacity):
            raise ValueError(
                f"clip {item['id']} exceeds its selected source stream range; "
                "trim it to the source bounds before grouping"
            )
        path = local_source(root, entry["src"])
        if not path.is_file():
            raise ValueError(f"{path}: restore the selected clip's source file before grouping")
        source = lua_string(str(path))
        relative = clip_ticks(item, "start") - start
        originals.append(structural_binding(row, f"originals[{index}]"))
        if row["type"] == "VMFile":
            constructor = f"P:createVMFileSourceRange({source}, {offset}, {length})"
        else:
            constructor = f"P:createMedia({source})"
        trim = f"  child:trimStart({offset})\n" if row["type"] == "AMFile" and offset else ""
        resize = "" if row["type"] == "VMFile" else f"  child.duration = {length}\n"
        children.append(
            f"""\
do
  local child = {constructor}
  if not child then error("Camtasia could not recreate a group child", 0) end
{trim}{resize}  childTrack:addMediaAtTime({relative}, child)
  local placed = timing(child)
  if placed.start ~= {relative} or placed.duration ~= {length} then
    error("Camtasia did not recreate the group child at its relative timing", 0)
  end
end
"""
        )
    return (
        CUT_TIMING
        + insertion_binding(args.track, len(lane_rows(doc, args)))
        + "local originals = {}\n"
        + "".join(originals)
        + f"""\
local item = P:createGroup(Camtasia.TimeRange({start}, {duration}))
if not item then error("Camtasia could not construct the requested Group", 0) end
item:createNewTrack()
local childTrack = item.tracks[1]
"""
        + "".join(children)
        + f"""\
for _, original in ipairs(originals) do original:removeFromTrack() end
track:addMediaAtTime({start}, item)
item:setGroupWidthAndHeight({width}, {height})
local after = timing(item)
if #list(track.mediaVector) ~= before - #originals + 1
    or after.start ~= {start} or after.duration ~= {duration} then
  error("Camtasia did not replace the selected clips with the requested Group", 0)
end
finish({{before = before, after = after}})
"""
    )


def import_timing(doc: dict[str, Any], args: argparse.Namespace) -> tuple[int, int | None]:
    start = structural_ticks(doc, args.at, "--at")
    duration = None if args.duration is None else structural_ticks(doc, args.duration, "--duration")
    if duration == 0:
        raise ValueError("import needs a positive --duration")
    return start, duration


def import_media(doc: dict[str, Any], args: argparse.Namespace) -> str:
    rows = lane_rows(doc, args)
    start, duration = import_timing(doc, args)
    path = args.media.expanduser().resolve()
    if not path.is_file():
        raise ValueError(f"{path}: supply an existing media file")
    if duration is None and path.suffix.lower() in STILL_IMAGE_SUFFIXES:
        raise ValueError("import needs --duration for still images")
    next_start = None
    for row in rows:
        item = row["media"]
        left = project.number(item["start"])
        right = left + project.number(item["duration"])
        if left < start + (duration or 1) and start < right:
            raise ValueError(
                f"import overlaps a clip on track {args.track}; choose a clear interval"
            )
        if left > start:
            next_start = left if next_start is None else min(next_start, left)
    frame_ticks = project.number(doc["editRate"]) / project.number(doc["videoFormatFrameRate"])
    source = lua_string(str(path))
    set_duration = (
        """\
if natural == 1 then error("import needs --duration for still images", 0) end
"""
        if duration is None
        else f"""\
if natural ~= 1 and {duration} > natural then
  error("import duration exceeds the native media duration", 0)
end
item.duration = {duration}
"""
    )
    check_end = ""
    if next_start is not None:
        # The proposed end is always integral even when an existing clip starts on a fractional tick.
        end_limit = next_start.numerator // next_start.denominator
        check_end = f"""\
if {start} + length > {end_limit} then
  error("import overlaps the next clip on the selected lane", 0)
end
"""
    return (
        CUT_TIMING
        + insertion_binding(args.track, len(rows))
        + f"""\
if not P:canLoadSource({source}) then error("Camtasia cannot load the supplied media", 0) end
local item = P:createMedia({source})
if not item then error("Camtasia could not create media from the supplied file", 0) end
local natural = item.duration
{set_duration}local length = item.duration
if length <= 0 or (length * {frame_ticks.denominator}) % {frame_ticks.numerator} ~= 0 then
  error("import duration must be positive and land on a whole project frame", 0)
end
{check_end}track:addMediaAtTime({start}, item)
local after = timing(item)
if #list(track.mediaVector) ~= before + 1 or after.start ~= {start} or after.duration ~= length then
  error("Camtasia did not place the imported media at the requested timing", 0)
end
finish({{before = before, after = after}})
"""
    )


def library_insert(path: Path, doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    track = insertion_lane(doc, args)
    lane = args.track
    seconds = rational(args.at)
    rate = project.number(doc.get("editRate"))
    start = whole_ticks(seconds, rate, "--at")
    require_cut_frame(doc, "Group", seconds, "--at")

    asset = args.asset.expanduser()
    if asset.suffix == ".asset" and asset.is_dir():
        asset = asset.resolve()
        files = sorted(path for path in asset.glob("*.assetproj") if path.is_file())
        if len(files) != 1:
            raise ValueError(f"{asset}: select one internal .assetproj explicitly")
        asset = files[0]
    asset_dir = asset.parent.resolve()
    resolved = asset.resolve()
    if not resolved.is_relative_to(asset_dir):
        raise ValueError(f"{asset}: select a project file inside the staged asset directory")
    asset = resolved
    if asset.suffix != ".assetproj" or not asset.is_file():
        raise ValueError(f"{asset}: select an existing staged .assetproj or .asset directory")
    source, raw = project.load(asset)
    if source.get("version") != "10.0" or source.get("clientName") != "Camtasia":
        raise ValueError(f"{asset}: select a Camtasia format-10 Library asset")
    asset_rate = project.number(source.get("editRate"))
    if asset_rate <= 0 or rate <= 0:
        raise ValueError("use positive project and asset edit rates")
    end = project.asset_timeline_end(source, asset)
    duration = whole_ticks(end / asset_rate, rate, "asset duration")

    planned = {"_type": "Group", "start": start, "duration": duration}
    count = clear_insertion(doc, track, planned, lane, "the Library asset")

    sources = project.source_manifest(source, raw, asset.parent)
    for row in sources["sources"]:
        if row["status"] != "available" or not row["bundled"]:
            raise ValueError(
                f"{asset}: source {row['storedPath']!r} must resolve to a local file "
                "relative to and inside the staged asset directory"
            )
    source_ids = {row["sourceId"] for row in sources["sources"]}
    locations = project.clip_paths(source)
    for pointer, node in project.objects(source["timeline"], "/timeline"):
        if pointer in locations:
            error = project.source_reference_error(pointer, node, source_ids)
            if error:
                raise ValueError(f"{asset}: {error}")

    body = (
        CUT_TIMING
        + insertion_binding(lane, count)
        + f"""\
local group = P:createGroupFromAssetProj({lua_string(str(asset))})
if not group then error("Camtasia could not load the staged Library asset", 0) end
if timing(group).duration ~= {duration} then
  error("Camtasia's Library asset duration differs from its staged timeline", 0)
end
track:addMediaAtTime({start}, group)
local after = timing(group)
if #list(track.mediaVector) ~= before + 1 or after.start ~= {start} or after.duration ~= {duration} then
  error("Camtasia did not insert the Library Group at the requested timing", 0)
end
finish({{before = before, after = after}})
"""
    )
    autosaves = autosave_names()
    fields = edit_with_staged_media(path, body, args, doc, sources["sources"])
    return fields | retire_autosaves(autosaves, Path(fields["candidate"]), fields["editor"])


def autosave_names() -> set[str]:
    """Return the names of the Camtasia autosave snapshots currently present."""
    try:
        return {entry.name for entry in CAMTASIA_AUTOSAVE_DIR.iterdir()}
    except FileNotFoundError:
        return set()
    except OSError as exc:
        raise ValueError(
            f"Cannot list {CAMTASIA_AUTOSAVE_DIR}: {exc}. Check access to the AutoSave directory."
        ) from exc


def snapshot_sources(doc: dict[str, Any], directory: Path) -> list[str]:
    source_bin = doc.get("sourceBin")
    if not isinstance(source_bin, list):
        raise ValueError("expected a sourceBin array")
    sources: list[str] = []
    for entry in source_bin:
        src = entry.get("src") if isinstance(entry, dict) else None
        if not isinstance(src, str) or not src:
            raise ValueError("expected a nonempty sourceBin entry src")
        try:
            # resolve() follows symlinks before applying '..'; lexical normalization would not.
            sources.append(str((directory / src).resolve()))
        except RuntimeError as exc:  # Python 3.11 reports symlink loops as RuntimeError.
            raise ValueError(f"Cannot resolve source {src} from {directory}: {exc}") from exc
    return sorted(sources)


def retire_autosaves(before: set[str], candidate: Path, editor: dict[str, Any]) -> dict[str, Any]:
    """After confirmed save and close, remove new snapshots with the editor PID
    in the filename's PID field and source paths that, resolved from the AutoSave
    directory or from the candidate's directory, equal the candidate's.
    """
    new: list[str] = []
    removed: list[str] = []
    try:
        new = sorted(autosave_names() - before)
        if not new:
            return dict(autosaveRemoved=[], autosaveRetained=[])
        pid = editor.get("pid")
        if type(pid) is not int or pid <= 0:
            raise ValueError("the editor PID is unverified")
        matching_pid = [
            name
            for name in new
            if (match := AUTOSAVE_FILENAME.fullmatch(name)) and match[1] == str(pid)
        ]
        matches: list[Path] = []
        if matching_pid:
            # The save and close are confirmed only once no document remains open.
            if applescript("empty", candidate, editor) is not True:
                raise ValueError("Camtasia did not confirm that all documents are closed")
            saved, _ = project.load(candidate)
            expected = snapshot_sources(saved, candidate.parent)
            for name in matching_pid:
                snapshot = CAMTASIA_AUTOSAVE_DIR / name
                if snapshot.is_symlink() or not snapshot.is_file():
                    raise ValueError(f"Cannot verify ownership of {snapshot}: not a regular file")
                try:
                    doc, _ = project.load(snapshot)
                    # Camtasia writes snapshot sources relative to either the AutoSave
                    # directory or the saved document; accept a match from either base.
                    bases = (CAMTASIA_AUTOSAVE_DIR, candidate.parent)
                    if any(snapshot_sources(doc, base) == expected for base in bases):
                        matches.append(snapshot)
                except (OSError, ValueError, RecursionError) as exc:
                    raise ValueError(f"Cannot verify ownership of {snapshot}: {exc}") from exc
        for snapshot in matches:
            snapshot.unlink()
            removed.append(snapshot.name)
    except (OSError, ValueError) as exc:
        retained = [name for name in new if name not in removed]
        locations = ", ".join(str(CAMTASIA_AUTOSAVE_DIR / name) for name in retained)
        location_detail = (
            f"Retained AutoSave paths: {locations}."
            if locations
            else f"Check {CAMTASIA_AUTOSAVE_DIR} for retained snapshots."
        )
        error = (
            f"AutoSave cleanup failed: {exc}. Preserve the saved candidate at {candidate}. "
            f"{location_detail} Follow the native recovery procedure before reopening the candidate."
        )
        return dict(
            ok=False,
            error=error,
            autosaveRemoved=removed,
            autosaveRetained=retained,
            autosaveError=error,
        )
    return dict(
        autosaveRemoved=removed, autosaveRetained=[name for name in new if name not in removed]
    )


def library_media_copies(
    candidate: Path, rows: list[dict[str, Any]], target_sources: set[Path]
) -> dict[Path, tuple[Path, Path]]:
    """Plan missing media using the stored paths and preflight every destination."""
    root = candidate.parent
    copies: dict[Path, tuple[Path, Path]] = {}
    for row in rows:
        relative = Path(os.path.normpath(row["storedPath"]))
        target = root / relative
        destination = target.resolve()
        if ".." in relative.parts or destination == root or not destination.is_relative_to(root):
            raise ValueError(f"{target}: choose a media path inside the target bundle")
        if destination == candidate or candidate in destination.parents:
            raise ValueError(f"{target}: choose a candidate path separate from asset media")
        source = Path(row["resolvedPath"])
        if destination.exists():
            expected = {key: row[key] for key in ("sizeBytes", "sha256")}
            if not destination.is_file() or project.source_file_digest(destination) != expected:
                raise ValueError(
                    f"Library media conflicts with {target}; use a bundle with matching "
                    "bytes or a free media path"
                )
            continue
        if destination in target_sources:
            raise ValueError(
                f"Library media conflicts with {target}; restore the target project's "
                "referenced media before inserting"
            )
        if target.is_symlink() or any(
            parent.exists() and not parent.is_dir() for parent in destination.parents
        ):
            raise ValueError(f"Library media cannot use {target}; free the media path")
        if destination in copies and source != copies[destination][0]:
            raise ValueError(f"Multiple Library sources map to {target}; use distinct media paths")
        copies[destination] = (source, relative)
    for destination in copies:
        if destination in candidate.parents or any(
            parent in copies for parent in destination.parents
        ):
            raise ValueError(f"Library media file conflicts with directory {destination}")
    return copies


def edit_with_staged_media(
    source: Path,
    body: str,
    args: argparse.Namespace,
    doc: dict[str, Any],
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    source = source.resolve()
    candidate = candidate_path(source, args.output)
    require_valid_project(doc, source.parent)
    target_sources = {
        (source.parent / stored).resolve()
        for stored in (entry["src"] for entry in doc.get("sourceBin", []))
        if "://" not in stored and not PureWindowsPath(stored).is_absolute()
    }
    copies = library_media_copies(candidate, rows, target_sources)
    removed: list[str] = []
    cleanup_errors: list[str] = []

    def remove(path: Path, *, directory: bool = False) -> None:
        try:
            if directory:
                path.rmdir()
            else:
                path.unlink()
        except FileNotFoundError:
            pass  # Already absent.
        except OSError as exc:
            cleanup_errors.append(f"{path}: {exc}")
        else:
            if not directory:
                removed.append(str(path.relative_to(candidate.parent)))

    try:
        with ExitStack() as rollback:
            for destination, (media, _) in copies.items():
                for parent in reversed(destination.parents):
                    if not parent.is_dir():
                        parent.mkdir()
                        rollback.callback(remove, parent, directory=True)
                with media.open("rb") as input_stream, destination.open("xb") as output_stream:
                    rollback.callback(remove, destination)
                    shutil.copyfileobj(input_stream, output_stream)
            candidate = new_candidate(source, candidate)
            try:
                fields = edit_candidate(candidate, body, args, doc)
            finally:
                if candidate.exists():
                    rollback.pop_all()
            fields["stagedFiles"] = [str(relative) for _, relative in copies.values()]
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        if removed or cleanup_errors:
            detail = f" Removed staged files: {', '.join(removed)}." if removed else ""
            if cleanup_errors:
                detail += " Inspect incomplete staging cleanup: " + "; ".join(cleanup_errors)
            raise ValueError(f"{exc}{detail}") from exc
        raise
    return fields


def require_container_edges(clip: dict[str, Any], start: int, end: int, label: str) -> None:
    if clip["type"] not in ("Group", "StitchedMedia"):
        return
    media = clip["media"]
    clip_start = project.number(media["start"])
    clip_end = clip_start + project.number(media["duration"])
    if clip_start < start < clip_end or clip_start < end < clip_end:
        raise ValueError(
            f"{label} edge falls inside {clip['type']} clip {clip['id']}; "
            "move the edge to or outside the container boundary"
        )


def ripple(doc: dict[str, Any], args: argparse.Namespace) -> str:
    edit_rate = project.number(doc.get("editRate"))
    start_seconds = rational(args.start)
    duration_seconds = rational(args.duration)
    start = whole_ticks(start_seconds, edit_rate, "--start")
    duration = whole_ticks(duration_seconds, edit_rate, "--duration")
    if duration == 0:
        raise ValueError("ripple needs a positive --duration")
    tracks = single_scene_lanes(doc, "ripple")
    lane = args.track
    if lane is not None and not 1 <= lane <= len(tracks):
        raise ValueError("--track must identify an existing scene-0 lane (1-based)")
    clips = top_clips(doc)
    scoped_clips = [c for c in clips if lane is None or c["lane"] == lane]
    audio_only = bool(scoped_clips) and all(c["type"] == "AMFile" for c in scoped_clips)
    media_type = "AMFile" if audio_only else None
    require_cut_frame(doc, media_type, start_seconds, "--start")
    require_cut_frame(doc, media_type, start_seconds + duration_seconds, "range end")
    end = start + duration
    timeline_end = max(
        (
            project.number(c["media"]["start"]) + project.number(c["media"]["duration"])
            for c in clips
        ),
        default=0,
    )
    if end > timeline_end:
        raise ValueError("ripple range exceeds the timeline; choose a range within the project")
    for clip in scoped_clips:
        require_container_edges(clip, start, end, "ripple range")

    method = "rippleDeleteAndStitch" if args.stitch else "rippleDelete"
    target = "P" if lane is None else "track"
    binding = (
        ""
        if lane is None
        else f"local track = P.tracks[{lane}]\n"
        f"if not track then error('Camtasia sees no lane {lane}; reopen the source to check lanes', 0) end\n"
    )
    scope = "P.tracks" if lane is None else f"{{[{lane}] = P.tracks[{lane}]}}"
    iteration = "ipairs" if lane is None else "pairs"
    return (
        CUT_TIMING
        + binding
        + f"""\
local function timings()
  local rows = {{}}
  for lane, track in {iteration}({scope}) do
    for position, m in ipairs(track.mediaVector) do
      local row = timing(m)
      if row.start + row.duration >= {start} then
        row.lane = lane
        row.position = position
        rows[#rows + 1] = row
      end
    end
  end
  return rows
end
local before = timings()
{target}:{method}({start}, {duration})
finish({{before = before, after = timings()}})
"""
    )


def hold(doc: dict[str, Any], args: argparse.Namespace) -> str:
    tracks = single_scene_lanes(doc, "hold")
    if not 1 <= args.track <= len(tracks):
        raise ValueError("--track must identify an existing scene-0 lane (1-based)")
    if not args.track < args.hold_track <= len(tracks):
        raise ValueError("--hold-track must identify an existing higher scene-0 lane")
    rate = project.number(doc.get("editRate"))
    at, length = rational(args.at), rational(args.duration)
    start = whole_ticks(at, rate, "--at")
    duration = whole_ticks(length, rate, "--duration")
    if not duration:
        raise ValueError("--duration must be positive")
    require_cut_frame(doc, "VMFile", at, "--at")
    require_cut_frame(doc, "VMFile", length, "--duration")

    matches = []
    try:
        for row in top_clips(doc):
            media = row["media"]
            left = project.number(media["start"])
            right = left + project.number(media["duration"])
            if row["lane"] == args.track and left <= start < right:
                matches.append(row)
            if row["lane"] == args.hold_track and left < start + duration and start < right:
                raise ValueError("the hold would overlap a clip on --hold-track")
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError(
            "a top-level clip lacks numeric start or duration; "
            "run project.py validate and repair the project JSON"
        ) from exc
    if len(matches) != 1:
        raise ValueError("--at must identify exactly one top-level clip on --track")
    row = matches[0]
    media = row["media"]
    video = media.get("video") if row["type"] == "UnifiedMedia" else media
    kind = video.get("_type") if isinstance(video, dict) else None
    if (row["type"], kind) not in {
        ("VMFile", "VMFile"),
        ("UnifiedMedia", "VMFile"),
        ("UnifiedMedia", "ScreenVMFile"),
        ("ScreenVMFile", "ScreenVMFile"),
    }:
        raise ValueError(
            "hold needs a top-level VMFile, ScreenVMFile or UnifiedMedia clip; "
            "Group, StitchedMedia and other containers are unsupported"
        )
    relative = start - project.number(media["start"])
    if relative.denominator != 1:
        raise ValueError("the clip-relative frame must land on a whole project tick")
    try:
        media_start = project.number(media.get("mediaStart"))
    except ValueError as exc:
        raise ValueError(
            "The selected clip needs a numeric or rational mediaStart. "
            "Repair its source in-point or select another clip."
        ) from exc
    # Camtasia applies mediaStart itself. Adding it to the Lua argument would
    # shift a trimmed clip's held frame twice.
    source_time = media_start + relative / project.number(media["scalar"])
    return (
        CUT_TIMING
        + clip_binding(row)
        + f"""\
local track = P.tracks[{args.hold_track}]
if not track or track.isMagnetic or track.isLocked or track:isHidden() then
  error("--hold-track must be a visible, unlocked, nonmagnetic lane", 0)
end
for _, other in ipairs(track.mediaVector) do
  local r = other.timeRange
  if r.start < {start + duration} and {start} < r.start + r.duration then
    error("the hold would overlap a clip on --hold-track", 0)
  end
end
local held = m:createExtendedFrame({relative}, {duration})
if not held then error("Camtasia did not create a hold from this clip", 0) end
track:addMediaAtTime({start}, held)
local placed = timing(held)
if placed.start ~= {start} or placed.duration ~= {duration} then
  error("Camtasia did not place the hold at the requested timing", 0)
end
finish({{start = placed.start, duration = placed.duration,
  mediaStart = {lua_string(str(source_time))}}})
"""
    )


def smartfocus(doc: dict[str, Any], args: argparse.Namespace) -> str:
    row = timing_target(doc, args.clip_id)
    if row["type"] != "ScreenVMFile":
        raise ValueError("smartfocus needs a top-level screen recording (ScreenVMFile)")
    duration = rational(args.duration)
    if duration <= 0:
        raise ValueError("--duration must be positive")
    # Camtasia.applySmartFocus(media, seconds) adds one zoom interval of that length,
    # ending at the focus point it finds in the recording's cursor data.
    return clip_binding(row) + (
        f"if not Camtasia.applySmartFocus(m, {lua_ratio(duration, '--duration')}) then\n"
        "  error('Camtasia found no SmartFocus target in this recording', 0)\n"
        "end\n"
        "finish({applied = true})\n"
    )


def scale_keyframes(clip: dict[str, Any]) -> list[Any]:
    scale = clip.get("parameters", {}).get("scale0")
    frames = scale.get("keyframes") if isinstance(scale, dict) else None
    return frames if isinstance(frames, list) else []


def saved_focus(
    before: dict[str, Any], saved: dict[str, Any], clip_id: int, candidate: Path
) -> list[dict[str, Any]]:
    """Find the recording by its pre-save slot (IDs can change on save) and require new zoom."""
    original = timing_target(before, clip_id)
    slot = {key: original["media"][key] for key in ("start", "duration")}
    matches = [
        c["media"]
        for c in top_clips(saved)
        if (c["lane"], c["position"], c["type"])
        == (original["lane"], original["position"], "ScreenVMFile")
        and all(c["media"].get(key) == value for key, value in slot.items())
    ]
    frames = scale_keyframes(matches[0]) if len(matches) == 1 else []
    if not frames or frames == scale_keyframes(original["media"]):
        raise ValueError(f"Preserve {candidate}. The saved recording gained no SmartFocus zoom.")
    return [{key: frame.get(key) for key in ("time", "duration", "value")} for frame in frames]


def audio_split_target(doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    tracks = single_scene_lanes(doc, "audio-split")
    if not 1 <= args.track <= len(tracks):
        raise ValueError("--track must identify an existing scene-0 lane (1-based)")
    ticks = whole_ticks(rational(args.at), project.number(doc.get("editRate")), "--at")
    matches = []
    for row in top_clips(doc):
        if row["lane"] == args.track:
            start = project.number(row["media"].get("start"))
            end = start + project.number(row["media"].get("duration"))
            if start <= ticks < end:
                matches.append(row)
    if len(matches) != 1:
        raise ValueError("--at must identify exactly one top-level clip on the selected lane")
    row = matches[0]
    media = row["media"]
    if row["type"] != "UnifiedMedia" or any(
        not isinstance(media.get(key), dict) or media[key].get("_type") != kind
        for key, kind in (("video", "VMFile"), ("audio", "AMFile"))
    ):
        raise ValueError("select a top-level linked A/V file clip on the scene-0 lane")
    return row


def audio_split(doc: dict[str, Any], args: argparse.Namespace) -> str:
    row = audio_split_target(doc, args)
    action = "P:separateAudioVideo(m)" if args.mode == "separate" else "m:removeAudio()"
    return (
        CUT_TIMING
        + clip_binding(row)
        + f"""\
if not m:hasAudio() then error("Camtasia sees no audio on the selected linked clip", 0) end
local before = timing(m)
before.lane = {row["lane"]}
before.position = {row["position"]}
{action}
local after = {{}}
for lane, track in ipairs(P.tracks) do
  for position, current in ipairs(track.mediaVector) do
    local row = timing(current)
    if row.start == before.start and row.duration == before.duration then
      row.lane = lane
      row.position = position
      row.hasAudio = current:hasAudio()
      after[#after + 1] = row
    end
  end
end
finish({{before = before, after = after}})
"""
    )


def audio_split_saved(
    before: dict[str, Any],
    saved: dict[str, Any],
    result: Any,
    candidate: Path,
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    """Match the saved file streams to the selected linked clip and live timing."""
    target = audio_split_target(before, args)
    media = target["media"]
    timing = {key: project.number(media.get(key)) for key in ("start", "duration", "mediaStart")}
    old_sources = project.clip_sources(before, candidate.parent)
    new_sources = project.clip_sources(saved, candidate.parent)
    old_counts = Counter(key for _, key, _ in old_sources.values())
    new_counts = Counter(key for _, key, _ in new_sources.values())
    old_clips, new_clips = top_clips(before), top_clips(saved)
    observed = result.get("after") if isinstance(result, dict) else None
    saved_rows = []

    def same_timing(clip: dict[str, Any]) -> bool:
        return all(project.number(clip.get(key)) == value for key, value in timing.items())

    def same_stream(
        clip: dict[str, Any], stream: str, sources: dict[int, project.ClipSource]
    ) -> bool:
        original = media[stream]
        source = old_sources.get(original["src"])
        source_id = clip.get("src")
        return (
            clip.get("trackNumber", 0) == original.get("trackNumber", 0)
            and source is not None
            and type(source_id) is int
            and project.same_clip_source(
                source, sources.get(source_id), old_counts, new_counts, str(candidate)
            )
        )

    def linked_count(clips: list[dict[str, Any]], sources: dict[int, project.ClipSource]) -> int:
        return sum(
            row["type"] == "UnifiedMedia"
            and same_timing(row["media"])
            and all(same_stream(row["media"][key], key, sources) for key in ("video", "audio"))
            for row in clips
        )

    if linked_count(new_clips, new_sources) != linked_count(old_clips, old_sources) - 1:
        raise ValueError(f"Preserve {candidate}. The selected linked A/V entry was not replaced.")

    for stream, kind in (("video", "VMFile"), ("audio", "AMFile")):
        prior, matches_saved = (
            [
                row
                for row in clips
                if row["type"] == kind
                and same_timing(row["media"])
                and same_stream(row["media"], stream, sources)
            ]
            for clips, sources in ((old_clips, old_sources), (new_clips, new_sources))
        )
        expected = stream == "video" or args.mode == "separate"
        if len(matches_saved) != len(prior) + int(expected):
            raise ValueError(
                f"Preserve {candidate}. Saved {kind} count, timing or source differs from "
                "the expected audio split result."
            )
        if not expected:
            continue
        if stream == "video":
            # Separation inserts the audio lane above the selected lane, so the
            # replacement video keeps the original lane index and clip position.
            matches_saved = [
                row
                for row in matches_saved
                if (row["lane"], row["position"]) == (target["lane"], target["position"])
            ]
            if not matches_saved:
                raise ValueError(
                    f"Preserve {candidate}. The selected linked A/V entry was not replaced "
                    f"at lane {target['lane']}, position {target['position']}."
                )
        if len(matches_saved) != 1:
            raise ValueError(
                f"Preserve {candidate}. Cannot identify the new {kind} among identical saved takes."
            )
        row = matches_saved[0]
        live = dict(
            lane=row["lane"],
            position=row["position"],
            start=int(timing["start"]),
            duration=int(timing["duration"]),
            hasAudio=stream == "audio",
        )
        if not isinstance(observed, list) or live not in observed:
            raise ValueError(
                f"Preserve {candidate}. Saved {kind} timing differs from Lua readback."
            )
        saved_rows.append(
            dict(
                lane=row["lane"],
                position=row["position"],
                type=kind,
                start=row["media"]["start"],
                duration=row["media"]["duration"],
                mediaStart=row["media"]["mediaStart"],
                source=new_sources[row["media"]["src"]][0],
            )
        )

    if len(saved_rows) == 2 and saved_rows[0]["lane"] == saved_rows[1]["lane"]:
        raise ValueError(f"Preserve {candidate}. Camtasia saved both streams on the same lane.")
    return saved_rows


def audio_range_clips(doc: dict[str, Any], lane: int, start: int, end: int) -> list[dict[str, Any]]:
    clips = []
    for row in top_clips(doc):
        if row["lane"] != lane:
            continue
        require_container_edges(row, start, end, "audio-range")
        media = row["media"]
        clip_start = project.number(media["start"])
        clip_end = clip_start + project.number(media["duration"])
        if clip_start >= end or clip_end <= start:
            continue
        audio = media.get("audio") if row["type"] == "UnifiedMedia" else media
        if isinstance(audio, dict) and audio.get("_type") == "AMFile":
            clips.append(dict(row, audio=audio, start=clip_start, end=clip_end))
    return clips


def audio_covers(clips: list[dict[str, Any]], start: int, end: int) -> bool:
    covered = Fraction(start)
    for row in clips:
        if row["start"] > covered:
            break
        covered = max(covered, row["end"])
    return covered >= end


def audio_range(doc: dict[str, Any], args: argparse.Namespace) -> str:
    tracks = single_scene_lanes(doc, "audio-range")
    lane = args.track
    if not 1 <= lane <= len(tracks):
        raise ValueError("--track must identify an existing scene-0 lane (1-based)")
    rate = project.number(doc.get("editRate"))
    start = whole_ticks(rational(args.start), rate, "--start")
    duration = whole_ticks(rational(args.duration), rate, "--duration")
    ramp = whole_ticks(rational(args.ramp), rate, "--ramp")
    if not duration:
        raise ValueError("audio-range needs a positive --duration")
    if not ramp:
        raise ValueError("audio-range needs a positive --ramp")
    interval = f"Camtasia.TimeRange({start}, {duration})"
    if args.mode == "volume":
        if args.volume is None:
            raise ValueError("pass --volume with --mode volume")
        volume = project.number(args.volume)
        if not 0 <= volume <= 1:
            raise ValueError("--volume must be between 0 and 1 inclusive")
        lua_volume = lua_ratio(volume, "--volume")
        action = f"setVolumeInRange({interval}, {lua_volume}, {ramp})"
    else:
        if args.volume is not None:
            raise ValueError("--volume requires --mode volume")
        method = "silenceRange" if args.mode == "silence" else "restoreAudioRange"
        action = f"{method}({interval}, {ramp})"

    end = start + duration
    clips = audio_range_clips(doc, lane, start, end)
    if not clips:
        raise ValueError("choose a range over top-level audio on the selected scene-0 lane")
    if not audio_covers(clips, start, end):
        raise ValueError("choose a range fully covered by top-level audio on the selected lane")
    ramp_start, ramp_end = start - ramp, end + ramp
    ramp_clips = audio_range_clips(doc, lane, ramp_start, ramp_end)
    if not audio_covers(ramp_clips, ramp_start, ramp_end):
        raise ValueError(
            "choose a range and --ramp fully covered by continuous top-level audio "
            "on the selected lane"
        )

    bindings = "".join(
        f"  rows[#rows + 1] = timing(clip({lane}, {row['position']}, "
        f"{row['start']}, {row['end'] - row['start']}))\n"
        for row in ramp_clips
    )
    return (
        CUT_TIMING
        + f"""\
local function timings()
  local rows = {{}}
{bindings}  return rows
end
local before = timings()
local track = P.tracks[{lane}]
track:{action}
finish({{before = before, after = timings()}})
"""
    )


READBACK = """
local rows = {}
for lane, track in ipairs(P.tracks) do
  for position, m in ipairs(track.mediaVector) do
    local r = m.timeRange
    local row = {lane = lane, position = position, start = r.start, duration = r.duration,
      effects = m.getNumberOfEffects}
    local ok, visual = pcall(function() return m:isVisualMedia() end)
    if ok and visual then
      row.visualAnimations = m.getNumberOfVisualAnimations
      row.geometry = {}
      for _, name in ipairs(NAMES) do
        local got, value = pcall(function() return m[name]:valueAtTime(r.start) end)
        if got then row.geometry[name] = value end
      end
    end
    rows[#rows + 1] = row
  end
end
finish(rows)
""".replace("NAMES", "{" + ", ".join(lua_string(n) for n in GEOMETRY.values()) + "}")

INVENTORY = """
local function limits(pd)
  local out = {}
  for _, kind in ipairs({"doubleLimits", "integerLimits", "rationalLimits"}) do
    local ok, l = pcall(function() return pd[kind] end)
    if ok and l then
      local got, range = pcall(function() return {min = l.min, max = l.max} end)
      if got and range.min ~= nil then out = range end
    end
  end
  return out
end
local function effects(names)
  local out = {}
  for _, name in ipairs(names) do
    local params = {}
    local ok, def = pcall(function() return Camtasia.effectLibrary:effectDefWithName(name) end)
    if ok and def then
      for _, pd in ipairs(def.paramDefs) do
        local item = {name = pd.name, type = pd.type}
        if pd.hasLimits then
          local l = limits(pd)
          if next(l) then item.limits = l end
        end
        local d, value = pcall(function()
          if pd.type == "double" then return pd.defaultDoubleValue end
          if pd.type == "int" or pd.type == "integer" then return pd.defaultIntegerValue end
          return nil
        end)
        if d then item.default = value end
        params[#params + 1] = item
      end
    end
    out[#out + 1] = {name = name, parameters = params}
  end
  return out
end
local transitions = {}
for _, category in ipairs(Camtasia.transitionLibrary.categories) do
  transitions[category] = list(Camtasia.transitionLibrary:transitionNamesForCategory(category))
end
finish({
  visualEffects = effects(Camtasia.effectLibrary.visualEffectNames),
  audioEffects = list(Camtasia.effectLibrary.audioEffectNames),
  behaviors = list(Camtasia.behaviorLibrary.behaviorNames),
  transitions = transitions,
  cannedAnimations = list(Camtasia.animationLibrary.names),
  captionStyles = list(Camtasia.speech.getDynamicCaptionStyles()),
})
"""


def verify_structure(
    before: dict[str, Any],
    saved: dict[str, Any],
    result: Any,
    candidate: Path,
    args: argparse.Namespace,
) -> dict[str, Any]:
    try:
        return saved_structure(before, saved, result, candidate.parent, args)
    except ValueError as exc:
        raise ValueError(
            f"Preserve {candidate}. Saved {args.command} verification failed: {exc}"
        ) from exc


def saved_structure(
    before: dict[str, Any],
    saved: dict[str, Any],
    result: Any,
    root: Path,
    args: argparse.Namespace,
) -> dict[str, Any]:
    selected: list[dict[str, Any]] = []
    if args.command == "stitch":
        selected = [row["media"] for row in stitch_selection(before, args)]
        start = clip_ticks(selected[0], "start")
        duration = sum(clip_ticks(item, "duration") for item in selected)
        kinds = ("StitchedMedia",)
    elif args.command == "group":
        selected = [row["media"] for row in group_selection(before, args)]
        start, duration = group_window(before, args)
        kinds = ("Group",)
    else:
        start, duration = import_timing(before, args)
        kinds = ("VMFile", "IMFile", "AMFile", "UnifiedMedia", "ScreenVMFile")
    after = result.get("after") if isinstance(result, dict) else None
    if not isinstance(after, dict) or after.get("start") != start:
        raise ValueError("the live start differs from the requested start")
    length = clip_ticks(after, "duration")
    if length == 0 or (duration is not None and length != duration):
        raise ValueError("the live duration differs from the expected duration")
    if args.command != "stitch":
        rate = project.number(before["editRate"])
        require_cut_frame(before, None, Fraction(length) / rate, "saved duration")
    rows = lane_rows(saved, args)
    matches = [
        row["media"]
        for row in rows
        if project.number(row["media"]["start"]) == start
        and project.number(row["media"]["duration"]) == length
        and row["type"] in kinds
    ]
    if len(matches) != 1:
        raise ValueError("expected one saved entry with the requested type and timing")
    entry = matches[0]

    # Remove the expected edit from each view and compare every other top-level clip.
    def unchanged(doc: dict[str, Any], omit: list[dict[str, Any]]) -> dict[str, Any]:
        tracks = [
            track | {"medias": [clip for clip in track.get("medias", []) if clip not in omit]}
            if lane == args.track
            else track
            for lane, track in enumerate(lanes(doc), 1)
        ]
        return doc | {"timeline": {"sceneTrack": {"scenes": [{"csml": {"tracks": tracks}}]}}}

    if len(lanes(before)) != len(lanes(saved)) or next(
        project.clip_differences(
            unchanged(before, selected), unchanged(saved, [entry]), root, root
        ),
        None,
    ):
        raise ValueError("other timeline clips changed during the edit")

    report = {"type": entry["_type"], "start": start, "duration": length}
    new_sources = project.clip_sources(saved, root)
    if args.command == "import":
        streams = (entry["video"], entry["audio"]) if entry["_type"] == "UnifiedMedia" else (entry,)
        path = args.media.expanduser().resolve()
        for stream in streams:
            source = new_sources.get(stream.get("src"))
            if source is None or local_source(root, source[0]) != path:
                raise ValueError("the saved entry does not reference the requested file")
        if entry["_type"] == "IMFile" and args.duration is None:
            raise ValueError("import needs --duration for still images")
        report["source"] = str(path)
        return report

    if args.command == "group":
        tracks = entry.get("tracks", [])
        if (
            len(tracks) != 1
            or not isinstance(tracks[0], dict)
            or clip_ticks(entry, "mediaStart") != 0
        ):
            raise ValueError("expected one saved Group lane and a zero Group in-point")
        children = tracks[0].get("medias", [])
        attributes = entry.get("attributes", {})
        width, height = group_size(before, args)
        if not isinstance(attributes, dict) or (
            attributes.get("widthAttr"),
            attributes.get("heightAttr"),
        ) != (width, height):
            raise ValueError("the saved Group has different dimensions")
        report.update(width=width, height=height)
    else:
        children = entry.get("medias", [])
        report["mediaStart"] = clip_ticks(entry, "mediaStart")

    if (
        not isinstance(children, list)
        or len(children) != len(selected)
        or project.number(entry.get("scalar")) != 1
    ):
        raise ValueError("the saved container has a different child count or playback speed")
    old_sources = project.clip_sources(before, root)
    report["children"] = []
    for original, child in zip(selected, children, strict=True):
        relative = clip_ticks(original, "start") - start
        child_start = clip_ticks(child, "start")
        child_duration = clip_ticks(child, "duration")
        offset = clip_ticks(child, "mediaStart")
        expected = project.clip_signature(original | {"start": relative}, "original", old_sources)
        effective = (
            min(child_duration, length - child_start)
            if args.command == "stitch"
            else child_duration
        )
        actual = project.clip_signature(child | {"duration": effective}, "saved child", new_sources)
        old_source = expected["identity"]["sources"].pop("clip")
        new_source = actual["identity"]["sources"].pop("clip")
        if (
            expected != actual
            or old_source is None
            or new_source is None
            or local_source(root, old_source[0]) != local_source(root, new_source[0])
            or offset != clip_ticks(original, "mediaStart")
            or child.get("trackNumber", 0) != original.get("trackNumber", 0)
            or project.number(child.get("scalar")) != 1
        ):
            raise ValueError("a saved child differs in source, timing, playback or geometry")
        if args.command == "group":
            plain_group_child(child)
            if clip_ticks(child, "mediaDuration") != clip_ticks(
                original, "mediaDuration"
            ) or child.get("attributes", {}) != original.get("attributes", {}):
                raise ValueError("the saved Group child differs in source duration or attributes")
        row = dict(
            type=child["_type"], start=child_start, duration=child_duration, mediaStart=offset
        )
        if effective != child_duration:
            row["effectiveDuration"] = effective
        report["children"].append(row)
    return report


def edit(
    path: Path, body: str, args: argparse.Namespace, before: dict[str, Any] | None = None
) -> dict[str, Any]:
    return edit_candidate(new_candidate(path, args.output), body, args, before)


def edit_candidate(
    candidate: Path, body: str, args: argparse.Namespace, before: dict[str, Any] | None
) -> dict[str, Any]:
    try:
        result, editor = session(candidate, body, True, args.editor_app, args.timeout)
    except PreflightError:
        candidate.unlink(missing_ok=True)
        raise
    # Camtasia has saved and closed: any later failure leaves its AutoSave snapshot for recovery.
    try:
        return saved_candidate(candidate, args, before, result, editor)
    except ValueError as exc:
        raise ValueError(f"{exc} {SAVED_FAILURE_PROCEDURE}") from exc


SAVED_FAILURE_PROCEDURE = (
    "Do not retry or write again from unknown state. Follow the failure procedure in the "
    "'Serialized native work and stability' section of references/native-verification.md, "
    "then restage from the original project."
)


def saved_candidate(
    candidate: Path,
    args: argparse.Namespace,
    before: dict[str, Any] | None,
    result: Any,
    editor: dict[str, Any],
) -> dict[str, Any]:
    try:
        saved, raw = project.load(candidate)
        validation = project.validate(saved, candidate.parent)
    except (OSError, ValueError) as exc:
        raise ValueError(
            f"Camtasia saved a candidate that cannot be loaded or validated: {exc}. "
            f"Preserve {candidate}."
        ) from exc
    if not validation["ok"]:
        raise ValueError(
            f"Preserve {candidate}. Camtasia saved a candidate that fails validation: "
            + "; ".join(validation["errors"][:3])
        )
    fields: dict[str, Any] = dict(
        candidate=str(candidate),
        candidateSha256=project.digest(raw),
        editor=editor,
        result=result,
        validation=validation,
        renderVerified=False,
        next="Read clip IDs again from the candidate, render it and inspect the change.",
    )
    if before is not None:
        try:
            changes = list(
                project.clip_differences(before, saved, candidate.parent, candidate.parent)
            )
        except (ValueError, KeyError, TypeError) as exc:
            fields["diffIgnoreIds"] = {"error": str(exc)}
        else:
            limit = project.DEFAULT_DIFF_LIMIT
            fields["diffIgnoreIds"] = dict(
                count=len(changes), changes=changes[:limit], truncated=len(changes) > limit
            )
    if args.command in STRUCTURAL_OPS:
        assert before is not None
        fields["savedEntry"] = verify_structure(before, saved, result, candidate, args)
    if args.command == "place":
        assert before is not None
        planned = placement_timing(before, args)
        kind = PLACE_TYPES[args.kind]
        clips = [c["media"] for c in top_clips(saved) if c["lane"] == args.track]
        matches = [
            m
            for m in clips
            if m["_type"] == kind and all(project.number(m[k]) == v for k, v in planned.items())
        ]
        if (
            not isinstance(result, dict)
            or result.get("after") != planned
            or len(clips) != len(insertion_lane(before, args).get("medias", [])) + 1
            or len(matches) != 1
            or (kind == "Group" and any(t.get("medias") for t in matches[0]["tracks"]))
            or (kind == "PlaceholderMedia" and placeholder_size(matches[0], saved) is None)
        ):
            raise ValueError(
                f"Preserve {candidate}. Saved placement does not match the requested type, "
                "timing, native placeholder shape or empty Group contents."
            )
        fields["savedEntry"] = {"type": kind, **planned}
        if kind == "PlaceholderMedia" and (size := placeholder_size(matches[0], saved)) is not None:
            fields["savedEntry"].update(width=size[0], height=size[1])
    if args.command == "library-insert":
        after = result.get("after") if isinstance(result, dict) else None
        clips = [c for c in top_clips(saved) if c["lane"] == args.track]
        if (
            not isinstance(after, dict)
            or len(clips) - 1 != result.get("before")
            or not any(
                c["type"] == "Group"
                and c["media"]["start"] == after.get("start")
                and c["media"]["duration"] == after.get("duration")
                for c in clips
            )
        ):
            raise ValueError(
                f"Preserve {candidate}. The saved Library Group timing does not match Lua readback."
            )
    if args.command == "smartfocus":
        assert before is not None
        fields["savedFocus"] = saved_focus(before, saved, args.clip_id, candidate)
    if args.command == "hold":
        timing_keys = ("start", "duration", "mediaStart")
        expected_hold = (
            {key: project.number(result[key]) for key in timing_keys}
            if isinstance(result, dict) and all(key in result for key in timing_keys)
            else {}
        )
        holds = [
            {
                "type": row["type"],
                **{key: row["media"][key] for key in timing_keys},
            }
            for row in top_clips(saved)
            if row["lane"] == args.hold_track
            and row["type"] in ("IMFile", "ScreenIMFile")
            and {key: project.number(row["media"][key]) for key in timing_keys} == expected_hold
        ]
        if len(holds) != 1:
            raise ValueError(
                f"Preserve {candidate}. The saved hold does not match the requested hold timing."
            )
        fields["savedHold"] = holds[0]
        source_time = expected_hold["mediaStart"]
        if source_time.denominator == 1:
            fields["result"] = dict(result, mediaStart=int(source_time))
    if args.command == "audio-range":
        rate = project.number(saved.get("editRate"))
        start = whole_ticks(rational(args.start), rate, "--start")
        duration = whole_ticks(rational(args.duration), rate, "--duration")
        ramp = whole_ticks(rational(args.ramp), rate, "--ramp")
        keyframes = []
        for row in audio_range_clips(saved, args.track, start - ramp, start + duration + ramp):
            volume = row["audio"].get("parameters", {}).get("volume")
            frames = volume.get("keyframes", []) if isinstance(volume, dict) else []
            keyframes.append(
                dict(
                    lane=row["lane"],
                    position=row["position"],
                    clipId=row["id"],
                    keyframes=[dict(time=frame["time"], value=frame["value"]) for frame in frames],
                )
            )
        fields["volumeKeyframes"] = keyframes
    if args.command == "audio-split" and before is not None:
        fields["savedStreams"] = audio_split_saved(before, saved, result, candidate, args)
    return fields


def readback(path: Path, doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    observed, editor = session(path, READBACK, False, args.editor_app, args.timeout)
    mismatches = compare(expected(doc), observed)
    return dict(editor=editor, clips=len(observed), mismatches=mismatches, ok=not mismatches)


def inventory(path: Path, _doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    result, editor = session(path, INVENTORY, False, args.editor_app, args.timeout)
    return dict(editor=editor, inventory=result)


def frame(path: Path, doc: dict[str, Any], args: argparse.Namespace) -> dict[str, Any]:
    output = Path(args.output).resolve()
    if output.exists() or output.suffix.lower() != ".png":
        raise ValueError("choose a new .png output path")
    ticks = whole_ticks(rational(args.time), int(doc["editRate"]), "--time")
    size = ""
    if (args.width is None) != (args.height is None):
        raise ValueError("pass both --width and --height, or neither")
    if args.width is not None:
        if args.width <= 0 or args.height <= 0:
            raise ValueError("--width and --height must be positive")
        size = f", {args.width}, {args.height}"
    with tempfile.TemporaryDirectory(prefix=".frame-", dir=output.parent) as directory:
        partial = Path(directory) / output.name
        body = (
            f"finish({{written = Camtasia.outputSingleFrame({ticks}, "
            f"{lua_string(str(partial))}{size})}})\n"
        )
        result, editor = session(path, body, False, args.editor_app, args.timeout)
        if not partial.is_file() or partial.stat().st_size == 0:
            raise ValueError(
                "Camtasia wrote no frame; verify that the requested time is in the project timeline"
            )
        os.link(partial, output)
    return dict(editor=editor, output=str(output), ticks=ticks, result=result)


CUT_OPS = {"split": split, "trim": trim, "stretch": stretch, "ripple": ripple}
STRUCTURAL_OPS = {"stitch": stitch, "group": group, "import": import_media}
EDIT_OPS = {
    **STRUCTURAL_OPS,
    "effect": partial(add_effect, "effect"),
    "behavior": partial(add_effect, "behavior"),
    "transition": transition,
    "captions": captions,
    "audio-range": audio_range,
    "audio-split": audio_split,
    "place": place,
    "hold": hold,
    "smartfocus": smartfocus,
    **CUT_OPS,
}
READ_OPS = {"readback": readback, "inventory": inventory, "frame": frame}


def run(args: argparse.Namespace) -> dict[str, Any]:
    if args.command == "donor":
        return donor(args)
    path = Path(args.project)
    target = project.project_file(path)
    doc, raw = project.load(target)
    if not project.is_native_format10(doc):
        raise ValueError(
            f"unsupported project for native Lua. {native_roundtrip.SUPPORTED_PROJECT}"
        )
    name = args.command
    if name == "construct":
        name = next((op for op in ("effect", "behavior") if getattr(args, op)), "transition")
    if name == "library-insert":
        fields = library_insert(path, doc, args)
    elif name in EDIT_OPS:
        require_valid_project(doc, target.parent)
        body = EDIT_OPS[name](doc, args)
        if name == "captions":
            consent = subprocess.run(
                ["defaults", "read", PREFERENCES, TRANSCRIPTION_CONSENT_KEY],
                capture_output=True,
                text=True,
                check=False,
            )
            if consent.returncode or consent.stdout.strip() != "1":
                raise ValueError(
                    "Camtasia on-device transcription consent is required. "
                    f"The operator must run `defaults write {PREFERENCES} "
                    f"{TRANSCRIPTION_CONSENT_KEY} -bool YES` themselves."
                )
        autosaves = autosave_names()
        fields = edit(
            path,
            body,
            args,
            doc
            if name
            in (
                *CUT_OPS,
                *STRUCTURAL_OPS,
                "audio-range",
                "audio-split",
                "place",
                "hold",
                "smartfocus",
            )
            else None,
        )
        fields |= retire_autosaves(autosaves, Path(fields["candidate"]), fields["editor"])
    else:
        fields = READ_OPS[name](path, doc, args)
    if name != "library-insert":
        _, raw = project.load(project.project_file(path))
    return {
        "schema_version": 1,
        "owner": OWNER,
        "ok": True,
        "command": args.command,
        "project": str(path),
        "projectSha256": project.digest(raw),
        **fields,
    }


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "construct",
        "donor",
        "captions",
        *CUT_OPS,
        *STRUCTURAL_OPS,
        "audio-range",
        "audio-split",
        "hold",
        "library-insert",
        "place",
        "smartfocus",
        *READ_OPS,
    ):
        command = commands.add_parser(name)
        if name != "donor":
            command.add_argument("project", type=Path)
        command.add_argument("--editor-app", type=Path)
        command.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
        if name in ("construct", "donor", "frame", "library-insert") or name in EDIT_OPS:
            command.add_argument("--output", type=Path, required=True)
        if name in ("construct", "captions", "split", "trim", "stretch", "smartfocus"):
            command.add_argument("--clip-id", type=int, required=True)
        if name == "smartfocus":
            command.add_argument("--duration", required=True)
        if name in ("construct", "donor"):
            kind = command.add_mutually_exclusive_group(required=True)
            for op in DONOR_KINDS if name == "donor" else DONOR_KINDS[:-1]:
                kind.add_argument(f"--{op}")
        if name == "construct":
            command.add_argument("--side", choices=("left", "right"))
            command.add_argument("--duration")
        if name == "captions":
            command.add_argument("--style", choices=CAPTION_STYLES)
        if name in ("split", "library-insert", "audio-split", "place", "hold"):
            command.add_argument("--at", required=True)
        if name in STRUCTURAL_OPS:
            command.add_argument("--track", type=int, required=True)
        if name == "stitch":
            command.add_argument("--first-at", required=True)
            command.add_argument("--second-at", required=True)
        if name == "group":
            command.add_argument("--start", required=True)
            command.add_argument("--duration", required=True)
            command.add_argument("--width", type=int)
            command.add_argument("--height", type=int)
        if name == "import":
            command.add_argument("--media", type=Path, required=True)
            command.add_argument("--at", required=True)
            command.add_argument("--duration")
        if name == "library-insert":
            command.add_argument("--asset", type=Path, required=True)
            command.add_argument("--track", type=int, required=True)
        if name == "place":
            command.add_argument("--kind", choices=PLACE_TYPES, required=True)
            command.add_argument("--track", type=int, required=True)
            command.add_argument("--duration", required=True)
        if name == "trim":
            command.add_argument("--start", default="0")
            command.add_argument("--end", default="0")
        if name == "stretch":
            command.add_argument("--factor", required=True)
        if name == "ripple":
            command.add_argument("--start", required=True)
            command.add_argument("--duration", required=True)
            command.add_argument("--track", type=int)
            command.add_argument("--stitch", action="store_true")
        if name == "audio-range":
            command.add_argument("--track", type=int, required=True)
            command.add_argument("--start", required=True)
            command.add_argument("--duration", required=True)
            command.add_argument("--mode", choices=("silence", "volume", "restore"), required=True)
            command.add_argument("--ramp", required=True)
            command.add_argument("--volume")
        if name == "hold":
            command.add_argument("--track", type=int, required=True)
            command.add_argument("--hold-track", type=int, required=True)
            command.add_argument("--duration", required=True)
        if name == "audio-split":
            command.add_argument("--track", type=int, required=True)
            command.add_argument("--mode", choices=("separate", "remove"), required=True)
        if name == "frame":
            command.add_argument("--time", required=True)
            command.add_argument("--width", type=int)
            command.add_argument("--height", type=int)
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        print(json.dumps({"ok": False, "error": "native Lua commands need macOS"}), file=sys.stderr)
        return 1
    try:
        result = run(args)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps(result), file=sys.stdout if result["ok"] else sys.stderr)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
