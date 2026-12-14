#!/usr/bin/env python3
"""Author sources, canvas and file clips in a Mac format-10 project.

add-source PROJECT --media FILE --output CANDIDATE probes FILE with ffprobe and
appends a source-bin entry: an AV file (one video plus one audio stream), an
audio-only file or a PNG/JPEG still image (Motion-JPEG video refuses). AV streams share the audio sample rate as
editRate, as native saves store them. src is "./relative" when FILE is inside
PROJECT's directory (the apply target, not the candidate path), else absolute. Loudness and peak are unmeasured
placeholders; the editor measures them on its next save and the bundled
exporter measures audio itself. lastMod/timeAdded derive from the file's
modification time, so reruns produce identical candidates. Video-only files refuse: no native specimen.

copy-source PROJECT --from DONOR --source-id ID --output CANDIDATE copies one
source-bin entry, including any transcription, under a new ID; src is rebased
to the destination directory. Use it to reuse one per-talk transcript.

place PROJECT --spec SPEC --output CANDIDATE sets the optional canvas and
loudness target and adds VMFile, AMFile and IMFile clips. Spec schema_version 1:
{canvas: {width, height}, targetLoudness, clips: [{track, source, stream
(video|audio|image), start, duration, mediaStart, translation [x, y],
scale (number or [x, y]), crop [left, top, right, bottom]}]}. Times are
rational seconds converted to the project editRate; translation is canvas
pixels from the centre with +y up; scale 1 is native source pixels; crop
removes source pixels from each edge. Tracks are zero-based scene-0 lane
positions; a new lane appends native default attributes and takes their index
as trackIndex. Audio clips select
every source channel (stereo is channelNumber "0,1"). Clips may not
overlap other clips on their lane or exceed their source stream. New clips use
the 2027.0.2 native default metadata; IDs continue after the largest ID.

sync PROJECT --reference-clip ID --clip ID [--max-lag SECONDS] measures
source-audio alignment for two top-level clips. Add --apply --output CANDIDATE
to stage the measured placement of the selected clip.

ungroup PROJECT --clip-id GROUP --output CANDIDATE lifts a top-level Group
into root lanes, preserving child lane order. unstitch PROJECT --clip-id STITCH
--output CANDIDATE lifts contiguous segments onto their original root lane.
Both require an untrimmed, unity-speed parent with neutral rendering settings.
Lifted media retain their IDs, source clocks and local effects.

fit-group PROJECT --clip-id GROUP (--canvas | --visible) --output CANDIDATE
sets the Group to canvas dimensions or fits its static child rectangles,
rebasing translations to preserve their positions.

Edits write a new candidate (an identical existing file is a no-op) and
never modify the project, donor or media. Validate, diff and apply it as
usual, then use native_roundtrip.py to normalize measured fields.
Stdout schema_version 1 owner camtasia-timeline reports the candidate hash and
the new source or clip IDs. Exit 0 success, 1 refusal or I/O error, 2 syntax.
Errors are JSON on stderr; --help is human-readable.
"""

from __future__ import annotations

import argparse
import copy
from datetime import datetime, timezone
from fractions import Fraction
import json
from math import sqrt
from pathlib import Path
from struct import unpack
import subprocess
import sys
from typing import Any

import hotspots
import media_replacement
import project

IMAGE_CODECS = frozenset({"png", "mjpeg"})
IMAGE_FORMATS = frozenset({"png_pipe", "jpeg_pipe", "image2"})
IMAGE_EDIT_RATE = 10000000
UNMEASURED_LUFS = 100.0
STREAMS = {"video": (0, "VMFile"), "audio": (2, "AMFile"), "image": (1, "IMFile")}
CLIP_METADATA = project.CLIP_METADATA
TRACK_ATTRIBUTES = {
    "ident": "",
    "audioMuted": False,
    "videoHidden": False,
    "magnetic": False,
    "matte": 0,
    "solo": False,
    "metadata": {"IsLocked": "False", "WinTrackHeight": "56", "trackHeight": "78"},
}
CLIP_KEYS = {
    "track",
    "source",
    "stream",
    "start",
    "duration",
    "mediaStart",
    "translation",
    "scale",
    "crop",
}
SYNC_PCM_RATE = 8000
SYNC_ENVELOPE_RATE = 200
SYNC_WINDOW_SECONDS = 12
SYNC_MAX_LAG_SECONDS = 5
SYNC_MIN_SCORE = 0.75
SYNC_PEAK_MARGIN = 0.10


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        self.exit(2, json.dumps(dict(ok=False, error=message, action="run --help")) + "\n")


def require_native(doc: dict[str, Any]) -> None:
    if not project.is_native_format10(doc):
        raise ValueError("author timelines in a project saved by a verified Mac format-10 build")


def next_id(doc: dict[str, Any]) -> int:
    ids = [node["id"] for _, node in project.objects(doc) if type(node.get("id")) is int]
    return max(ids, default=0) + 1


def source_path(media: Path, destination: Path) -> str:
    media = media.expanduser().resolve(strict=True)
    root = destination.expanduser().absolute().parent.resolve()
    try:
        return "./" + media.relative_to(root).as_posix()
    except ValueError:
        return str(media)


def probe(media: Path) -> dict[str, Any]:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(media)],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
    except FileNotFoundError as exc:
        raise ValueError("install ffprobe (ffmpeg) to describe new media sources") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(f"{media}: ffprobe cannot read this file: {exc.stderr.strip()}") from exc
    return json.loads(result.stdout)


def stream_seconds(media: Path, stream: dict[str, Any]) -> Fraction:
    """Per-stream duration; refuse rather than borrow the container duration."""
    if "duration" in stream:
        return Fraction(stream["duration"])
    if "duration_ts" in stream and "time_base" in stream:
        return Fraction(stream["duration_ts"]) * Fraction(stream["time_base"])
    kind = stream.get("codec_type")
    raise ValueError(f"{media}: ffprobe reports no {kind} stream duration; remux to MP4/MOV")


def source_entry(media: Path, destination: Path, source_id: int) -> dict[str, Any]:
    info = probe(media)
    streams = info.get("streams", [])
    videos = [s for s in streams if s.get("codec_type") == "video"]
    audios = [s for s in streams if s.get("codec_type") == "audio"]
    name = media.name
    modified = datetime.fromtimestamp(media.stat().st_mtime, timezone.utc)
    stamp = modified.strftime("%Y%m%dT%H%M%S")
    added = modified.strftime("%Y%m%dT%H%M%S.%f")

    def base(rect: list[int], tracks: list[dict[str, Any]], loud: bool) -> dict[str, Any]:
        return {
            "id": source_id,
            "src": source_path(media, destination),
            "rect": rect,
            "lastMod": stamp,
            "loudnessNormalization": loud,
            "sourceTracks": tracks,
            "metadata": {"timeAdded": added},
        }

    def track(kind: int, rate: int, length: int, rect: list[int], **fields: Any) -> dict[str, Any]:
        return {
            "range": [0, length],
            "type": kind,
            "editRate": rate,
            "trackRect": rect,
            "sampleRate": fields.get("sampleRate", 0),
            "bitDepth": fields.get("bitDepth", 0),
            "numChannels": fields.get("numChannels", 0),
            "integratedLUFS": UNMEASURED_LUFS,
            "peakLevel": -1.0,
            "tag": 0,
            "metaData": name + ";",
            "parameters": {},
        }

    still = info.get("format", {}).get("format_name") in IMAGE_FORMATS
    if len(videos) == 1 and videos[0].get("codec_name") in IMAGE_CODECS and not audios and still:
        rect = [0, 0, int(videos[0]["width"]), int(videos[0]["height"])]
        image = track(1, IMAGE_EDIT_RATE, 1, rect, bitDepth=32)
        return base(rect, [image], False)
    if len(audios) != 1 or len(videos) > 1:
        raise ValueError(f"{media}: supply an AV file, an audio file or a PNG/JPEG image")
    audio = audios[0]
    rate = int(audio["sample_rate"])
    channels = int(audio["channels"])
    audio_length = round(stream_seconds(media, audio) * rate)
    audio_track = track(2, rate, audio_length, [0, 0, 0, 0], sampleRate=rate, numChannels=channels)
    if not videos:
        return base([0, 0, 0, 0], [audio_track], True)
    video = videos[0]
    rect = [0, 0, int(video["width"]), int(video["height"])]
    fps = project.number(video.get("avg_frame_rate", "0"))
    if fps <= 0:
        raise ValueError(f"{media}: the video stream has no frame rate")
    video_length = round(stream_seconds(media, video) * rate)
    # Camtasia's source reader aborts on a float rate such as 29.97002997; it
    # accepts the exact rational string ("30000/1001").
    frame_rate = int(fps) if fps.denominator == 1 else f"{fps.numerator}/{fps.denominator}"
    video_track = track(0, rate, video_length, rect, sampleRate=frame_rate)
    return base(rect, [video_track, audio_track], True)


def add_source(doc: dict[str, Any], media: Path, destination: Path) -> tuple[dict[str, Any], int]:
    require_native(doc)
    result = copy.deepcopy(doc)
    source_id = next_id(result)
    result.setdefault("sourceBin", []).append(source_entry(media, destination, source_id))
    return result, source_id


def copy_source(
    doc: dict[str, Any],
    destination: Path,
    donor: dict[str, Any],
    donor_path: Path,
    source_id: int,
) -> tuple[dict[str, Any], int]:
    require_native(doc)
    project.require_same_authoring_build(doc, donor)
    matches = [s for s in donor.get("sourceBin", []) if s.get("id") == source_id]
    if len(matches) != 1 or not isinstance(matches[0].get("src"), str):
        raise ValueError(f"the donor has no single file source with ID {source_id}")
    entry = copy.deepcopy(matches[0])
    original = Path(entry["src"])
    if not original.is_absolute():
        original = project.project_file(donor_path).parent / original
    result = copy.deepcopy(doc)
    entry["id"] = next_id(result)
    entry["src"] = source_path(original, destination)
    result.setdefault("sourceBin", []).append(entry)
    return result, entry["id"]


def seconds(value: Any, name: str) -> Fraction:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise ValueError(f"{name} must be rational seconds")
    return project.number(value)


def ticks(value: Any, rate: int, name: str) -> int:
    amount = seconds(value, name) * rate
    if amount < 0 or amount.denominator != 1:
        raise ValueError(f"{name} must be nonnegative and whole at the project editRate {rate}")
    return int(amount)


def pair(value: Any, name: str) -> list[float]:
    values = [value, value] if isinstance(value, (int, float)) else value
    if (
        not isinstance(values, list)
        or len(values) != 2
        or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in values)
    ):
        raise ValueError(f"{name} must be a number pair")
    return [float(v) for v in values]


def stream_index(source: dict[str, Any], kind: int) -> tuple[int, dict[str, Any]]:
    found = [(i, t) for i, t in enumerate(source["sourceTracks"]) if t.get("type") == kind]
    if len(found) != 1:
        raise ValueError(f"source {source['id']} has no single stream of the requested kind")
    return found[0]


def new_clip(
    clip_id: int,
    spec: dict[str, Any],
    source: dict[str, Any],
    rate: int,
) -> dict[str, Any]:
    stream = spec.get("stream")
    if stream not in STREAMS:
        raise ValueError("stream must be video, audio or image")
    kind, clip_type = STREAMS[stream]
    index, source_track = stream_index(source, kind)
    start = ticks(spec.get("start", 0), rate, "start")
    duration = ticks(spec["duration"], rate, "duration")
    if duration <= 0:
        raise ValueError("duration must be positive")
    media_start = ticks(spec.get("mediaStart", 0), rate, "mediaStart")
    if stream == "image":
        if media_start:
            raise ValueError("image clips have no mediaStart")
        media_duration = 1
    else:
        available = Fraction(source_track["range"][1] - source_track["range"][0]) * rate
        if media_start + duration > available / int(source_track["editRate"]):
            raise ValueError(f"the clip exceeds source {source['id']} {stream} stream")
        media_duration = duration
    parameters: dict[str, Any] = {}
    if stream != "audio":
        x, y = pair(spec.get("translation", [0, 0]), "translation")
        sx, sy = pair(spec.get("scale", 1), "scale")
        crops = spec.get("crop", [0, 0, 0, 0])
        if (
            not isinstance(crops, list)
            or len(crops) != 4
            or any(isinstance(c, bool) or not isinstance(c, (int, float)) or c < 0 for c in crops)
        ):
            raise ValueError("crop must be four nonnegative source-pixel values")
        if x:
            parameters["translation0"] = x
        if y:
            parameters["translation1"] = y
        if (sx, sy) != (1.0, 1.0):
            parameters.update(scale0=sx, scale1=sy)
        for side, crop in enumerate(crops):
            parameters[f"geometryCrop{side}"] = float(crop)
    elif {"translation", "scale", "crop"} & spec.keys():
        raise ValueError("audio clips have no geometry")
    clip: dict[str, Any] = {
        "id": clip_id,
        "_type": clip_type,
        "src": source["id"],
        "trackNumber": index,
    }
    if stream == "image":
        clip["trimStartSum"] = 1
    attributes: dict[str, Any] = {"ident": ""}
    clip["attributes"] = attributes
    if stream == "audio":
        attributes.update(gain=1.0, mixToMono=False, loudnessNormalization=True, sourceFileOffset=0)
        channels = max(int(source_track.get("numChannels", 1)), 1)
        clip["channelNumber"] = ",".join(str(channel) for channel in range(channels))
    clip.update(
        parameters=parameters,
        effects=[],
        start=start,
        duration=duration,
        mediaStart=media_start,
        mediaDuration=media_duration,
        scalar=1,
        metadata=copy.deepcopy(CLIP_METADATA),
        animationTracks={},
    )
    return clip


def overlapping_clip(medias: list[dict[str, Any]], clip: dict[str, Any]) -> dict[str, Any] | None:
    start = project.number(clip["start"])
    end = start + project.number(clip["duration"])
    for other in medias:
        other_start = project.number(other["start"])
        if start < other_start + project.number(other["duration"]) and other_start < end:
            return other
    return None


def append_clip(medias: list[dict[str, Any]], clip: dict[str, Any], lane: int) -> None:
    other = overlapping_clip(medias, clip)
    if other is not None:
        raise ValueError(f"clip on track {lane} overlaps clip {other.get('id')}")
    medias.append(clip)
    medias.sort(key=lambda node: project.number(node["start"]))


def place(doc: dict[str, Any], spec: dict[str, Any]) -> tuple[dict[str, Any], list[int]]:
    require_native(doc)
    if not isinstance(spec, dict) or spec.get("schema_version") != 1:
        raise ValueError("supply a spec object with schema_version 1")
    unknown = set(spec) - {"schema_version", "canvas", "targetLoudness", "clips"}
    if unknown:
        raise ValueError(f"unknown spec fields: {sorted(unknown)}")
    result = copy.deepcopy(doc)
    rate = int(result["editRate"])
    if "canvas" in spec:
        canvas = spec["canvas"]
        if not isinstance(canvas, dict) or set(canvas) != {"width", "height"}:
            raise ValueError("canvas needs width and height")
        width, height = (canvas[k] for k in ("width", "height"))
        if any(type(v) is not int or v <= 0 for v in (width, height)):
            raise ValueError("canvas width and height must be positive integers")
        result["width"], result["height"] = float(width), float(height)
    if "targetLoudness" in spec:
        loudness = spec["targetLoudness"]
        if isinstance(loudness, bool) or not isinstance(loudness, (int, float)) or loudness >= 0:
            raise ValueError("targetLoudness must be negative LUFS")
        result["targetLoudness"] = float(loudness)
        result["shouldApplyLoudnessNormalization"] = True
    clips = spec.get("clips", [])
    if not isinstance(clips, list):
        raise ValueError("clips must be a list")
    tracks_by_scene = project.scene_tracks(result)
    if len(tracks_by_scene) != 1:
        raise ValueError("place clips only in a single-scene project")
    tracks = tracks_by_scene[0]
    attributes = result["timeline"]["trackAttributes"]
    sources = {s["id"]: s for s in result.get("sourceBin", [])}
    clip_id = next_id(result)
    added = []
    for item in clips:
        if not isinstance(item, dict) or not CLIP_KEYS >= item.keys() >= {
            "track",
            "source",
            "stream",
            "duration",
        }:
            raise ValueError(
                f"each clip needs track, source, stream and duration; allowed {sorted(CLIP_KEYS)}"
            )
        lane = item["track"]
        if type(lane) is not int or lane < 0 or lane > len(tracks):
            raise ValueError(f"track {lane!r} must be an existing lane or the next new lane")
        source = sources.get(item["source"])
        if source is None:
            raise ValueError(f"no source with ID {item['source']!r}")
        clip = new_clip(clip_id, item, source, rate)
        if lane == len(tracks):
            tracks.append({"trackIndex": len(attributes), "medias": [], "parameters": {}})
            attributes.append(copy.deepcopy(TRACK_ATTRIBUTES))
        append_clip(tracks[lane]["medias"], clip, lane)
        added.append(clip_id)
        clip_id += 1
    return result, added


def sync_audio_path(
    doc: dict[str, Any], target: Path, members: list[dict[str, Any]], rate: Fraction
) -> Path:
    audio = members[-1]
    if not isinstance(audio.get("attributes", {}), dict) or project.number(
        audio.get("attributes", {}).get("sourceFileOffset", 0)
    ):
        raise ValueError("select audio with a zero sourceFileOffset")
    matches = [s for s in doc.get("sourceBin", []) if s.get("id") == audio.get("src")]
    if len(matches) != 1 or not isinstance(matches[0].get("src"), str):
        raise ValueError(f"clip {audio['id']} needs a unique local audio source")
    source = matches[0]
    index, stream = stream_index(source, 2)
    bounds = stream.get("range")
    if (
        audio.get("trackNumber") != index
        or not isinstance(bounds, list)
        or len(bounds) != 2
        or project.number(bounds[0]) != 0
    ):
        raise ValueError(
            f"clip {audio['id']} must select audio with a source range starting at zero"
        )
    stream_rate = project.number(stream.get("editRate"))
    if stream_rate <= 0:
        raise ValueError(f"clip {audio['id']} must select audio with a positive stream editRate")
    media_end = project.number(audio["mediaStart"]) + project.number(audio["duration"])
    if media_end * stream_rate / rate > project.number(bounds[1]):
        raise ValueError(f"clip {audio['id']} exceeds its audio source range; trim the clip")
    path = (target.parent / source["src"]).resolve()
    if not path.is_file():
        raise ValueError(f"clip {audio['id']} needs a readable local media file at {path}")
    return path


def sync_members(clip: dict[str, Any]) -> list[dict[str, Any]]:
    if clip.get("_type") == "AMFile":
        members = [clip]
    elif clip.get("_type") == "UnifiedMedia" and all(
        isinstance(clip.get(key), dict) and clip[key].get("_type") == kind
        for key, kind in (("video", "VMFile"), ("audio", "AMFile"))
    ):
        members = [clip, clip["video"], clip["audio"]]
    else:
        raise ValueError("select top-level AMFile or ordinary linked A/V clips with audio")
    for field in ("start", "duration", "mediaStart", "mediaDuration", "scalar"):
        if any(project.number(node[field]) != project.number(clip[field]) for node in members):
            raise ValueError("select linked clips with matching wrapper and child clocks")
    if (
        project.number(clip["scalar"]) != 1
        or project.number(clip["mediaDuration"]) != project.number(clip["duration"])
        or project.number(clip["mediaStart"]) < 0
        or project.number(clip["start"]) < 0
        or project.number(clip["duration"]) <= 0
    ):
        raise ValueError("select unretimed clips with positive durations and valid in-points")
    return members


def audio_envelope(path: Path, start: Fraction, duration: Fraction) -> list[int]:
    """Decode the visible source window and sum absolute PCM within 5 ms bins."""
    command = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-xerror",
        "-protocol_whitelist",
        "file",
        "-ss",
        f"{float(start):.6f}",
        "-i",
        str(path),
        "-t",
        f"{float(min(duration, SYNC_WINDOW_SECONDS)):.6f}",
        "-map",
        "0:a:0",
        "-ac",
        "1",
        "-ar",
        str(SYNC_PCM_RATE),
        "-f",
        "s16le",
        "pipe:1",
    ]
    try:
        raw = subprocess.run(command, capture_output=True, check=True, timeout=60).stdout
    except FileNotFoundError as exc:
        raise ValueError("install ffmpeg to measure clip alignment") from exc
    except subprocess.CalledProcessError as exc:
        raise ValueError(
            f"{path}: ffmpeg could not decode the audio, check the local file"
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise ValueError(f"{path}: ffmpeg timed out decoding audio, check the local file") from exc
    samples = unpack(f"<{len(raw) // 2}h", raw)
    step = SYNC_PCM_RATE // SYNC_ENVELOPE_RATE
    return [sum(map(abs, samples[i : i + step])) for i in range(0, len(samples) - step + 1, step)]


def audio_lag(reference: list[int], moving: list[int], limit: int) -> tuple[int, float]:
    """Return the moving clip's local delay in envelope bins and its Pearson score."""
    shortest = min(len(reference), len(moving))
    min_overlap = max(SYNC_ENVELOPE_RATE // 2, (shortest + 1) // 2)
    scores = []
    for lag in range(-limit, limit + 1):
        r, m = max(0, -lag), max(0, lag)
        count = min(len(reference) - r, len(moving) - m)
        if count < min_overlap:
            continue
        x, y = reference[r : r + count], moving[m : m + count]
        sx, sy = sum(x), sum(y)
        vx = count * sum(v * v for v in x) - sx * sx
        vy = count * sum(v * v for v in y) - sy * sy
        if vx and vy:
            covariance = count * sum(a * b for a, b in zip(x, y)) - sx * sy
            scores.append((covariance / sqrt(vx * vy), lag))
    score, lag = max(scores, default=(0.0, 0))
    # Nearby bins can describe the same transient. Compare separate peaks to
    # refuse repetitive material even when each possible alignment scores well.
    runner_up = max((s for s, i in scores if abs(i - lag) > SYNC_ENVELOPE_RATE // 40), default=-1.0)
    if score < SYNC_MIN_SCORE or score - runner_up < SYNC_PEAK_MARGIN:
        raise ValueError(
            f"low-confidence audio match (score {score:.3f}, need {SYNC_MIN_SCORE:.2f} and "
            f"a {SYNC_PEAK_MARGIN:.2f} lead over other peaks); choose clips with shared "
            "distinct transients and at least half a second of overlap"
        )
    return lag, score


def sync(
    doc: dict[str, Any], target: Path, args: argparse.Namespace
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    require_native(doc)
    max_lag = seconds(args.max_lag, "--max-lag")
    if not 0 < max_lag <= SYNC_MAX_LAG_SECONDS:
        raise ValueError(f"--max-lag must be greater than 0 and at most {SYNC_MAX_LAG_SECONDS} s")
    if args.reference_clip == args.clip:
        raise ValueError("select two different clip IDs")
    scenes = project.scene_tracks(doc)
    if len(scenes) != 1:
        raise ValueError("sync clips in a single-scene project")
    if args.apply:
        doc = copy.deepcopy(doc)
        scenes = project.scene_tracks(doc)
    selection = []
    for clip_id in (args.reference_clip, args.clip):
        matches = [
            (track, clip)
            for track in scenes[0]
            for clip in track["medias"]
            if clip.get("id") == clip_id
        ]
        if len(matches) != 1:
            raise ValueError(f"clip {clip_id} must identify exactly one top-level clip")
        selection.append(matches[0])
    (_, reference), (lane, moving) = selection
    ref_members, moving_members = sync_members(reference), sync_members(moving)
    rate = project.number(doc["editRate"])
    if rate <= 0 or rate.denominator != 1:
        raise ValueError("sync needs a positive whole project editRate")
    paths = [
        sync_audio_path(doc, target, members, rate) for members in (ref_members, moving_members)
    ]
    ref_audio, moving_audio = (
        audio_envelope(
            path,
            project.number(clip["mediaStart"]) / rate,
            project.number(clip["duration"]) / rate,
        )
        for path, clip in zip(paths, (reference, moving))
    )
    lag, score = audio_lag(ref_audio, moving_audio, int(max_lag * SYNC_ENVELOPE_RATE))
    delay = Fraction(lag, SYNC_ENVELOPE_RATE)
    old_start = project.number(moving["start"])
    ideal_start = project.number(reference["start"]) - delay * rate
    report = {
        "referenceClipId": args.reference_clip,
        "clipId": args.clip,
        "audioLagSeconds": float(delay),
        "offsetSeconds": float((ideal_start - old_start) / rate),
        "correlationScore": score,
    }
    if not args.apply:
        return None, report
    if ideal_start < 0:
        raise ValueError("sync would place the clip before zero; move the reference later")
    if len(moving_members) > 1:
        fps = project.number(doc.get("videoFormatFrameRate"))
        if fps <= 0:
            raise ValueError("sync needs a positive project videoFormatFrameRate")
        ideal_start = round(ideal_start * fps / rate) * rate / fps
        if ideal_start.denominator != 1:
            raise ValueError("the nearest video frame is not representable in whole project ticks")
    start = round(ideal_start)
    end = start + project.number(moving["duration"])
    for other in lane["medias"]:
        if other is moving:
            continue
        other_start = project.number(other["start"])
        other_duration = project.number(other["duration"])
        if other_duration > 0 and start < other_start + other_duration and other_start < end:
            raise ValueError(f"sync would overlap clip {other.get('id')} on the moving clip's lane")
    if start != old_start:
        for node in moving_members:
            node["start"] = start
        lane["medias"].sort(key=lambda node: project.number(node["start"]))
    report.update(startTicks=start, appliedOffsetSeconds=float((start - old_start) / rate))
    return doc, report


# Metadata values native Camtasia 2027.0.2 saves on unedited clips; anything else is refused.
LIFT_NEUTRAL_METADATA: dict[str, Any] = {
    "audiateLinkedSession": "",
    "clipSpeedAttribute": {"type": "bool", "value": False},
    "colorAttribute": {"type": "color", "value": [0, 0, 0, 0]},
    "effectApplied": "none",
}


def check_lift_parent(parent: dict[str, Any], kind: str) -> tuple[Fraction, Fraction]:
    structural_keys = {
        "_type",
        "id",
        "start",
        "duration",
        "scalar",
        "mediaStart",
        "mediaDuration",
        "minMediaStart",
        "effects",
        "behaviors",
        "animationTracks",
        "parameters",
        "attributes",
        "metadata",
        "tracks" if kind == "Group" else "medias",
    }
    unknown_keys = parent.keys() - structural_keys
    if unknown_keys:
        raise ValueError(
            f"select a {kind} without unmapped parent keys: {', '.join(sorted(unknown_keys))}"
        )
    parameters = parent.get("parameters", {})
    attributes = parent.get("attributes", {})
    metadata = parent.get("metadata", {})
    if not all(isinstance(fields, dict) for fields in (parameters, attributes, metadata)):
        raise ValueError(f"{kind} parameters, attributes and metadata must be objects")
    for key, value in metadata.items():
        if LIFT_NEUTRAL_METADATA.get(key, object()) != value:
            raise ValueError(f"select a {kind} without unmapped metadata: {key}")

    start, duration = (project.number(parent[key]) for key in ("start", "duration"))
    if (
        start < 0
        or duration <= 0
        or project.number(parent["scalar"]) != 1
        or project.number(parent["mediaStart"]) != 0
        or project.number(parent["mediaDuration"]) != duration
        or project.number(parent.get("minMediaStart", 0)) != 0
    ):
        raise ValueError(f"select an untrimmed, unity-speed {kind}")
    if any(parent.get(key) for key in ("effects", "behaviors", "animationTracks")):
        raise ValueError(f"remove {kind} effects, behaviors and animations before lifting")
    defaults = {
        **project.CLIP_GEOMETRY_DEFAULTS,
        "volume": 1,
        "smoothCursorAcrossEditDuration": 0,
    }
    for key, value in parameters.items():
        if key not in defaults or project.number(value) != defaults[key]:
            raise ValueError(f"reset {kind} parameter {key} before lifting")
    neutral_attributes: dict[str, Any] = {
        "gain": 1,
        "mixToMono": False,
        "sourceFileOffset": 0,
        "maxDurationAttr": 0,
    }
    if kind == "Group":
        # Zero dimensions use native automatic sizing. Explicit bounds can crop children.
        neutral_attributes.update(widthAttr=0, heightAttr=0, assetProperties=[])
    unknown = attributes.keys() - neutral_attributes.keys() - {"ident"}
    if unknown:
        raise ValueError(
            f"select a {kind} without unmapped attributes: {', '.join(sorted(unknown))}"
        )
    for key, neutral in neutral_attributes.items():
        if attributes.get(key, neutral) != neutral:
            raise ValueError(f"reset {kind} attribute {key} before lifting")
    return start, duration


def lift_child(child: dict[str, Any], offset: Fraction, duration: Fraction) -> Fraction:
    local = project.number(child["start"])
    span = project.number(child["duration"])
    if local < 0 or span <= 0 or local + span > duration:
        raise ValueError("select a parent with all children inside its untrimmed bounds")
    kind = child["_type"]
    leaf_types = project.KNOWN_CLIPS - {"Group", "StitchedMedia", "UnifiedMedia"}
    nodes = [child]
    if kind == "UnifiedMedia":
        for key in ("video", "audio"):
            stream = child[key]
            if stream["_type"] not in leaf_types or any(
                project.number(stream[field]) != project.number(child[field])
                for field in ("start", "duration", "mediaStart", "mediaDuration", "scalar")
            ):
                raise ValueError("repair linked A/V child clocks before lifting")
            nodes.append(stream)
    elif kind not in leaf_types:
        raise ValueError("lift only known leaf clips and linked A/V children")
    absolute = offset + local
    for node in nodes:
        node["start"] = absolute.numerator if absolute.denominator == 1 else str(absolute)
    return local + span


def lift(doc: dict[str, Any], clip_id: int, kind: str) -> tuple[dict[str, Any], list[int]]:
    require_native(doc)
    result = copy.deepcopy(doc)
    matches = [
        (tracks, lane, parent)
        for tracks in project.scene_tracks(result)
        for lane, track in enumerate(tracks)
        for parent in track["medias"]
        if parent.get("id") == clip_id
    ]
    if len(matches) != 1 or matches[0][2]["_type"] != kind:
        raise ValueError(f"select a unique top-level {kind} clip by ID")
    tracks, lane, parent = matches[0]
    track = tracks[lane]
    start, duration = check_lift_parent(parent, kind)
    if any(
        clip_id in (transition.get("leftMedia"), transition.get("rightMedia"))
        for transition in track.get("transitions", [])
    ):
        raise ValueError(f"remove transitions attached to the {kind} before lifting")

    grouped = kind == "Group"
    child_tracks = parent["tracks"] if grouped else [{"medias": parent["medias"]}]
    child_lanes = [child_track["medias"] for child_track in child_tracks if child_track["medias"]]
    if not child_lanes or (not grouped and len(child_lanes[0]) < 2):
        raise ValueError(f"select a populated {kind} with saved children")

    attributes = result["timeline"]["trackAttributes"]
    if grouped:
        defaults = {**TRACK_ATTRIBUTES, "parameters": {}, "transitions": []}
        default_metadata = TRACK_ATTRIBUTES["metadata"].items()
        lanes_to_check = [
            ("child", child_track, {"trackIndex", "medias"}) for child_track in child_tracks
        ]
        if len(child_lanes) > 1:
            lanes_to_check.extend(
                (
                    ("root", track, {"trackIndex", "medias", "transitions"}),
                    ("root", attributes[track["trackIndex"]], set()),
                )
            )
        for location, lane_data, structural_keys in lanes_to_check:
            metadata = lane_data.get("metadata", {})
            if (
                not isinstance(metadata, dict)
                or not metadata.items() <= default_metadata
                or any(
                    key not in defaults or value != defaults[key]
                    for key, value in lane_data.items()
                    if key not in structural_keys and key != "metadata"
                )
            ):
                raise ValueError(
                    f"Group {location} lane has non-default or unmapped metadata or controls; "
                    "select a Group on default lanes with default child lanes"
                )

    track["medias"].remove(parent)
    lifted = []
    last_end = Fraction(0)
    for index, children in enumerate(child_lanes):
        destination = track
        if index:
            destination = {"trackIndex": len(attributes), "medias": [], "parameters": {}}
            tracks.insert(lane + index, destination)
            attributes.append(copy.deepcopy(TRACK_ATTRIBUTES))
        for child in sorted(children, key=lambda node: project.number(node["start"])):
            if not grouped and project.number(child["start"]) != last_end:
                raise ValueError("select an untrimmed stitch with contiguous children")
            last_end = max(last_end, lift_child(child, start, duration))
            append_clip(destination["medias"], child, lane + index)
            lifted.append(child["id"])
    if last_end != duration:
        raise ValueError(f"select a {kind} whose children reach the parent end")
    return result, lifted


def geometry_number(value: Fraction) -> int | float:
    if value.denominator == 1:
        return value.numerator
    try:
        numeric = float(value)
    except OverflowError as exc:
        raise ValueError("fit geometry exceeds the native numeric range") from exc
    if project.number(numeric) != value:
        raise ValueError("fit geometry cannot be written exactly as native JSON numbers")
    return numeric


def static_geometry(clip: dict[str, Any]) -> dict[str, Fraction]:
    label = f"{clip.get('_type')} {clip.get('id')}"
    parameters = clip.get("parameters", {})
    if not isinstance(parameters, dict):
        raise ValueError(f"{label}: repair malformed parameters")
    if (
        any(
            clip.get(key)
            for key in ("effects", "behaviors", "animationTracks", "leftEdgeMods", "rightEdgeMods")
        )
        or "sourceEffect" in clip
        or any(node.get("keyframes") for _, node in project.objects(parameters))
    ):
        raise ValueError(f"{label}: remove effects, behaviors and animation before visible fitting")
    shear = ("shear0", "shear1", "shear2")
    unknown = (
        parameters.keys()
        - project.CLIP_GEOMETRY_DEFAULTS.keys()
        - {*shear, "volume", "smoothCursorAcrossEditDuration"}
    )
    if unknown:
        raise ValueError(f"{label}: reset unsupported parameters {', '.join(sorted(unknown))}")
    geometry = {
        key: media_replacement.static(parameters.get(key, default))
        for key, default in project.CLIP_GEOMETRY_DEFAULTS.items()
    }
    if any(geometry[key] for key in ("rotation0", "rotation1", "rotation2", "translation2")):
        raise ValueError(f"{label}: reset rotation and depth before visible fitting")
    if any(media_replacement.static(parameters.get(key, 0)) for key in shear):
        raise ValueError(f"{label}: reset shear before visible fitting")
    if min(geometry["scale0"], geometry["scale1"]) <= 0:
        raise ValueError(f"{label}: use positive scales before visible fitting")
    return geometry


def child_dimensions(clip: dict[str, Any], doc: dict[str, Any]) -> tuple[Fraction, Fraction]:
    kind = clip.get("_type")
    # Callout ink (outlines, shadows) can extend past def.width/height; only media rectangles are verified.
    if kind not in {"VMFile", "IMFile"}:
        raise ValueError(
            f"child {clip.get('id')}: select a Group without unsupported child kind {kind}"
        )
    stream_kind = STREAMS["video" if kind == "VMFile" else "image"][0]
    source, track = media_replacement.source_stream(doc, clip, stream_kind)
    rect = track.get("trackRect", source.get("rect"))
    if not isinstance(rect, list) or len(rect) != 4 or any(project.number(v) for v in rect[:2]):
        raise ValueError(f"child {clip.get('id')}: restore a zero-origin source rectangle")
    return project.number(rect[2]), project.number(rect[3])


def child_bounds(
    clip: dict[str, Any], dimensions: tuple[Fraction, Fraction], geometry: dict[str, Fraction]
) -> tuple[Fraction, Fraction, Fraction, Fraction]:
    width, height = dimensions
    left, top, right, bottom = (geometry[f"geometryCrop{i}"] for i in range(4))
    if min(left, top, right, bottom) < 0 or width <= left + right or height <= top + bottom:
        raise ValueError(
            f"child {clip.get('id')}: supply positive visible dimensions and valid crops"
        )
    x, y = geometry["translation0"], geometry["translation1"]
    sx, sy = geometry["scale0"], geometry["scale1"]
    return (
        x + (left - width / 2) * sx,
        y + (bottom - height / 2) * sy,
        x + (width / 2 - right) * sx,
        y + (height / 2 - top) * sy,
    )


def shift_xy(
    clip: dict[str, Any], geometry: dict[str, Fraction], dx: Fraction, dy: Fraction
) -> None:
    for key, delta in (("translation0", dx), ("translation1", dy)):
        if delta:
            parameters = clip.setdefault("parameters", {})
            value = geometry_number(geometry[key] + delta)
            existing = parameters.get(key)
            if isinstance(existing, dict):
                existing["defaultValue"] = value
            else:
                parameters[key] = value


def fit_group(doc: dict[str, Any], clip_id: int, *, visible: bool) -> dict[str, Any]:
    require_native(doc)
    result = copy.deepcopy(doc)
    _, group = hotspots.visual_target(result, clip_id, visual_types=frozenset({"Group"}))
    if visible:
        if (
            project.number(group.get("mediaStart", 0)) != 0
            or project.number(group.get("scalar", 1)) != 1
            or project.number(group.get("mediaDuration", group["duration"]))
            != project.number(group["duration"])
        ):
            raise ValueError("select an untrimmed, unity-speed Group for visible fitting")
        parent = static_geometry(group)
        if any(parent[f"geometryCrop{i}"] for i in range(4)):
            raise ValueError("reset Group crop before visible fitting")
        children = []
        rectangles = []
        for track in group["tracks"]:
            if any(
                track.get(key)
                for key in ("transitions", "videoHidden", "matte", "solo", "parameters")
            ):
                raise ValueError(
                    "use default visual child lanes without transitions for visible fitting"
                )
            for child in track["medias"]:
                if child.get("_type") == "AMFile":
                    continue
                local, span = (project.number(child[key]) for key in ("start", "duration"))
                if local < 0 or span <= 0 or local + span > project.number(group["duration"]):
                    raise ValueError("select a Group with all visual children inside its bounds")
                geometry = static_geometry(child)
                dimensions = child_dimensions(child, result)
                children.append((child, geometry))
                if geometry["opacity"] > 0:
                    rectangles.append(child_bounds(child, dimensions, geometry))
        if not rectangles:
            raise ValueError("select a Group with visible visual children")
        left = min(bounds[0] for bounds in rectangles)
        bottom = min(bounds[1] for bounds in rectangles)
        right = max(bounds[2] for bounds in rectangles)
        top = max(bounds[3] for bounds in rectangles)
        width, height = right - left, top - bottom
        dx, dy = (left + right) / 2, (bottom + top) / 2
        shift_xy(group, parent, dx * parent["scale0"], dy * parent["scale1"])
        for child, geometry in children:
            shift_xy(child, geometry, -dx, -dy)
    else:
        width, height = (project.number(result[key]) for key in ("width", "height"))
        if min(width, height) <= 0:
            raise ValueError("set positive project canvas dimensions before fitting")
    attributes = group.setdefault("attributes", {})
    if not isinstance(attributes, dict):
        raise ValueError("repair Group attributes before fitting")
    attributes.update(widthAttr=geometry_number(width), heightAttr=geometry_number(height))
    return result


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    add = commands.add_parser("add-source")
    add.add_argument("project", type=Path)
    add.add_argument("--media", type=Path, required=True)
    add.add_argument("--output", type=Path, required=True)
    copier = commands.add_parser("copy-source")
    copier.add_argument("project", type=Path)
    copier.add_argument("--from", dest="donor", type=Path, required=True)
    copier.add_argument("--source-id", type=int, required=True)
    copier.add_argument("--output", type=Path, required=True)
    placer = commands.add_parser("place")
    placer.add_argument("project", type=Path)
    placer.add_argument("--spec", type=Path, required=True)
    placer.add_argument("--output", type=Path, required=True)
    synchronizer = commands.add_parser("sync")
    synchronizer.add_argument("project", type=Path)
    synchronizer.add_argument("--reference-clip", type=int, required=True)
    synchronizer.add_argument("--clip", type=int, required=True)
    synchronizer.add_argument("--max-lag", default=str(SYNC_MAX_LAG_SECONDS), metavar="SECONDS")
    synchronizer.add_argument("--apply", action="store_true")
    synchronizer.add_argument("--output", type=Path)
    for command in ("ungroup", "unstitch"):
        lifter = commands.add_parser(command)
        lifter.add_argument("project", type=Path)
        lifter.add_argument("--clip-id", type=int, required=True)
        lifter.add_argument("--output", type=Path, required=True)
    fitter = commands.add_parser("fit-group")
    fitter.add_argument("project", type=Path)
    fitter.add_argument("--clip-id", type=int, required=True)
    mode = fitter.add_mutually_exclusive_group(required=True)
    mode.add_argument("--canvas", action="store_true")
    mode.add_argument("--visible", action="store_true")
    fitter.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.command == "sync" and args.apply != (args.output is not None):
        parser.error("sync requires --apply and --output together")
    try:
        target = project.project_file(args.project)
        doc, raw = project.load(target)
        report: dict[str, Any] = {
            "schema_version": 1,
            "owner": "camtasia-timeline",
            "ok": True,
            "projectSha256": project.digest(raw),
        }
        if args.command == "add-source":
            candidate, source_id = add_source(doc, args.media, target)
            report["sourceId"] = source_id
        elif args.command == "copy-source":
            donor, _ = project.load(project.project_file(args.donor))
            candidate, source_id = copy_source(doc, target, donor, args.donor, args.source_id)
            report["sourceId"] = source_id
        elif args.command == "place":
            spec = json.loads(args.spec.read_text(encoding="utf-8"))
            candidate, clip_ids = place(doc, spec)
            report["clipIds"] = clip_ids
        elif args.command == "sync":
            candidate, alignment = sync(doc, target, args)
            report.update(alignment)
        elif args.command == "fit-group":
            candidate = fit_group(doc, args.clip_id, visible=args.visible)
            report["clipIds"] = [args.clip_id]
        else:
            kind = "Group" if args.command == "ungroup" else "StitchedMedia"
            candidate, clip_ids = lift(doc, args.clip_id, kind)
            report["clipIds"] = clip_ids
        if candidate is not None:
            report.update(
                candidate=str(args.output),
                written=hotspots.stage(args.project, args.output, candidate),
                candidateSha256=project.digest(project.encode_document(candidate)),
            )
        report["nativeVerified"] = False
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        action = "fix the project, media or spec and choose a new candidate path"
        print(json.dumps(dict(ok=False, error=str(exc), action=action)), file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
