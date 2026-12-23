#!/usr/bin/env python3
"""Inspect and stage closed/source-backed dynamic captions without editing inputs.

inspect PROJECT inventories audio-owned captions, imported Caption/captionData,
recognized source transcription, logical audio uses and separate dynamic-caption
displays. audioUses supplies logical/physical IDs, source selection, clocks and
nearest-first containers even when a recognized clip has no closed parameter.
sourceFileOffset is inventoried without conversion. Nonzero Mac 2026.2.4 AMFile
offsets are nonnegative whole audio samples, converted with the selected stream
sampleRate, independently of its range/editRate. They skip physical audio but do
not shift native closed cues or recognized-word display clocks. map reports
audioFileOffsets with physical clip/source/stream IDs, samples, sampleRate and
exact caption-clock ticks. Do not treat these nominal word times as aligned
speech cuts when the offset is nonzero. Mapping/retiming checks the consumed
physical audio bound after the skip; all edits preserve the saved offset. map
PROJECT --clip-id ID maps closed-cue holds and eligible recognized word holds
through a source clip's trim, inverse speed, placement and Group ancestors.
Linked AV clocks are mirrors, never summed. A source trim omits earlier dynamic
word onsets; ancestor cropping carries a word already active in the Group.
The verified caption/word clock is 705600000 ticks/sec, independently of each
source stream's sample/edit rate. Group mapping requires a verified Mac format-10 build and returns
ancestors nearest first. map --closed-only omits source recognition and requires
existing closed cues. Mac 2026.2.4 stitched ordinary AV/audio and linked moving
recording parents own closed cues in the virtual stitch clock. Select that parent,
rather than its internal children. Word mapping composes eligible child onsets
before forming holds, so the last retained word can span a source skip. Returned stitched words retain
source index/time and add stitchTime, sourceClipId, audioClipId, sourceId and
sourceTrack. A stitched source trim omits earlier virtual onsets; Group cropping
carries an active hold. Stitched map also returns displayWords for the measured
Mac 2026.2.4 highlight clock; words retains nominal source-word timing for speech
cuts. The final child receives an extra owner-local scalar in displayWords,
anchored at max(final child start, owner mediaStart), before ordinary owner and
Group mapping. Projected onsets, rather than nominal upper bounds, determine
visible eligibility. Outer Group speed alone does not cause this projection.
Keep the stitched scalar at one and speed its common audio/display Group when
uniform highlight timing is required. At exact frame boundaries, native exports
can retain the previous word for one frame; projected ticks are not shifted.
stitched_children owns internal validation. A final recording child can extend
beyond its parent's visible interval; preserve that available source window.
Projected holds can lie between video frames; mapping retains their exact ticks.
Mac 2026.2.4 linked moving recordings use the same root/Group caption clock.
Their ScreenVMFile/AMFile source selection and complete mirrored clocks are
validated before mapping or retiming. Native same-source ScreenIMFile children
retain silent moving/held joins and their one-tick frame selection. They add no
source words; composed words can hold across them. A final frozen child has no
final-child word projection. Other mixed-owner or multi-source stitches and
multiscene mapping refuse. Standalone frozen pictures use separate Caption media.
Use native Groups for mixed/multiple-source compositions and select each caption
child by its inspected audio/source IDs. Group mapping retains per-source clocks.

sidecar PROJECT --format srt|vtt --output FILE [--start SECONDS] [--duration SECONDS]
exports explicit closed cues on the same clock as export.py's local MP4. Use
the same range arguments for both. The JSON result reports cueCount and outputSha256.

sequence-scenes PROJECT --spec SPEC --output CANDIDATE explicitly converts a
CSML-only multiscene document to one native timeline on Mac 2026.2.4. That build
discards later scene entries on save. Spec schema_version 1 has durations: one
positive rational duration in seconds per scene, in stored order. Each duration
uses the document frame grid and encloses all its root clips. New scalar-one,
zero-in-point Groups preserve scene-local tracks, clip IDs, sources, captions,
words and nested clocks; scene placement is the cumulative supplied duration.
Original global lane flags/metadata move into each scene Group; the new root
lane is neutral. Track metadata conflicts, unknown scene fields, markers,
quizzes and hotspots require separate clock/resource contracts and refuse.
The source is never rewritten; inspect and apply the staged single-scene copy
before opening it natively. Subsequent map/cue/retime/display commands use their
existing Group contracts and global/parent clocks. Native preservation/rendering
remains required; this does not claim direct native multiscene support.

set-text PROJECT --clip-id ID --spec SPEC corrects existing plain closed points.
set-rtf-text uses edits [{index, expected, replacements:[{start,end,text}]}] for
native text-only Cocoa RTF cues. expected is the complete decoded cue; half-open
substring ranges count original Unicode code points. Replacements inherit the
first removed character's style, insertions the following character's style,
and end insertions the last character's style. Unchanged text and all existing
format controls/groups are preserved byte for byte. Removed encoded spans leave
empty groups as lexical separators. Record empty RTF insertion without an
established style as a residual. Complex/unsupported RTF refuses. Inspect
RTF with rtf-text PROJECT --clip-id ID before choosing ranges. A style-only
replacement {start,end,bold:true} wraps that nonempty range in {\\b ...}; it
refuses a range crossing an RTF group boundary. No timing changes.
correct-words PROJECT --source-id ID --source-track INDEX --spec SPEC corrects
actual saved Mac 2026.2.4 transcription. Both specs have schema_version 1 and
edits [{index, expected, text}]. Only value/text changes; point times, unknown
fields and display modifiers survive. Shared-source corrections affect every use.
Native %GAP markers cannot be replaced or invented. Use saved recognition or an
explicitly chosen external workflow. This helper never generates recognition.
set-transcription PROJECT --source-id ID --source-track INDEX --spec SPEC stores
words recognized by an external workflow on an audio source stream. Spec
schema_version 1 has words [{text, start}] with start in rational source seconds
on whole 705600000-tick points, strictly increasing and inside the stream range.
Points use the native zero-duration shape and set transcriptionSet. Existing
transcription refuses unless replace is true. No %GAP markers are added. The
helper never runs recognition; check word onsets against the speech.

set-cues PROJECT --clip-id ID (--spec SPEC | --cues FILE) replaces unstyled closed cue points.
Spec schema_version 1 has clock media|timeline and cues [{start,end,text}], in
rational seconds. Nonoverlapping cues compile to native hold/clear points,
including a final clear. Existing opaque per-point data or RTF/styled values
refuse replacement; use set-text for preserving point fields. Parameter, clip,
source and global style payload survive; the existing caption enabled flag turns on.
Group-contained cues support media or global timeline seconds. Timeline cues must
fit entirely inside the clip's visible interval, at root and through every ancestor Group.
Use --cues with a UTF-8 .srt or .vtt file of plain cues in timeline seconds.
Plain audio without closed captions first gets Camtasia's empty caption owner.

retime PROJECT --clip-id ID --spec SPEC changes a clean Caption/audio/linked
AV or stitched-parent clock. Supply schema_version 1, start, duration, media_start (rational seconds)
and positive scalar (inverse speed). Complete mirrored clocks change together;
source words/cues and dynamic displays do not change. Consumed source bounds,
lane collisions and transitions are checked. Effects/animations need their own
retiming contract. Bound the independent display with set-display separately.
Linked-video cut inputs and edited display bounds must align with the document's
video frame grid. Recognized onsets and intentional subframe audio stay unchanged.
Group descendants require clock parent: placement is in the containing Group's
clock and all ancestor clocks and durations survive unchanged. Closed-only Group
operations accept signed child and nested-Group starts; root placement remains
nonnegative. They refuse known native Group save/reopen drift configurations.
Stitched retiming changes only the parent clock; every internal child survives.
Stitched AV parent cuts also require the document video frame grid; audio-only
parents retain exact subframe audio ticks.

set-display PROJECT --clip-id ID --spec SPEC edits an existing native dynamic
display. Spec schema_version 1 accepts start/duration seconds, definition (existing
supported numeric controls and the block-transition name), and rich (existing
fields in DISPLAY_RICH_FIELDS).
Rich font and text properties use one existing static run covering the full
placeholder; font weight may also use the native 2027 run over bytes 0–1 of "ABC".
Horizontal spacing uses the kerning property's raw signed units.
Font weight and italic require a nonempty placeholder and observed integer
codes 400/700 and 0/2. Unrequested styles and owner reset RTF survive unchanged.
Underline and strikethrough use native integer 0/1 flags.
Each requested decoration requires a nonempty placeholder and one existing
static int property. A range covering the full placeholder can be edited directly;
an inactive zero-valued [0,1] prefix covering one complete character expands only
when enabling that decoration.
Clearing an inactive prefix leaves it unchanged. Active partial ranges,
duplicates and unfamiliar existing codes refuse. Unrequested ranges survive.
Active-word stroke RGBA uses 0..1; its glow radius is nonnegative in saved
native units. Stroke width remains separate from the ordinary text outline.
Background controls include block fill RGBA/corner radius and active-word
rectangle RGBA/corner radius/extra size/transition time. RGBA uses 0..1; word
extra size is a fraction (native Scale 20% is 0.2); radii and time use the saved
native values. Radii, extra size and transition time must be nonnegative. Zero
alpha hides that background without clearing its RGB. Only existing static
fields are patched.
The native placeholder, unrelated partial rich ranges, style IDs and all other
controls remain unchanged. Bound edits require an untrimmed scalar-one clean display.
Group descendants require clock parent, accept signed local placement and retain
every ancestor. Edited bounds use the parent clock's document frame grid; source
onsets stay subframe. Display bounds are separate from source-word clock mapping.
The exercised display and audio share a Group; a root display over grouped audio
did not render words in the native assembled control. Check actual binding/output.
No vendor definitions, fonts, media or recognition models are copied.

copy-block-transition PROJECT --clip-id ID --template-project PROJECT
--template-clip-id ID --output CANDIDATE copies only the existing bare transition
name from a saved native dynamic-caption display. Both projects must match the
same verified Mac format-10 authoring build. The empty native name selects None. This supports a
caller-verified native choice without constructing identifiers or copying vendor
presets. A missing, nonstring or structured name refuses. Existing reverse and
duration values, reset metadata, sources, words, rich styles and clocks survive.
Use set-display's existing definition edits for block-transition reverse (numeric
0 or 1) and nonnegative duration in native seconds; neither changes the name.
To set an existing bare block-transition name directly, use set-display with
dynamic-caption-block-transition-name in definition. Use "" for None or any
TRANSITION_NAMES entry, such as "SlideLeft" or "Cube"; unknown names are refused
because Camtasia would render them as Fade.
Template selection proves serialization, not target-installation rendering.

set-style PROJECT --spec SPEC --output CANDIDATE edits existing global closed-
caption appearance, not the separate dynamic-caption display. Schema version 1
has a nonempty style object. CLOSED_STYLE_FIELDS and CLOSED_FONTS own the
supported fields and native font choices. Font size is a positive integer;
foreground/background colors are four integer RGBA bytes. Background opacity
is the backgroundColor alpha byte, not the legacy opacity scalar.
Foreground alpha changes glyph fill; the native black glyph outline remains
visible even at zero. Background alpha zero removes the panel.
No aliases, percent conversion, missing-field insertion or global default reconstruction
is inferred. Every omitted style field, other global attribute, cue/RTF payload,
source word, clip clock, display and unrelated value survives. The style applies
globally to closed captions across the project, including later cue edits.
Global style edits use the verified Mac format-10 style contract. Native font
availability, text fitting and transparency still require rendered checks.

Edits require Camtasia Mac 2027.0.2 format 10 and the exact caption clock.
JSON stdout uses schema_version 1. The camtasia-captions owner reports hashes,
inventory, changed/written and
nativeVerified false. Staging is exclusive or an identical no-op. Follow project
validate/diff/apply. Use native_roundtrip.py to save and reopen the project and
confirm the caption settings in the saved project. For captions and highlights
rendered into the video, export a headless MP4 with export.py and inspect it.
Interactive player behavior, including the closed-caption toggle, is out of
scope and unverifiable. Exit 0 success, 1 input/I/O refusal, 2 CLI syntax (JSON
stderr). --help emits the versioned JSON owner envelope with a help string.
Python 3.11+, standard library only.
"""

from __future__ import annotations

import copy
from fractions import Fraction
import html
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any

import annotations
import effects
import export
import hotspots
import project
import transitions

RATE = 705600000
CLOSED_STYLE_FIELDS = frozenset({"fontName", "fontSize", "foregroundColor", "backgroundColor"})
CLOSED_FONTS = frozenset({"Arial", "Trebuchet MS", "Verdana"})
BLOCK_TRANSITION_NAME = "dynamic-caption-block-transition-name"
# Camtasia Mac 2027.0.2 transition names verified natively as dynamic block-caption
# transitions. 177 render differently from None and from the Fade animation Camtasia uses
# for an unknown name; Fade itself is that animation and differs from None. Grow and
# RadialBlur are registry names that render as the fallback, so they are left out.
TRANSITION_NAMES = frozenset(
    {
        "Accordion",
        "ActionWipe",
        "AngledLineWipe",
        "AngledSliders",
        "AnimatedMosaic",
        "ArrowSlice",
        "Arrows",
        "ArrowsSolid",
        "BarWipe",
        "BarnDoor",
        "Bars",
        "Blinds",
        "Blob",
        "Blob2",
        "BlurOffset",
        "BlurSlide",
        "BlurSpin",
        "BlurStretch",
        "BlurStretch2",
        "BlurZoom",
        "Bounce",
        "BoxIris",
        "Bubbles",
        "Bubbles2",
        "Burn",
        "BurnThroughFade",
        "BurstingHeart",
        "CardFlip",
        "CardFlipSwap",
        "CardSlide",
        "CardSwap",
        "CascadingSquares",
        "CellZoom",
        "CenterSlice",
        "CheckerBoard",
        "Chevrons",
        "CircleBloom",
        "CircleCrop",
        "CircleOffset",
        "CircleReveal",
        "CircleSlice2",
        "CircleStretch",
        "Circles",
        "ColorBurn",
        "ColorDistance",
        "ColorSpinDoor",
        "ColorWipe",
        "ConcentricRings",
        "CrossZoom",
        "Cube",
        "CubeRotate",
        "DiagonalMove",
        "DiagonalSlice",
        "DialWipe",
        "Diamonds",
        "Digital",
        "Dissolve",
        "DistortedFall",
        "Doorway",
        "Drawbridge",
        "Drop",
        "Drops",
        "ExpandingSquares",
        "Fade",
        "FadeThroughBlack",
        "Fall",
        "FallingHearts",
        "Fan",
        "Flare",
        "Flare2",
        "Flashback",
        "Flip",
        "Fold",
        "FoldShut",
        "FourColorIris",
        "FourColorWipe",
        "FourSquares",
        "GeometricSlice1",
        "Glitch",
        "Glitch2",
        "Glitch3",
        "Glow",
        "GradientDoor",
        "GradientWipe",
        "GridFlip",
        "GrowingSquares",
        "HeartFlips",
        "HeartOffset",
        "HeartPops",
        "HexMagnify",
        "HexSpinCascade",
        "Hexagonalize",
        "Hexagons",
        "HitchPush",
        "ImplodingHexagons",
        "ImplodingSquares",
        "Inset",
        "Interference",
        "InvertedPageCurl",
        "InwardSlice",
        "Iris",
        "JaggedWipe",
        "LikesNLoves",
        "LineWipe",
        "LinearBlur",
        "LuminanceFadeIn",
        "LuminanceFadeOut",
        "Morph",
        "MultiplyBlend",
        "Noise",
        "OpacitySquares",
        "PageRoll",
        "PageTurn",
        "PaintArcs",
        "PaintDrip",
        "PaintStrokes",
        "PaintSwipe",
        "PerlinBlobs",
        "Pixelate",
        "Portal",
        "PrismWipe",
        "PurpleTriangles",
        "Push",
        "Puzzle",
        "QuarterSplit",
        "RadialWipe",
        "RandomBars",
        "RandomDissolve",
        "RandomSquares",
        "RhombusDots",
        "Ripple",
        "RollingSquares",
        "RoundedSquares",
        "Shatter",
        "ShiftingHearts",
        "Shockwave",
        "ShuffleSlice",
        "ShutterSnap",
        "Shutters",
        "SimpleZoom",
        "SlamShut",
        "SlantShutters",
        "SlideLeft",
        "SlideRight",
        "SlidingBars",
        "SlidingTriangles",
        "Smileys",
        "SmoothSlide",
        "SnapShot",
        "SphericalSpin",
        "Spin",
        "SpinFlip",
        "SpinView",
        "SpinView2",
        "SpinningBlinds",
        "SpinningColorWipe",
        "Spiral",
        "SquareDrops",
        "SquarePops",
        "SquaresRotateAway",
        "Static",
        "Stretch",
        "Strips",
        "Swap",
        "Swing",
        "SwirlSpin",
        "Tile",
        "Transmission",
        "Unfold",
        "Vortex",
        "WalkingWipe",
        "Waves",
        "Waves2",
        "Wheel",
        "ZigZag",
        "ZoomBlur",
        "ZoomFade",
        "ZoomIn",
    }
)
DISPLAY_NUMBERS = frozenset(
    {
        "dynamic-caption-new-paragraph-for-each-sentence",
        "dynamic-caption-current-word-enabled",
        "dynamic-caption-current-word-extra-scale",
        "dynamic-caption-current-word-stroke-extra-width",
        "dynamic-caption-current-word-glow-radius",
        "dynamic-caption-future-word-opacity",
        "dynamic-caption-past-word-opacity",
        "dynamic-caption-word-easing-duration",
        "dynamic-caption-block-transition-duration",
        "dynamic-caption-block-transition-reverse",
        "dynamic-caption-background-corner-radius",
        "dynamic-caption-word-rectangle-corner-radius",
        "dynamic-caption-word-rectangle-extra-size",
        "dynamic-caption-word-rectangle-transition-time",
    }
    | {"dynamic-caption-current-word-color-" + ch for ch in ("red", "green", "blue", "alpha")}
    | {
        prefix + ch
        for prefix in (
            "dynamic-caption-current-word-stroke-color-",
            "dynamic-caption-background-fill-color-",
            "dynamic-caption-word-rectangle-color-",
        )
        for ch in ("red", "green", "blue", "alpha")
    }
)
DISPLAY_DECORATIONS = frozenset({"underline", "strikethrough"})
DISPLAY_FONT_STYLES = frozenset({"fontWeight", "fontItalic"})
# 2027.0.2 block captions save these over bytes 0-1 of "ABC"; only weight was probed.
NATIVE_PREFIX_FIELDS = frozenset({"fontWeight"})
DISPLAY_RICH_FIELDS = (
    frozenset({"fontName", "fontSize", "fgColor", "kerning"})
    | DISPLAY_DECORATIONS
    | DISPLAY_FONT_STYLES
)


class JsonHelpParser(annotations.JsonArgumentParser):
    def format_help(self) -> str:
        return (
            json.dumps(
                dict(
                    schema_version=1, owner="camtasia-captions", ok=True, help=super().format_help()
                ),
                ensure_ascii=False,
            )
            + "\n"
        )


def require_native(doc: dict[str, Any]) -> None:
    effects.require_native(doc)
    if project.number(doc.get("editRate")) != RATE:
        raise ValueError(
            "capture the caption clock for this edit rate; verified clock is 705600000"
        )


def spec_keys(spec: dict[str, Any], allowed: set[str], required: set[str]) -> None:
    if (
        type(spec.get("schema_version")) is not int
        or spec["schema_version"] != 1
        or spec.keys() - (allowed | {"schema_version"})
        or not required <= spec.keys()
    ):
        raise ValueError("use spec schema_version 1 and the documented required fields")


def exact(value: Fraction) -> int | str:
    return value.numerator if value.denominator == 1 else str(value)


def point_frames(parameter: Any, kind: str) -> list[dict[str, Any]]:
    if (
        not isinstance(parameter, dict)
        or parameter.get("type") != kind
        or not isinstance(parameter.get("keyframes"), list)
    ):
        raise ValueError("inspect the native " + kind + " point parameter and keyframes")
    frames, prior = parameter["keyframes"], -1
    for frame in frames:
        if (
            not isinstance(frame, dict)
            or type(frame.get("time")) is not int
            or frame["time"] < 0
            or frame["time"] <= prior
            or type(frame.get("endTime")) is not int
            or frame["endTime"] != frame["time"]
            or type(frame.get("duration")) is not int
            or frame["duration"] != 0
        ):
            raise ValueError(
                "retain strictly ordered native zero-duration points with equal time/endTime"
            )
        prior = frame["time"]
        if kind == "caption":
            value = frame.get("value")
            if not isinstance(value, dict) or not isinstance(value.get("text"), str):
                raise ValueError("inspect native caption value.text objects")
        elif not isinstance(frame.get("value"), str):
            raise ValueError("inspect native recognized word strings")
    return frames


def plain(value: dict[str, Any]) -> None:
    if value.get("textAttributes", "missing") is not None or value["text"].lstrip(
        "\ufeff \t\r\n"
    ).startswith("{\\rtf"):
        raise ValueError("use an RTF/style-aware route for this value or record a residual")


def selected(doc: dict[str, Any], clip_id: int) -> tuple[str, dict[str, Any]]:
    if type(clip_id) is not int:
        raise ValueError("select a numeric clip ID from inspection")
    matches = [(p, n) for p, n in hotspots.clips(doc) if n.get("id") == clip_id]
    if len(matches) != 1:
        raise ValueError("select a unique saved clip ID before caption editing")
    return matches[0]


def closed_target(doc: dict[str, Any], clip_id: int) -> tuple[dict[str, Any], str, dict[str, Any]]:
    _, owner = selected(doc, clip_id)
    if owner.get("_type") == "UnifiedMedia":
        owner = owner.get("audio")
    if not isinstance(owner, dict) or owner.get("_type") not in (
        "AMFile",
        "Caption",
        "StitchedMedia",
    ):
        raise ValueError("select an audio-owned closed caption or imported Caption clip")
    if owner["_type"] == "StitchedMedia":
        stitched_children(doc, owner)
    key = "captionData" if owner["_type"] == "Caption" else "captions"
    parameters = owner.get("parameters")
    if not isinstance(parameters, dict) or key not in parameters:
        raise ValueError("add/import native closed captions first, then select their saved owner")
    point_frames(parameters[key], "caption")
    return owner, key, parameters[key]


def root_tracks(doc: dict[str, Any]) -> list[dict[str, Any]]:
    scenes = project.scene_tracks(doc)
    if len(scenes) != 1:
        raise ValueError(
            "stage sequence-scenes with explicit durations before multiscene caption mapping"
        )
    for track in scenes[0]:
        medias = track.get("medias", [])
        if not isinstance(medias, list) or any(not isinstance(n, dict) for n in medias):
            raise ValueError(
                "repair native root lane medias arrays and clip objects before caption timing edits"
            )
    return scenes[0]


def require_frame_grid(doc: dict[str, Any], cuts: dict[str, Any]) -> None:
    try:
        fps, rate = (project.number(doc.get(k)) for k in ("videoFormatFrameRate", "editRate"))
    except ValueError as exc:
        raise ValueError(
            "read/repair native videoFormatFrameRate and editRate before video timing edits"
        ) from exc
    if fps <= 0 or rate <= 0:
        raise ValueError("use positive native videoFormatFrameRate and editRate for video cuts")
    for name, ticks in cuts.items():
        if (project.number(ticks) * fps / rate).denominator != 1:
            raise ValueError("supply target frame-grid-aligned video timing for " + name)


def root_clock(
    doc: dict[str, Any], clip_id: int
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    selected(doc, clip_id)
    matches = []
    for track in root_tracks(doc):
        for owner in track.get("medias", []):
            if not isinstance(owner, dict):
                raise ValueError("repair native root clip objects")
            audio = owner.get("audio") if owner.get("_type") == "UnifiedMedia" else owner
            if owner.get("id") == clip_id or isinstance(audio, dict) and audio.get("id") == clip_id:
                matches.append((track, owner, audio))
    if len(matches) != 1:
        raise ValueError(
            "select a root Caption/audio/linked AV owner; nested/stitched clocks need native evidence"
        )
    track, owner, audio = matches[0]
    validate_caption_clock(doc, owner, audio)
    return track, owner, audio


def validate_caption_clock(
    doc: dict[str, Any], owner: dict[str, Any], audio: Any, *, nested: bool = False
) -> None:
    if type(owner.get("id")) is not int:
        raise ValueError("repair the owner's numeric clip ID before caption mapping or retiming")
    selected(doc, owner["id"])
    if not isinstance(audio, dict) or audio.get("_type") not in (
        "AMFile",
        "Caption",
        "StitchedMedia",
    ):
        raise ValueError("select a Caption or speech-bearing audio/linked AV clip")
    audio_offset(doc, audio)
    clocks = [owner]
    if owner.get("_type") == "UnifiedMedia":
        video = owner.get("video")
        if not isinstance(video, dict) or video.get("_type") not in ("VMFile", "ScreenVMFile"):
            raise ValueError(
                "select ordinary AV or a verified linked moving recording; capture holds separately"
            )
        if video["_type"] == "ScreenVMFile":
            require_native(doc)
            if (
                audio["_type"] != "AMFile"
                or type(video.get("src")) is not int
                or video["src"] != audio.get("src")
            ):
                raise ValueError("retain a linked moving recording with same-source AMFile audio")
            source_stream(doc, video, 0)
            audio_stream(doc, audio)
        clocks += [video, audio]
    for node in clocks:
        values = {key: project.number(node.get(key)) for key in effects.CLOCK_FIELDS}
        if (
            (values["start"] < 0 and not nested)
            or values["mediaStart"] < 0
            or any(values[key] <= 0 for key in ("duration", "mediaDuration", "scalar"))
        ):
            raise ValueError("retain complete positive native caption owner clocks")
        if any(project.number(owner[key]) != values[key] for key in effects.CLOCK_FIELDS):
            raise ValueError("repair conflicting complete linked AV caption clocks")
    if owner.get("_type") == "StitchedMedia":
        stitched_children(doc, owner)


def stitched_children(doc: dict[str, Any], owner: dict[str, Any]) -> list[dict[str, Any]]:
    """Validate ordinary AV/audio or same-source moving/held recording stitches."""
    require_native(doc)
    children = owner.get("medias")
    if (
        project.number(owner.get("minMediaStart")) != 0
        or not isinstance(children, list)
        or len(children) < 2
    ):
        raise ValueError(
            "select a native zero-origin audio/AV stitch with at least two saved children"
        )
    end, source = Fraction(0), None
    for child in children:
        if isinstance(child, dict) and child.get("_type") == "ScreenIMFile":
            ident = child.get("id")
            if type(ident) is not int:
                raise ValueError("repair numeric frozen recording IDs before caption mapping")
            selected(doc, ident)
            source_stream(doc, child, 0)
            parameters = child.get("parameters", {})
            if (
                source is None
                or source[0] != "UnifiedMedia"
                or source[4] != "ScreenVMFile"
                or (child.get("src"), child.get("trackNumber")) != (source[1], source[3])
                or project.number(child.get("start")) != end
                or project.number(child.get("duration")) <= 0
                or project.number(child.get("scalar")) != 1
                or project.number(child.get("mediaDuration")) != 1
                or not 0 <= project.number(child.get("mediaStart")) < capacity(doc, child)
                or not isinstance(parameters, dict)
                or "captions" in parameters
            ):
                raise ValueError(
                    "retain a same-source native silent recording hold after moving media"
                )
            end += project.number(child["duration"])
            continue
        if not isinstance(child, dict) or child.get("_type") not in ("UnifiedMedia", "AMFile"):
            raise ValueError("capture stitched recording/hold caption forms separately")
        linked = child["_type"] == "UnifiedMedia"
        if linked and (
            not isinstance(child.get("video"), dict)
            or child["video"].get("_type") not in ("VMFile", "ScreenVMFile")
        ):
            raise ValueError("capture stitched held caption forms separately")
        audio = child.get("audio") if linked else child
        validate_caption_clock(doc, child, audio)
        assert isinstance(audio, dict)  # Validated by the caption clock selector.
        parameters = audio.get("parameters", {})
        if not isinstance(parameters, dict) or "captions" in parameters:
            raise ValueError(
                "select the native stitched parent cue parameter; capture child caption ownership separately"
            )
        if (
            project.number(child["start"]) != end
            or project.number(child["scalar"]) != 1
            or project.number(child["mediaDuration"]) != project.number(child["duration"])
            or linked
            and child["video"].get("src") != audio.get("src")
        ):
            raise ValueError(
                "retain ordered contiguous scalar-one native stitched audio/AV children"
            )
        selection = (
            child["_type"],
            audio.get("src"),
            audio.get("trackNumber"),
            child["video"].get("trackNumber") if linked else None,
            child["video"]["_type"] if linked else None,
        )
        if source is not None and source != selection:
            raise ValueError(
                "use a Group for mixed-owner or multi-source captions; select its caption children"
            )
        source = selection
        for stream in (audio, child["video"]) if linked else (audio,):
            ident = stream.get("id")
            if type(ident) is not int:
                raise ValueError("repair native stitched stream IDs before mapping provenance")
            selected(doc, ident)
            if project.number(child["mediaStart"]) + project.number(child["duration"]) > capacity(
                doc, stream
            ):
                raise ValueError("repair stitched child consumption beyond its source stream")
        end += project.number(child["duration"])
    return children


def caption_context(doc: dict[str, Any], path: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Resolve the selected caption clip's lane and nearest-first Group clocks."""
    root_tracks(doc)
    nodes = hotspots.clips(doc)
    if path not in {p for p, _ in nodes}:
        raise ValueError("select a saved caption media clip from project inspection")
    ancestors = sorted(
        [(p, n) for p, n in nodes if path.startswith(p + "/")],
        key=lambda item: len(item[0]),
        reverse=True,
    )
    if any(n.get("_type") != "Group" for _, n in ancestors):
        raise ValueError(
            "select Group-only ancestry or the stitched parent itself; capture other containers first"
        )
    for _, group in ancestors:
        if type(group.get("id")) is not int:
            raise ValueError("repair numeric Group IDs before caption clock editing")
        selected(doc, group["id"])
        values = {k: project.number(group.get(k)) for k in effects.CLOCK_FIELDS}
        if (
            (values["start"] < 0 and group is ancestors[-1][1])
            or values["mediaStart"] < 0
            or any(values[k] <= 0 for k in ("duration", "mediaDuration", "scalar"))
        ):
            raise ValueError("retain complete positive native ancestor Group clocks")
    for problem in project.native_group_reopen_hazards(doc):
        if any(problem.startswith(p + ":") for p, _ in ancestors):
            raise ValueError(problem)
    lane_path = path.rsplit("/medias/", 1)[0]
    tracks = [n for p, n in project.objects(doc) if p == lane_path]
    if (
        len(tracks) != 1
        or not isinstance(tracks[0].get("medias"), list)
        or any(not isinstance(n, dict) for n in tracks[0]["medias"])
    ):
        raise ValueError("repair the selected Group child's native lane before editing clocks")
    return tracks[0], [n for _, n in ancestors]


def closed_clock(
    doc: dict[str, Any], clip_id: int
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
    """Select one logical caption source clock, with nearest Group first."""
    path, owner = selected(doc, clip_id)
    linked = [
        (p, n)
        for p, n in hotspots.clips(doc)
        if n.get("_type") == "UnifiedMedia" and path == p + "/audio"
    ]
    if linked:
        if len(linked) != 1:
            raise ValueError("repair ambiguous linked caption ownership")
        path, owner = linked[0]
    track, ancestors = caption_context(doc, path)
    if not ancestors:
        track, owner, audio = root_clock(doc, clip_id)
        return track, owner, audio, []
    audio = owner.get("audio") if owner.get("_type") == "UnifiedMedia" else owner
    if owner.get("_type") not in (
        "AMFile",
        "Caption",
        "UnifiedMedia",
        "StitchedMedia",
    ) or not isinstance(audio, dict):
        raise ValueError("select a Group-contained Caption/audio/ordinary linked AV owner")
    validate_caption_clock(doc, owner, audio, nested=True)
    return track, owner, audio, ancestors


def closed_interval(
    begin: Fraction, end: Fraction, owner: dict[str, Any], ancestors: list[dict[str, Any]]
) -> tuple[Fraction, Fraction] | None:
    """Crop each interval in its immediate source clock, then apply placement."""
    for node in [owner, *ancestors]:
        start, duration, inpoint, scalar = (
            project.number(node[k]) for k in ("start", "duration", "mediaStart", "scalar")
        )
        begin, end = max(begin, inpoint), min(end, inpoint + duration / scalar)
        if begin >= end:
            return None
        begin, end = (start + (value - inpoint) * scalar for value in (begin, end))
    return begin, end


def closed_source_tick(
    point: Fraction, owner: dict[str, Any], ancestors: list[dict[str, Any]]
) -> Fraction:
    for node in reversed([owner, *ancestors]):
        point = project.number(node["mediaStart"]) + (
            point - project.number(node["start"])
        ) / project.number(node["scalar"])
    return point


def source_stream(
    doc: dict[str, Any], owner: dict[str, Any], kind: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    sources = doc.get("sourceBin", [])
    if not isinstance(sources, list) or type(owner.get("src")) is not int:
        raise ValueError("inspect the selected source reference before caption clock mapping")
    matches = [s for s in sources if isinstance(s, dict) and s.get("id") == owner["src"]]
    if len(matches) != 1:
        raise ValueError("repair missing/ambiguous selected source IDs")
    source, index = matches[0], owner.get("trackNumber")
    tracks = source.get("sourceTracks")
    if (
        type(index) is not int
        or not isinstance(tracks, list)
        or not 0 <= index < len(tracks)
        or not isinstance(tracks[index], dict)
        or tracks[index].get("type") != kind
    ):
        raise ValueError("select the matching source stream kind by its saved native trackNumber")
    return source, tracks[index]


def audio_stream(
    doc: dict[str, Any], owner: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, Any]]:
    return source_stream(doc, owner, 2)


def audio_offset(doc: dict[str, Any], owner: dict[str, Any]) -> Fraction:
    """Physical audio-file sample skip; native cue/word clocks do not shift."""
    attributes = owner.get("attributes", {})
    if not isinstance(attributes, dict):
        raise ValueError("inspect native attributes before reading sourceFileOffset")
    samples = project.number(attributes.get("sourceFileOffset", 0))
    if samples == 0:
        return Fraction(0)
    require_native(doc)
    if owner.get("_type") != "AMFile" or samples < 0 or samples.denominator != 1:
        raise ValueError("retain a nonnegative whole-sample AMFile sourceFileOffset")
    _, stream = audio_stream(doc, owner)
    try:
        rate = project.number(stream.get("sampleRate"))
    except ValueError as exc:
        raise ValueError("read the native audio sampleRate for sourceFileOffset") from exc
    if rate <= 0 or rate.denominator != 1:
        raise ValueError("read the native positive audio sampleRate for sourceFileOffset")
    return samples * RATE / rate


def capacity(doc: dict[str, Any], owner: dict[str, Any]) -> Fraction:
    if owner.get("_type") == "StitchedMedia":
        children = stitched_children(doc, owner)
        bound = sum((project.number(child["duration"]) for child in children), Fraction(0))
    elif owner.get("_type") == "Caption":
        bound = project.number(owner.get("maxMediaDuration"))
    else:
        if owner.get("_type") not in ("AMFile", "VMFile", "ScreenVMFile", "ScreenIMFile"):
            raise ValueError("select a Caption or verified audio/video/recording source for bounds")
        if owner["_type"] in ("ScreenVMFile", "ScreenIMFile"):
            require_native(doc)
        _, stream = source_stream(doc, owner, 2 if owner["_type"] == "AMFile" else 0)
        span, rate = stream.get("range"), project.number(stream.get("editRate"))
        if (
            not isinstance(span, list)
            or len(span) != 2
            or project.number(span[0]) != 0
            or rate <= 0
        ):
            raise ValueError("capture the caption mapping for nonzero/unknown source ranges")
        bound = project.number(span[1]) * RATE / rate
        if owner["_type"] == "AMFile":
            bound -= audio_offset(doc, owner)
    if bound <= 0:
        raise ValueError("retain a positive source/caption media bound")
    return bound


def transcription(doc: dict[str, Any], source_id: int, index: int) -> dict[str, Any]:
    if type(source_id) is not int or type(index) is not int:
        raise ValueError("select numeric source ID and zero-based source-track index")
    _, stream = audio_stream(doc, dict(src=source_id, trackNumber=index))
    parameters = stream.get("parameters")
    if (
        stream.get("transcriptionSet") is not True
        or not isinstance(parameters, dict)
        or "transcription" not in parameters
    ):
        raise ValueError(
            "use actual recognition saved with native_lua.applescript save, "
            "stage measured words with set-transcription or record a residual"
        )
    value = parameters["transcription"]
    if not point_frames(value, "string"):
        raise ValueError(
            "stage measured recognition points with set-transcription before corrections"
        )
    return value


def sequence_scenes(doc: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    """Retain explicit scene intervals through native scalar-one Group clocks."""
    require_native(doc)
    spec_keys(spec, {"durations"}, {"durations"})
    collisions = project.native_lane_collisions(doc)
    if collisions:
        raise ValueError("resolve scene lane collisions before sequencing: " + collisions[0])
    tracks_by_scene = project.scene_tracks(doc)
    durations = spec["durations"]
    if (
        not isinstance(durations, list)
        or len(durations) != len(tracks_by_scene)
        or len(durations) < 2
    ):
        raise ValueError("supply one duration per stored scene in a multiscene document")
    timeline = doc["timeline"]
    scene_track = timeline["sceneTrack"]
    if set(scene_track) != {"scenes"} or any(
        set(scene) != {"csml"} or set(scene["csml"]) != {"tracks"}
        for scene in scene_track["scenes"]
    ):
        raise ValueError("capture extra scene fields before sequencing; retain CSML-only scenes")
    for _, node in project.objects(timeline):
        parameters, attributes = node.get("parameters", {}), node.get("attributes", {})
        if (
            isinstance(parameters, dict)
            and {"toc", "quiz", "interactiveHotspot"} & parameters.keys()
            or isinstance(attributes, dict)
            and "hotspot" in attributes
        ):
            raise ValueError(
                "capture marker, quiz and hotspot destinations before sequencing scenes"
            )
    attributes = timeline.get("trackAttributes")
    if (
        not isinstance(attributes, list)
        or not attributes
        or any(not isinstance(a, dict) for a in attributes)
    ):
        raise ValueError("retain the native global trackAttributes array before sequencing")
    if any({"trackIndex", "medias", "parameters", "transitions"} & a.keys() for a in attributes):
        raise ValueError("capture structural global trackAttributes fields before sequencing")
    if any(type(doc.get(k)) not in (int, float) for k in ("width", "height")) or any(
        project.number(doc[k]) <= 0 for k in ("width", "height")
    ):
        raise ValueError("read positive numeric native canvas dimensions before sequencing scenes")
    clip_ids = [n.get("id") for _, n in hotspots.clips(doc)]
    if any(type(i) is not int for i in clip_ids) or len(set(clip_ids)) != len(clip_ids):
        raise ValueError("retain globally unique numeric clip IDs before sequencing scenes")
    ident = max((n["id"] for _, n in project.objects(doc) if type(n.get("id")) is int), default=0)
    groups, cursor = [], 0
    for index, (tracks, seconds) in enumerate(zip(tracks_by_scene, durations)):
        duration = hotspots.ticks(doc, seconds)
        require_frame_grid(doc, dict(duration=duration))
        if duration <= 0:
            raise ValueError("supply positive scene durations, including intentional blank time")
        copied = copy.deepcopy(tracks)
        seen = set()
        for track in copied:
            number = track.get("trackIndex")
            if type(number) is not int or not 0 <= number < len(attributes) or number in seen:
                raise ValueError(
                    "retain distinct scene trackIndex values selecting global lane attributes"
                )
            seen.add(number)
            for key, value in attributes[number].items():
                if (
                    key == "metadata"
                    and isinstance(value, dict)
                    and isinstance(track.get(key, {}), dict)
                ):
                    existing = track.get(key, {})
                    if any(k in existing and existing[k] != v for k, v in value.items()):
                        raise ValueError(
                            "resolve conflicting scene/global track metadata before sequencing"
                        )
                    track[key] = {**copy.deepcopy(value), **existing}
                elif key in track and track[key] != value:
                    raise ValueError(
                        "resolve conflicting scene/global lane flags before sequencing"
                    )
                else:
                    track[key] = copy.deepcopy(value)
            medias = track.get("medias", [])
            if not isinstance(medias, list) or any(not isinstance(n, dict) for n in medias):
                raise ValueError("repair scene lane media arrays before sequencing")
            for node in medias:
                start, span = (project.number(node.get(k)) for k in ("start", "duration"))
                if (
                    node.get("_type") not in project.KNOWN_CLIPS
                    or start < 0
                    or span <= 0
                    or start + span > duration
                ):
                    raise ValueError("enclose each known scene root clip in its supplied duration")
        for number, flags in enumerate(attributes):
            if number not in seen:
                copied.append(
                    dict(copy.deepcopy(flags), trackIndex=number, parameters={}, medias=[])
                )
        groups.append(
            dict(
                id=ident + index + 1,
                _type="Group",
                start=cursor,
                duration=duration,
                mediaStart=0,
                mediaDuration=duration,
                scalar=1,
                parameters=dict(
                    geometryCrop0=0.0,
                    geometryCrop1=0.0,
                    geometryCrop2=0.0,
                    geometryCrop3=0.0,
                    volume=1.0,
                ),
                attributes=dict(
                    ident="Scene " + str(index + 1),
                    widthAttr=copy.deepcopy(doc["width"]),
                    heightAttr=copy.deepcopy(doc["height"]),
                    maxDurationAttr=0,
                    gain=1.0,
                    mixToMono=False,
                    assetProperties=[],
                ),
                effects=[],
                animationTracks={},
                metadata=dict(
                    audiateLinkedSession="",
                    clipSpeedAttribute=dict(type="bool", value=False),
                    colorAttribute=dict(type="color", value=[0, 0, 0, 0]),
                    effectApplied="none",
                    isOpen=dict(type="bool", value=False),
                ),
                tracks=copied,
            )
        )
        cursor += duration
    result = copy.deepcopy(doc)
    result["timeline"]["sceneTrack"]["scenes"] = [
        dict(csml=dict(tracks=[dict(trackIndex=0, parameters={}, medias=groups)]))
    ]
    result["timeline"]["trackAttributes"] = [
        dict(
            ident="",
            audioMuted=False,
            videoHidden=False,
            magnetic=False,
            matte=0,
            solo=False,
            metadata={"IsLocked": "False", "trackHeight": "78"},
        )
    ]
    problems = project.native_hazards(result)
    if problems:
        raise ValueError("repair the sequenced candidate before native use: " + problems[0])
    return result


def correction_edits(spec: dict[str, Any], frames: list[dict[str, Any]], *, words: bool) -> None:
    spec_keys(spec, {"edits"}, {"edits"})
    edits, seen = spec["edits"], set()
    if not isinstance(edits, list) or not edits:
        raise ValueError("supply nonempty occurrence-specific edits with index, expected and text")
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {"index", "expected", "text"}:
            raise ValueError("supply each edit as index, expected and text")
        index, expected, text = edit["index"], edit["expected"], edit["text"]
        if (
            type(index) is not int
            or not 0 <= index < len(frames)
            or index in seen
            or not isinstance(expected, str)
            or not isinstance(text, str)
            or "\x00" in text
        ):
            raise ValueError(
                "select distinct existing point indices and Unicode strings without NUL"
            )
        seen.add(index)
        frame = frames[index]
        if words:
            current = frame["value"]
            if (
                current.startswith("%GAP")
                or text.startswith("%GAP")
                or not text
                or any(c.isspace() for c in text)
            ):
                raise ValueError(
                    "preserve pause markers and correct one recognized word without inventing onsets"
                )
        else:
            plain(frame["value"])
            plain(dict(text=text, textAttributes=None))
            current = frame["value"]["text"]
        if current not in (expected, text):
            raise ValueError(
                "point text differs from expected; inspect the selected occurrence again"
            )
        if words:
            frame["value"] = text
        else:
            frame["value"]["text"] = text


def correct_text(doc: dict[str, Any], clip_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    result = copy.deepcopy(doc)
    correction_edits(spec, point_frames(closed_target(result, clip_id)[2], "caption"), words=False)
    return result


# The text-only Cocoa form captured from the native caption editor. Unknown
# controls refuse: a general RTF reader can have additional text destinations.
RTF_FORMAT = frozenset(
    "rtf ansi ansicpg cocoartf cocoatextscaling cocoaplatform pard tx pardirnatural "
    "partightenfactor f fs cf b i ul ulnone strike plain ql qc qr qj li ri fi "
    "sa sb sl slmult kerning expnd expndtw charrsid lang langfe langnp "
    "ltrch rtlch ltrpar rtlpar af adeflang deff deflang viewkind vieww viewh "
    "paperw paperh margl margr margt margb widowctrl hyphauto fet adeflangfe "
    "CocoaLigature fsmilli expansion obliqueness outl strokewidth strokec "
    "ulc ulstyle strikec strikestyle nosupersub super sub highlight cb cbpat "
    "pardeftab qnatural slleading slmaximum slminimum".split()
)
RTF_CHARACTERS = {
    "par": "\n",
    "line": "\n",
    "tab": "\t",
    "emdash": "—",
    "endash": "–",
    "bullet": "•",
    "lquote": "‘",
    "rquote": "’",
    "ldblquote": "“",
    "rdblquote": "”",
}
RTF_CONTROL = re.compile(r"\\(?:([A-Za-z]+)(-?\d+)? ?|'([0-9a-fA-F]{2})|([^A-Za-z]))", re.DOTALL)


def rtf_characters(text: str) -> list[tuple[str, list[tuple[int, int]]]]:
    """Map native text-only RTF Unicode scalars to their exact encoded spans."""
    if not text.startswith(r"{\rtf1\ansi\ansicpg1252") or not text.endswith("}"):
        raise ValueError("capture the native text-only ANSI/1252 Cocoa RTF caption first")
    # Each group scopes destination and Unicode fallback count. Header groups
    # are copied, not interpreted as cue text. Binary/attachment/field forms and
    # other destinations are intentionally outside this editing contract.
    stack: list[tuple[bool, int]] = []
    skip, uc, fallback, pos = False, 1, 0, 0
    units: list[tuple[str, list[tuple[int, int]]]] = []
    while pos < len(text):
        start, char = pos, text[pos]
        if char in "{}":
            fallback = 0
            if char == "{":
                stack.append((skip, uc))
            elif not stack:
                raise ValueError("record a residual for unmatched RTF braces")
            else:
                skip, uc = stack.pop()
                if not stack and pos != len(text) - 1:
                    raise ValueError("retain exactly one complete native RTF root group")
            pos += 1
            continue
        if not stack:
            raise ValueError("retain all caption RTF data inside its root group")
        if char in "\r\n":
            pos += 1
            continue
        word, number, visible = None, None, None
        if char == "\\":
            match = RTF_CONTROL.match(text, pos)
            if match is None:
                raise ValueError("record a residual for malformed RTF escapes")
            word, numeric, hexadecimal, symbol = match.groups()
            number = int(numeric) if numeric is not None else None
            pos = match.end()
            if hexadecimal is not None:
                try:
                    visible = bytes([int(hexadecimal, 16)]).decode("cp1252")
                except UnicodeDecodeError as exc:
                    raise ValueError("record a residual for undefined RTF codepage bytes") from exc
            elif symbol is not None:
                symbols = {
                    "\\": "\\",
                    "{": "{",
                    "}": "}",
                    "~": "\u00a0",
                    "_": "‑",
                    "-": "\u00ad",
                    "\n": "\n",
                    "\r": "\n",
                }
                if symbol == "*" and text[start + 2 :].startswith("\\expandedcolortbl"):
                    skip = True
                elif symbol in symbols:
                    visible = symbols[symbol]
                else:
                    raise ValueError("record a residual for unsupported RTF control symbols")
        else:
            if not " " <= char <= "~":
                raise ValueError("use native escaped ANSI/Unicode RTF text or record a residual")
            visible, pos = char, pos + 1
        if word in {"bin", "pict", "object", "field", "NeXTGraphic", "upr", "ud"}:
            raise ValueError("record a residual for embedded/binary/alternate-destination RTF")
        if fallback:
            units[-1][1].append((start, pos))
            fallback -= 1
            continue
        if word in {"fonttbl", "colortbl"}:
            if len(stack) != 2:
                raise ValueError("retain native RTF header destinations at root depth")
            skip = True
        if skip:
            if word == "fcharset" and number != 0:
                raise ValueError("record a residual for font-specific RTF character sets")
            if word == "cpg" and number != 1252:
                raise ValueError("record a residual for font-specific RTF codepages")
            continue
        if word == "uc":
            if number is None or not 0 <= number <= 16:
                raise ValueError("retain a bounded native RTF Unicode fallback count")
            uc = number
        elif word == "u":
            if number is None or not -32768 <= number <= 65535:
                raise ValueError("retain native signed/unsigned UTF-16 RTF Unicode controls")
            visible, fallback = chr(number % 65536), uc
        elif word in RTF_CHARACTERS:
            visible = RTF_CHARACTERS[word]
        elif word == "ansicpg" and number != 1252:
            raise ValueError("record a residual for other RTF codepages")
        elif word is not None and word not in RTF_FORMAT:
            raise ValueError("record a residual for unsupported RTF control: " + word)
        if visible is not None:
            units.append((visible, [(start, pos)]))
    if stack:
        raise ValueError("record a residual for unclosed RTF groups")
    result: list[tuple[str, list[tuple[int, int]]]] = []
    index = 0
    while index < len(units):
        char, spans = units[index]
        code = ord(char)
        if 0xD800 <= code <= 0xDBFF and index + 1 < len(units):
            low, more = units[index + 1]
            if 0xDC00 <= ord(low) <= 0xDFFF:
                result.append(
                    (chr(0x10000 + (code - 0xD800) * 1024 + ord(low) - 0xDC00), spans + more)
                )
                index += 2
                continue
        if 0xD800 <= code <= 0xDFFF:
            raise ValueError("record a residual for unpaired RTF Unicode surrogates")
        result.append((char, spans))
        index += 1
    return result


def rtf_encode(text: str) -> str:
    chunks = [r"{\uc0 "]
    for char in text:
        code = ord(char)
        if char in "\\{}":
            chunks.append("\\" + char)
        elif char == "\n":
            chunks.append("\\\n")
        elif char == "\t":
            chunks.append(r"\tab ")
        elif " " <= char <= "~":
            chunks.append(char)
        elif code < 32 or 0xD800 <= code <= 0xDFFF or code == 127:
            raise ValueError(
                "supply Unicode caption text without control characters or lone surrogates"
            )
        else:
            encoded = char.encode("utf-16-le")
            for offset in range(0, len(encoded), 2):
                unit = int.from_bytes(encoded[offset : offset + 2], "little")
                chunks.append("\\u" + str(unit if unit < 32768 else unit - 65536) + " ")
    return "".join(chunks) + "}"


def replace_rtf(text: str, expected: str, replacements: Any) -> str:
    chars = rtf_characters(text)
    current = "".join(c for c, _ in chars)
    if current != expected:
        raise ValueError("RTF visible text differs from expected; inspect the native cue again")
    if not isinstance(replacements, list) or not replacements:
        raise ValueError("supply nonempty ordered RTF substring replacements")
    changes: list[tuple[int, int, str]] = []
    previous_end, previous_start = -1, -1
    for edit in replacements:
        bold = isinstance(edit, dict) and set(edit) == {"start", "end", "bold"}
        if not bold and (not isinstance(edit, dict) or set(edit) != {"start", "end", "text"}):
            raise ValueError("supply each RTF replacement as start, end and text or bold")
        start, end = edit["start"], edit["end"]
        replacement = "" if bold else edit["text"]
        if (
            type(start) is not int
            or type(end) is not int
            or not 0 <= start <= end <= len(chars)
            or start < previous_end
            or start == previous_start
            or not isinstance(replacement, str)
            or (bold and edit["bold"] is not True)
        ):
            raise ValueError("use ordered nonoverlapping original Unicode code-point ranges")
        previous_start, previous_end = start, end
        if bold:
            if start == end:
                raise ValueError("select a nonempty range to bold")
            first, last = chars[start][1][0][0], chars[end - 1][1][-1][1]
            gaps, cursor = [], first
            for _, spans in chars[start:end]:
                for a, b in spans:
                    gaps.append(text[cursor:a])
                    cursor = b
            if any(re.search(r"[{}]|\\[A-Za-z]", gap) for gap in gaps):
                raise ValueError(
                    "bold range crosses an RTF group or control word; choose plain text in one group"
                )
            changes.append((first, last, "{\\b " + text[first:last] + "}"))
            continue
        encoded = rtf_encode(replacement)
        if current[start:end] == replacement:
            continue
        if not chars:
            raise ValueError(
                "supply a nonempty RTF cue to establish its style or record a residual"
            )
        anchor = chars[start][1][0][0] if start < len(chars) else chars[-1][1][-1][1]
        if replacement:
            changes.append((anchor, anchor, encoded))
        removed: list[tuple[int, int]] = []
        for _, spans in chars[start:end]:
            for a, b in spans:
                if removed and removed[-1][1] == a:
                    removed[-1] = (removed[-1][0], b)
                else:
                    removed.append((a, b))
        # Empty groups separate every removed chunk, including chunks after
        # retained style controls. Removing a control's delimiter must never
        # turn e.g. \b\par text into the different control \btext.
        changes.extend((a, b, "{}") for a, b in removed)
    for start, end, replacement in sorted(changes, reverse=True):
        text = text[:start] + replacement + text[end:]
    return text


def correct_rtf(doc: dict[str, Any], clip_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    spec_keys(spec, {"edits"}, {"edits"})
    edits, seen = spec["edits"], set()
    if not isinstance(edits, list) or not edits:
        raise ValueError("supply nonempty occurrence-specific RTF cue edits")
    result = copy.deepcopy(doc)
    frames = point_frames(closed_target(result, clip_id)[2], "caption")
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {"index", "expected", "replacements"}:
            raise ValueError("supply RTF edits as index, expected visible text and replacements")
        index = edit["index"]
        if type(index) is not int or not 0 <= index < len(frames) or index in seen:
            raise ValueError("select distinct existing RTF caption point indices")
        seen.add(index)
        value = frames[index]["value"]
        if value.get("textAttributes", "missing") is not None or not isinstance(
            edit["expected"], str
        ):
            raise ValueError("select native RTF-only caption text with null textAttributes")
        value["text"] = replace_rtf(value["text"], edit["expected"], edit["replacements"])
    return result


def inspect_rtf(doc: dict[str, Any], clip_id: int) -> list[dict[str, Any]]:
    require_native(doc)
    frames = point_frames(closed_target(doc, clip_id)[2], "caption")
    return [
        dict(index=i, text="".join(c for c, _ in rtf_characters(frame["value"]["text"])))
        for i, frame in enumerate(frames)
        if frame["value"]["text"].startswith(r"{\rtf")
    ]


def correct_words(
    doc: dict[str, Any], source_id: int, index: int, spec: dict[str, Any]
) -> dict[str, Any]:
    require_native(doc)
    result = copy.deepcopy(doc)
    correction_edits(
        spec, point_frames(transcription(result, source_id, index), "string"), words=True
    )
    return result


def set_transcription(
    doc: dict[str, Any], source_id: int, index: int, spec: dict[str, Any]
) -> dict[str, Any]:
    """Store externally recognized words as native source transcription points."""
    require_native(doc)
    spec_keys(spec, {"words", "replace"}, {"words"})
    if type(source_id) is not int or type(index) is not int:
        raise ValueError("select numeric source ID and zero-based source-track index")
    result = copy.deepcopy(doc)
    _, stream = audio_stream(result, dict(src=source_id, trackNumber=index))
    parameters = stream.setdefault("parameters", {})
    if not isinstance(parameters, dict):
        raise ValueError("inspect the source stream parameters before adding transcription")
    existing = stream.get("transcriptionSet") is True or "transcription" in parameters
    if existing and spec.get("replace") is not True:
        raise ValueError("the source already has transcription; pass replace: true to discard it")
    if "replace" in spec and type(spec["replace"]) is not bool:
        raise ValueError("replace must be a boolean")
    span = stream.get("range")
    rate = stream.get("editRate")
    if (
        not isinstance(span, list)
        or len(span) != 2
        or type(rate) is not int
        or rate <= 0
        or span[0] != 0
    ):
        raise ValueError("capture the audio stream range and editRate before adding words")
    bound = Fraction(span[1], rate) * RATE
    words = spec["words"]
    if not isinstance(words, list) or not words:
        raise ValueError("supply a nonempty words list")
    frames = []
    for word in words:
        if not isinstance(word, dict) or set(word) != {"text", "start"}:
            raise ValueError("each word needs exactly text and start")
        text, start = word["text"], word["start"]
        if not isinstance(text, str) or not text.strip() or any(c in text for c in "\r\n\x00"):
            raise ValueError("word text must be nonempty single-line text without NUL")
        if text.startswith("%GAP"):
            raise ValueError("word text cannot use the reserved native %GAP marker prefix")
        if isinstance(start, bool) or not isinstance(start, (int, float, str)):
            raise ValueError("word start must be rational source seconds")
        ticks = project.number(start) * RATE
        if ticks.denominator != 1 or not 0 <= ticks < bound:
            raise ValueError(f"word {text!r} must start on a whole tick inside the source audio")
        moment = int(ticks)
        frames.append({"endTime": moment, "time": moment, "value": text, "duration": 0})
    stream["transcriptionSet"] = True
    parameters["transcription"] = {"type": "string", "keyframes": frames}
    point_frames(parameters["transcription"], "string")
    return result


def closed_style_value(name: str, value: Any, *, requested: bool) -> None:
    if name == "fontName":
        if (
            not isinstance(value, str)
            or not value.strip()
            or (requested and value not in CLOSED_FONTS)
        ):
            raise ValueError("use an observed native closed-caption font choice")
    elif name == "fontSize":
        if type(value) is not int or value <= 0:
            raise ValueError("use a positive integer closed-caption font size")
    elif (
        not isinstance(value, list)
        or len(value) != 4
        or any(type(channel) is not int or not 0 <= channel <= 255 for channel in value)
    ):
        raise ValueError("use four integer RGBA bytes for closed-caption colors")


def set_style(doc: dict[str, Any], spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    spec_keys(spec, {"style"}, {"style"})
    requested = spec["style"]
    if not isinstance(requested, dict) or not requested or requested.keys() - CLOSED_STYLE_FIELDS:
        raise ValueError("supply nonempty supported global closed-caption style fields")
    timeline = doc.get("timeline")
    current = timeline.get("captionAttributes") if isinstance(timeline, dict) else None
    if not isinstance(current, dict):
        raise ValueError("capture native global captionAttributes before editing style")
    for name in requested:
        if name not in current:
            raise ValueError(
                "retain existing captionAttributes fields; no missing defaults are inserted"
            )
        closed_style_value(name, current[name], requested=False)
        closed_style_value(name, requested[name], requested=True)
    result = copy.deepcopy(doc)
    result["timeline"]["captionAttributes"].update(copy.deepcopy(requested))
    return result


def add_closed_owner(doc: dict[str, Any], clip_id: int) -> None:
    """Give plain audio without closed captions the empty native owner Add Captions creates.

    Camtasia Mac 2027.0.2 saved, reopened and rendered cues authored on this owner (PR #167).
    """
    _, owner = selected(doc, clip_id)
    if owner.get("_type") == "UnifiedMedia":
        owner = owner.get("audio")
    if not isinstance(owner, dict) or owner.get("_type") != "AMFile":
        return
    parameters = owner.setdefault("parameters", {})
    if isinstance(parameters, dict) and "captions" not in parameters:
        parameters["captions"] = {"type": "caption", "keyframes": []}


def set_cues(doc: dict[str, Any], clip_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    spec_keys(spec, {"clock", "cues"}, {"clock", "cues"})
    if spec["clock"] not in ("media", "timeline") or not isinstance(spec["cues"], list):
        raise ValueError("supply cue arrays and an explicit media or timeline clock")
    result = copy.deepcopy(doc)
    add_closed_owner(result, clip_id)
    physical, _, parameter = closed_target(result, clip_id)
    for frame in point_frames(parameter, "caption"):
        plain(frame["value"])
        if set(frame) != {"time", "duration", "endTime", "value"} or set(frame["value"]) != {
            "text",
            "textAttributes",
        }:
            raise ValueError(
                "preserve opaque per-point data with set-text; capture a plain replacement template"
            )
    _, owner, audio, ancestors = closed_clock(result, clip_id)
    bound, points, previous = capacity(result, audio), {0: ""}, Fraction(-1)
    for cue in spec["cues"]:
        if (
            not isinstance(cue, dict)
            or set(cue) != {"start", "end", "text"}
            or not isinstance(cue["text"], str)
            or not cue["text"]
            or "\x00" in cue["text"]
        ):
            raise ValueError("supply nonempty plain cue text with explicit start and end")
        plain(dict(text=cue["text"], textAttributes=None))
        begin, end = (project.number(cue[k]) * RATE for k in ("start", "end"))
        if spec["clock"] == "timeline":
            visible = closed_interval(Fraction(0), bound, owner, ancestors)
            if visible is None or begin < visible[0] or end > visible[1]:
                raise ValueError(
                    "place timeline cues inside the clip's visible window; "
                    "use the media clock to author cropped source cues"
                )
            begin, end = (closed_source_tick(p, owner, ancestors) for p in (begin, end))
        if (
            begin < 0
            or begin < previous
            or begin >= end
            or end > bound
            or begin.denominator != 1
            or end.denominator != 1
        ):
            raise ValueError(
                "supply ordered nonoverlapping cues within source bounds on exact media ticks"
            )
        points[begin.numerator], points[end.numerator] = cue["text"], ""
        previous = end
    parameter["keyframes"] = [
        dict(time=t, endTime=t, duration=0, value=dict(text=text, textAttributes=None))
        for t, text in sorted(points.items())
    ]
    attributes = result.get("timeline", {}).get("captionAttributes")
    if not isinstance(attributes, dict) or type(attributes.get("enabled")) is not bool:
        raise ValueError("capture native global captionAttributes before authoring cues")
    attributes["enabled"] = True
    # Identity is retained even when a caller selected the linked wrapper.
    if physical is not audio:
        raise ValueError("repair the caption's physical audio owner before replacing cues")
    return result


def placement_ticks(doc: dict[str, Any], seconds: Any, *, nested: bool) -> int:
    value = project.number(seconds)
    if value < 0 and not nested:
        raise ValueError("use nonnegative root placement; signed starts require a parent Group")
    return hotspots.ticks(doc, exact(abs(value))) * (-1 if value < 0 else 1)


def caption_lane_fit(
    doc: dict[str, Any],
    track: dict[str, Any],
    owner: dict[str, Any],
    ancestors: list[dict[str, Any]],
) -> None:
    collisions = project.native_lane_collisions(doc)
    if collisions:
        raise ValueError("resolve overlapping caption clips: " + collisions[0])
    if ancestors:
        start, duration = (project.number(owner[k]) for k in ("start", "duration"))
        for other in track["medias"]:
            if other is owner:
                continue
            left = project.number(other.get("start"))
            right = left + project.number(other.get("duration"))
            if max(start, left) < min(start + duration, right):
                raise ValueError(
                    "keep the edited Group caption clip and its lane siblings nonoverlapping"
                )
    for transition in transitions.transition_list(track):
        transitions.check_fit(track, transition, transition)


def retime(doc: dict[str, Any], clip_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    keys = {"start", "duration", "media_start", "scalar"}
    spec_keys(spec, keys | {"clock"}, keys)
    if "clock" in spec and spec["clock"] != "parent":
        raise ValueError("use explicit clock parent for Group-child retiming")
    _, _, audio, ancestors = closed_clock(doc, clip_id)
    if ancestors and spec.get("clock") != "parent":
        raise ValueError("set clock parent to retime a Group child in its immediate parent clock")
    key = "captionData" if audio["_type"] == "Caption" else "captions"
    parameters = audio.get("parameters", {})
    if not isinstance(parameters, dict):
        raise ValueError("inspect native audio/caption parameter objects before retiming")
    map_captions(doc, clip_id, closed_only=bool(ancestors) and key in parameters)
    result = copy.deepcopy(doc)
    track, owner, audio, ancestors = closed_clock(result, clip_id)
    start = placement_ticks(result, spec["start"], nested=bool(ancestors))
    duration, media_start = (hotspots.ticks(result, spec[k]) for k in ("duration", "media_start"))
    scalar = project.number(spec["scalar"])
    visual = owner is not audio or (
        owner.get("_type") == "StitchedMedia" and owner["medias"][0]["_type"] == "UnifiedMedia"
    )
    if visual:
        require_frame_grid(result, dict(start=start, duration=duration, mediaStart=media_start))
    streams = [audio] if owner is audio else [audio, owner["video"]]
    if (
        duration <= 0
        or scalar <= 0
        or any(
            media_start + Fraction(duration) / scalar > capacity(result, child) for child in streams
        )
    ):
        raise ValueError(
            "use positive duration/inverse speed and a consumed interval within every selected stream's source bounds"
        )
    media_duration = exact(Fraction(duration) / scalar)
    if visual:
        require_frame_grid(result, dict(mediaDuration=media_duration))
    nodes = [owner] if owner is audio else [owner, owner["video"], audio]
    for node in nodes:
        if (
            node.get("effects", [])
            or node.get("animationTracks", {})
            or node.get("leftEdgeMods")
            or node.get("rightEdgeMods")
        ):
            raise ValueError(
                "capture a separate retiming contract for effected/animated caption owners"
            )
        node.update(
            start=start,
            duration=duration,
            mediaStart=media_start,
            mediaDuration=media_duration,
            scalar=exact(scalar),
        )
    caption_lane_fit(result, track, owner, ancestors)
    return result


def dynamic_display(
    doc: dict[str, Any], clip_id: int
) -> tuple[str, dict[str, Any], dict[str, Any]]:
    require_native(doc)
    path, owner = selected(doc, clip_id)
    definition = owner.get("def")
    if (
        owner.get("_type") != "Callout"
        or not isinstance(definition, dict)
        or definition.get("modifier") != "dynamicCaption"
    ):
        raise ValueError(
            "select a saved native dynamic-caption display, separately from its source words"
        )
    return path, owner, definition


def copy_block_transition(
    doc: dict[str, Any], clip_id: int, template: dict[str, Any], template_id: int
) -> dict[str, Any]:
    _, _, source = dynamic_display(template, template_id)
    project.require_same_authoring_build(doc, template)
    result = copy.deepcopy(doc)
    _, _, target = dynamic_display(result, clip_id)
    name = BLOCK_TRANSITION_NAME
    if not isinstance(source.get(name), str) or not isinstance(target.get(name), str):
        raise ValueError("capture existing bare native caption block-transition names")
    target[name] = source[name]
    return result


def set_display(doc: dict[str, Any], clip_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    require_native(doc)
    keys = {"start", "duration", "definition", "rich", "clock"}
    spec_keys(spec, keys, set())
    if not spec.keys() - {"schema_version", "clock"}:
        raise ValueError("name a display bound, existing definition control or existing rich style")
    result = copy.deepcopy(doc)
    if "clock" in spec and spec["clock"] != "parent":
        raise ValueError("use explicit clock parent for Group display bounds")
    path, owner, definition = dynamic_display(result, clip_id)
    if "start" in spec or "duration" in spec:
        track, ancestors = caption_context(result, path)
        if ancestors and spec.get("clock") != "parent":
            raise ValueError("set clock parent to bound a display in its immediate Group clock")
        if (
            project.number(owner.get("mediaStart")) != 0
            or project.number(owner.get("scalar")) != 1
            or owner.get("effects", [])
            or owner.get("animationTracks", {})
            or owner.get("leftEdgeMods")
            or owner.get("rightEdgeMods")
        ):
            raise ValueError(
                "bound a clean scalar-one untrimmed display; capture other clocks first"
            )
        if "start" in spec:
            owner["start"] = placement_ticks(result, spec["start"], nested=bool(ancestors))
        if "duration" in spec:
            duration = hotspots.ticks(result, spec["duration"])
            if duration <= 0:
                raise ValueError("use a positive native display duration")
            owner.update(duration=duration, mediaDuration=duration)
        require_frame_grid(result, dict(start=owner.get("start"), duration=owner.get("duration")))
        caption_lane_fit(result, track, owner, ancestors)
    if "definition" in spec:
        changes = spec["definition"]
        if (
            not isinstance(changes, dict)
            or not changes
            or changes.keys() - (DISPLAY_NUMBERS | {BLOCK_TRANSITION_NAME})
        ):
            raise ValueError("name supported existing native dynamic display definition controls")
        for name, value in changes.items():
            if name == BLOCK_TRANSITION_NAME:
                if not isinstance(value, str) or (value and value not in TRANSITION_NAMES):
                    raise ValueError(
                        'use "" or a verified name from captions.TRANSITION_NAMES for the '
                        "block transition; Grow, RadialBlur and unknown names render as Fade"
                    )
                if not isinstance(definition.get(name), str):
                    raise ValueError(
                        "select a native display with an existing bare block-transition name"
                    )
                definition[name] = value
                continue
            number = project.number(value)
            if (
                (name.endswith(("-enabled", "-sentence", "-reverse")) and number not in (0, 1))
                or (("-color-" in name or name.endswith("-opacity")) and not 0 <= number <= 1)
                or (
                    name.endswith(
                        (
                            "-duration",
                            "-corner-radius",
                            "-extra-size",
                            "-transition-time",
                            "-glow-radius",
                        )
                    )
                    and number < 0
                )
            ):
                raise ValueError("use the observed native range for " + name)
            effects.patch_parameter(definition, name, value)
    if "rich" in spec:
        changes = spec["rich"]
        if not isinstance(changes, dict) or not changes or changes.keys() - DISPLAY_RICH_FIELDS:
            raise ValueError("name supported existing rich display controls")
        attributes, text = definition.get("textAttributes"), definition.get("text")
        if (
            not isinstance(attributes, dict)
            or attributes.get("type") != "textAttributeList"
            or not isinstance(text, str)
        ):
            raise ValueError("capture the native placeholder and rich display font representation")
        frames = attributes.get("keyframes")
        if (
            not isinstance(frames, list)
            or len(frames) != 1
            or not isinstance(frames[0], dict)
            or any(
                type(frames[0].get(k)) is not int or frames[0][k] != 0
                for k in ("time", "duration", "endTime")
            )
            or not isinstance(frames[0].get("value"), list)
        ):
            raise ValueError("capture a static native display rich frame before styling")
        length = len(text.encode("utf-8"))
        for name, value in changes.items():
            runs = [r for r in frames[0]["value"] if isinstance(r, dict) and r.get("name") == name]
            if (
                len(runs) != 1
                or runs[0].get("valueType") != annotations.RICH_TYPES[name]
                or type(runs[0].get("rangeStart")) is not int
                or runs[0]["rangeStart"] != 0
                or type(runs[0].get("rangeEnd")) is not int
            ):
                raise ValueError("select one full-placeholder native rich property: " + name)
            run = runs[0]
            if name in DISPLAY_DECORATIONS:
                if not length or any(
                    type(v) is not int or v not in (0, 1) for v in (value, run.get("value"))
                ):
                    raise ValueError(
                        "capture existing native 0/1 caption flags and supply integer 0 or 1: "
                        + name
                    )
                if run["rangeEnd"] != length:
                    if (
                        run["rangeEnd"] != 1
                        or run["value"] != 0
                        or len(text[0].encode("utf-8")) != 1
                    ):
                        raise ValueError("capture a full-placeholder caption decoration: " + name)
                    if value == 1:
                        run["rangeEnd"] = length
                run["value"] = value
            else:
                prefix = name in NATIVE_PREFIX_FIELDS and (text, run["rangeEnd"]) == ("ABC", 1)
                if (run["rangeEnd"] != length and not prefix) or (
                    name in DISPLAY_FONT_STYLES and not length
                ):
                    raise ValueError(
                        "select one full-placeholder or native ABC prefix rich property: " + name
                    )
                if name in DISPLAY_FONT_STYLES:
                    annotations.rich_value(name, run.get("value"))
                run["value"] = annotations.rich_value(name, value)
    return result


def mapped_holds(
    frames: list[dict[str, Any]],
    owner: dict[str, Any],
    bound: Fraction,
    *,
    words: bool,
    ancestors: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    duration, media_start, scalar = (
        project.number(owner[k]) for k in ("duration", "mediaStart", "scalar")
    )
    limit = media_start + duration / scalar
    if limit > bound:
        raise ValueError("repair the caption owner's consumed interval beyond source bounds")
    result = []
    for index, frame in enumerate(frames):
        # A selected source trim omits earlier dynamic word onsets. Ancestor
        # cropping instead carries a hold already active inside that Group.
        if words and frame["time"] < media_start:
            continue
        begin = max(Fraction(frame["time"]), media_start)
        end = min(Fraction(frames[index + 1]["time"]) if index + 1 < len(frames) else bound, limit)
        if begin >= end:
            continue
        mapped = closed_interval(begin, end, owner, ancestors or [])
        if mapped is None:
            continue
        left, right = mapped
        result.append(
            dict(
                index=index,
                value=frame["value"] if words else frame["value"]["text"],
                sourceTime=frame["time"],
                timelineStartTicks=exact(left),
                timelineEndTicks=exact(right),
                timelineStartSeconds=str(left / RATE),
                timelineEndSeconds=str(right / RATE),
            )
        )
    return result


def map_captions(doc: dict[str, Any], clip_id: int, *, closed_only: bool = False) -> dict[str, Any]:
    require_native(doc)
    _, owner, audio, ancestors = closed_clock(doc, clip_id)
    bound, result = capacity(doc, audio), dict(clipId=owner["id"], clock=RATE)
    sources = (
        [
            child["audio"] if child["_type"] == "UnifiedMedia" else child
            for child in stitched_children(doc, audio)
            if child["_type"] != "ScreenIMFile"
        ]
        if audio["_type"] == "StitchedMedia"
        else [audio]
    )
    offsets = []
    for child in sources:
        ticks = audio_offset(doc, child)
        if ticks:
            offsets.append(
                dict(
                    audioClipId=child["id"],
                    sourceId=child["src"],
                    sourceTrack=child["trackNumber"],
                    samples=exact(project.number(child["attributes"]["sourceFileOffset"])),
                    sampleRate=exact(project.number(audio_stream(doc, child)[1]["sampleRate"])),
                    ticks=exact(ticks),
                )
            )
    if offsets:
        result["audioFileOffsets"] = offsets
    key = "captionData" if audio["_type"] == "Caption" else "captions"
    parameters = audio.get("parameters", {})
    if not isinstance(parameters, dict):
        raise ValueError("inspect native audio/caption parameter objects")
    result["closed"] = (
        mapped_holds(
            point_frames(parameters[key], "caption"),
            owner,
            bound,
            words=False,
            ancestors=ancestors,
        )
        if key in parameters
        else []
    )
    if closed_only:
        if key not in parameters:
            raise ValueError("select saved closed captions before requesting closed-only mapping")
        result.update(scope="closed", ancestors=[group["id"] for group in ancestors])
        return result
    recognized = False
    if ancestors:
        result["ancestors"] = [group["id"] for group in ancestors]
    if audio["_type"] == "StitchedMedia":
        result["words"], result["displayWords"], recognized = stitched_word_holds(
            doc, owner, bound, ancestors
        )
    elif audio["_type"] == "AMFile":
        source, stream = audio_stream(doc, audio)
        if stream.get("transcriptionSet") is True:
            require_native(doc)
            result["words"] = mapped_holds(
                point_frames(transcription(doc, source["id"], audio["trackNumber"]), "string"),
                owner,
                bound,
                words=True,
                ancestors=ancestors,
            )
            recognized = True
        else:
            result["words"] = []
    if key not in parameters and not recognized:
        raise ValueError("select saved closed captions or actual recognized source transcription")
    return result


def stitched_word_holds(
    doc: dict[str, Any],
    owner: dict[str, Any],
    bound: Fraction,
    ancestors: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], bool]:
    """Keep speech timing distinct from the observed final-child display clock.

    Mac 2026.2.4 applies an additional owner-local scalar to the final child's
    displayed word onsets, rebased at the selected parent trim when it enters
    that child. A final frozen child adds no onsets or projection. Outer Group
    speed does not cause this projection. The source word map remains in the
    ordinary audio clock. Both clocks then hold through
    the stitch and compose the owner's/ancestors' crop, placement and speed.
    """
    frames, origins, display_frames, display_origins = [], [], [], []
    recognized = False
    children = stitched_children(doc, owner)
    trim, scalar = (project.number(owner[k]) for k in ("mediaStart", "scalar"))
    anchor = max(project.number(children[-1]["start"]), trim)
    for child in children:
        if child["_type"] == "ScreenIMFile":
            continue
        audio = child["audio"] if child["_type"] == "UnifiedMedia" else child
        source, stream = audio_stream(doc, audio)
        if stream.get("transcriptionSet") is not True:
            continue
        recognized = True
        start, duration, inpoint = (
            project.number(child[k]) for k in ("start", "duration", "mediaStart")
        )
        points = point_frames(transcription(doc, source["id"], audio["trackNumber"]), "string")
        for index, point in enumerate(points):
            if not inpoint <= point["time"] < inpoint + duration:
                continue
            time = start + point["time"] - inpoint
            frames.append(dict(time=time, value=point["value"]))
            origins.append(
                dict(
                    index=index,
                    sourceTime=point["time"],
                    stitchTime=exact(time),
                    sourceClipId=child["id"],
                    audioClipId=audio["id"],
                    sourceId=source["id"],
                    sourceTrack=audio["trackNumber"],
                )
            )
            if time >= trim:
                displayed = anchor + (time - anchor) * scalar if child is children[-1] else time
                display_frames.append(dict(time=displayed, value=point["value"]))
                display_origins.append(origins[-1])

    def holds(
        points: list[dict[str, Any]], provenance: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        rows = mapped_holds(points, owner, bound, words=True, ancestors=ancestors)
        for row in rows:
            row.update(provenance[row["index"]])
        return rows

    return holds(frames, origins), holds(display_frames, display_origins), recognized


def inventory(doc: dict[str, Any]) -> dict[str, Any]:
    closed, words, displays, audio_uses = [], [], [], []
    clips = hotspots.clips(doc)
    linked_audio = {path + "/audio" for path, node in clips if node.get("_type") == "UnifiedMedia"}
    for path, owner in clips:
        audio = owner.get("audio") if owner.get("_type") == "UnifiedMedia" else owner
        if isinstance(audio, dict) and audio.get("_type") == "AMFile" and path not in linked_audio:
            parents = sorted(
                [(p, n) for p, n in clips if path.startswith(p + "/")],
                key=lambda item: len(item[0]),
                reverse=True,
            )
            audio_uses.append(
                dict(
                    clipId=owner.get("id"),
                    audioClipId=audio.get("id"),
                    ownerType=owner.get("_type"),
                    path=path,
                    sourceId=audio.get("src"),
                    sourceTrack=audio.get("trackNumber"),
                    sourceFileOffset=copy.deepcopy(
                        audio.get("attributes", {}).get("sourceFileOffset", 0)
                    )
                    if isinstance(audio.get("attributes", {}), dict)
                    else None,
                    clocks={k: owner.get(k) for k in effects.CLOCK_FIELDS},
                    containers=[
                        dict(clipId=n.get("id"), ownerType=n.get("_type")) for _, n in parents
                    ],
                )
            )
        parameters = owner.get("parameters", {})
        if isinstance(parameters, dict):
            for key in ("captions", "captionData"):
                if key in parameters:
                    closed.append(
                        dict(
                            clipId=owner.get("id"),
                            ownerType=owner.get("_type"),
                            path=project.pointer(project.pointer(path, "parameters"), key),
                            parameter=parameters[key],
                        )
                    )
        definition = owner.get("def")
        if isinstance(definition, dict) and definition.get("modifier") == "dynamicCaption":
            displays.append(
                dict(
                    clipId=owner.get("id"),
                    path=path,
                    definition=definition,
                    clocks={k: owner.get(k) for k in effects.CLOCK_FIELDS},
                )
            )
    sources = doc.get("sourceBin", [])
    if not isinstance(sources, list) or any(not isinstance(s, dict) for s in sources):
        raise ValueError("inspect the native sourceBin array before caption inventory")
    for source in sources:
        streams = source.get("sourceTracks", [])
        if not isinstance(streams, list) or any(not isinstance(s, dict) for s in streams):
            raise ValueError("inspect native sourceTracks arrays before caption inventory")
        for index, stream in enumerate(streams):
            parameters = stream.get("parameters", {})
            if isinstance(parameters, dict) and "transcription" in parameters:
                words.append(
                    dict(
                        sourceId=source.get("id"),
                        sourceTrack=index,
                        streamEditRate=stream.get("editRate"),
                        transcriptionSet=stream.get("transcriptionSet"),
                        parameter=parameters["transcription"],
                    )
                )
    timeline = doc.get("timeline")
    return dict(
        closed=closed,
        transcriptions=words,
        audioUses=audio_uses,
        displays=displays,
        captionAttributes=copy.deepcopy(
            timeline.get("captionAttributes") if isinstance(timeline, dict) else None
        ),
    )


def sidecar_timestamp(milliseconds: int, separator: str) -> str:
    seconds, ms = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{separator}{ms:03d}"


def parse_sidecar_timestamp(timestamp: str, *, srt: bool) -> Fraction:
    hours = r"([0-9]{2,}):" if srt else r"(?:([0-9]{2,}):)?"
    separator = "," if srt else r"\."
    match = re.fullmatch(
        hours + r"([0-5][0-9]):([0-5][0-9])" + separator + r"([0-9]{3})", timestamp
    )
    if match is None:
        raise ValueError("use valid millisecond timestamps without cue settings")
    hour, minute, second, millisecond = match.groups()
    return (
        int(hour or "0") * 3600 + int(minute) * 60 + int(second) + Fraction(int(millisecond), 1000)
    )


def load_sidecar_cues(path: Path) -> dict[str, Any]:
    path = path.expanduser()
    suffix = path.suffix.lower()
    if suffix not in (".srt", ".vtt"):
        raise ValueError(f"{path}: choose a .srt or .vtt cue file")
    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}: save the cue file as UTF-8") from exc
    srt = suffix == ".srt"
    blocks = re.split(r"\n[ \t]*\n(?:[ \t]*\n)*", content.rstrip("\n"))
    if not srt:
        header = blocks.pop(0)
        if not re.fullmatch(r"WEBVTT(?:[ \t][^\n]*)?", header) or "-->" in header:
            raise ValueError(f"{path}: use a WEBVTT header followed by a blank line before cues")

    cues = []
    for block in blocks:
        if not block.strip():
            continue
        first, *lines = block.split("\n")
        label = f"{path}: cue {len(cues) + 1}"
        if not srt and re.match(r"^(?:NOTE|STYLE|REGION)(?:[ \t]|$)", first):
            raise ValueError(f"{label}: remove WebVTT NOTE, STYLE, and REGION blocks")
        if srt and not re.fullmatch(r"[0-9]+", first.strip()):
            raise ValueError(f"{label}: start each SRT cue with a numeric index")
        if not srt and "-->" in first:
            lines.insert(0, first)
        if not lines or len(times := re.split(r"[ \t]+-->[ \t]+", lines[0].strip())) != 2:
            raise ValueError(f"{label}: separate the start and end timestamps with ' --> '")
        try:
            begin, end = (parse_sidecar_timestamp(time, srt=srt) for time in times)
        except ValueError as exc:
            raise ValueError(f"{label}: {exc}") from exc
        text = "\n".join(lines[1:])
        # WebVTT cue text cannot contain "-->"; SRT text can, since its timing line is separate.
        if (srt and re.search(r"<[^>\n]*>|\{\\", text)) or (
            not srt and ("<" in text or "-->" in text)
        ):
            raise ValueError(f"{label}: remove caption tags and positioning or styling overrides")
        text = re.sub(
            r"&(?:amp|lt|gt|nbsp|lrm|rlm|#123|#125);", lambda match: html.unescape(match[0]), text
        )
        if not text.strip() or "\x00" in text:
            raise ValueError(f"{label}: supply nonempty plain cue text without NUL characters")
        cues.append(dict(start=exact(begin), end=exact(end), text=text))
    return dict(schema_version=1, clock="timeline", cues=cues)


def export_sidecar(
    doc: dict[str, Any], output: Path, format_name: str, start: Fraction, duration: Fraction | None
) -> dict[str, Any]:
    output = output.expanduser()
    if not output.parent.is_dir():
        raise ValueError(
            f"--output directory {output.parent} does not exist or is not a directory; "
            "create it or choose an existing directory"
        )
    require_native(doc)
    root_tracks(doc)
    first = export.ticks(start, RATE, "start")
    last = None
    if duration is not None:
        span = export.ticks(duration, RATE, "duration")
        if span == 0:
            raise ValueError("--duration must be positive")
        last = first + span
    if output.suffix.lower() != f".{format_name}":
        raise ValueError(f"--output must name a .{format_name} file")

    cues = []
    for row in inventory(doc)["closed"]:
        kind = row["ownerType"]
        if kind not in ("Caption", "AMFile", "StitchedMedia") or not row["path"].endswith(
            "/captionData" if kind == "Caption" else "/captions"
        ):
            continue
        for cue in map_captions(doc, row["clipId"], closed_only=True)["closed"]:
            left = max(project.number(cue["timelineStartTicks"]), first)
            right = project.number(cue["timelineEndTicks"])
            if last is not None:
                right = min(right, last)
            if left < right and cue["value"]:
                cues.append((left - first, right - first, cue["value"]))

    srt = format_name == "srt"
    separator = "," if srt else "."
    milliseconds_per_tick = Fraction(1000, RATE)
    blocks = []
    for left, right, value in sorted(cues, key=lambda cue: (cue[0], cue[1])):
        # Round to nearest millisecond with half ties toward the next millisecond.
        begin = int(left * milliseconds_per_tick + Fraction(1, 2))
        end = int(right * milliseconds_per_tick + Fraction(1, 2))
        if begin == end:
            continue
        text = value.lstrip("\ufeff \t\r\n")
        if text.startswith(r"{\rtf"):
            value = "".join(char for char, _ in rtf_characters(text))
        lines = [
            html.escape(line, quote=False)
            for line in value.replace("\x00", "\ufffd").splitlines()
            if line.strip()
        ]
        if not lines:
            continue
        if srt:
            # Some SubRip readers interpret brace-delimited styling overrides.
            lines = [line.replace("{", "&#123;").replace("}", "&#125;") for line in lines]
        timing = f"{sidecar_timestamp(begin, separator)} --> {sidecar_timestamp(end, separator)}"
        prefix = [str(len(blocks) + 1)] if srt else []
        blocks.append("\n".join([*prefix, timing, *lines]) + "\n\n")
    content = ("" if srt else "WEBVTT\n\n") + "".join(blocks)
    data = (content.replace("\n", "\r\n") if srt else content).encode("utf-8")
    with tempfile.TemporaryDirectory(prefix=".camtasia-sidecar-", dir=output.parent) as temp:
        partial = Path(temp) / output.name
        partial.write_bytes(data)
        try:
            os.link(partial, output)
        except FileExistsError:
            raise ValueError(f"{output} exists; choose a new output path") from None
    return dict(
        format=format_name,
        output=str(output),
        outputSha256=project.digest(data),
        cueCount=len(blocks),
        nativeVerified=False,
    )


def main(argv: list[str] | None = None) -> int:
    parser = JsonHelpParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in (
        "inspect",
        "map",
        "set-text",
        "rtf-text",
        "set-rtf-text",
        "set-cues",
        "correct-words",
        "set-transcription",
        "retime",
        "set-display",
        "copy-block-transition",
        "set-style",
        "sequence-scenes",
    ):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        if name not in (
            "inspect",
            "correct-words",
            "set-transcription",
            "set-style",
            "sequence-scenes",
        ):
            command.add_argument("--clip-id", type=int, required=True)
        if name in ("correct-words", "set-transcription"):
            command.add_argument("--source-id", type=int, required=True)
            command.add_argument("--source-track", type=int, required=True)
        if name == "map":
            command.add_argument("--closed-only", action="store_true")
        if name not in ("inspect", "map", "rtf-text"):
            if name == "copy-block-transition":
                command.add_argument("--template-project", type=Path, required=True)
                command.add_argument("--template-clip-id", type=int, required=True)
            elif name == "set-cues":
                cue_input = command.add_mutually_exclusive_group(required=True)
                cue_input.add_argument("--spec", type=Path)
                cue_input.add_argument("--cues", type=Path)
            else:
                command.add_argument("--spec", type=Path, required=True)
            command.add_argument("--output", type=Path, required=True)
    sidecar = commands.add_parser("sidecar", help="export explicit closed-caption cues")
    sidecar.add_argument("project", type=Path)
    sidecar.add_argument("--format", choices=("srt", "vtt"), required=True)
    sidecar.add_argument("--output", type=Path, required=True)
    sidecar.add_argument("--start", default="0", metavar="SECONDS")
    sidecar.add_argument("--duration", metavar="SECONDS")
    args = parser.parse_args(argv)
    try:
        doc, raw = project.load(args.project)
        report: dict[str, Any] = dict(
            schema_version=1, owner="camtasia-captions", ok=True, projectSha256=project.digest(raw)
        )
        if args.command == "inspect":
            report.update(inventory(doc))
        elif args.command == "map":
            report["mapping"] = map_captions(doc, args.clip_id, closed_only=args.closed_only)
        elif args.command == "rtf-text":
            report["cues"] = inspect_rtf(doc, args.clip_id)
        elif args.command == "sidecar":
            report.update(
                export_sidecar(
                    doc,
                    args.output,
                    args.format,
                    project.number(args.start),
                    project.number(args.duration) if args.duration is not None else None,
                )
            )
        else:
            if args.command == "copy-block-transition":
                template, template_raw = project.load(args.template_project)
                candidate = copy_block_transition(
                    doc, args.clip_id, template, args.template_clip_id
                )
                report["templateSha256"] = project.digest(template_raw)
            else:
                spec = (
                    load_sidecar_cues(args.cues)
                    if args.command == "set-cues" and args.cues is not None
                    else project.load(args.spec)[0]
                )
                if args.command == "correct-words":
                    candidate = correct_words(doc, args.source_id, args.source_track, spec)
                elif args.command == "set-transcription":
                    candidate = set_transcription(doc, args.source_id, args.source_track, spec)
                elif args.command == "set-style":
                    candidate = set_style(doc, spec)
                elif args.command == "sequence-scenes":
                    candidate = sequence_scenes(doc, spec)
                else:
                    operation = {
                        "set-text": correct_text,
                        "set-rtf-text": correct_rtf,
                        "set-cues": set_cues,
                        "retime": retime,
                        "set-display": set_display,
                    }[args.command]
                    candidate = operation(doc, args.clip_id, spec)
            report.update(inventory(candidate))
            report.update(
                output=str(args.output),
                written=hotspots.stage(args.project, args.output, candidate),
                candidateSha256=project.digest(project.encode_document(candidate)),
                changed=candidate != doc,
                nativeVerified=False,
            )
        print(json.dumps(report, ensure_ascii=False))
        return 0
    except (OSError, ValueError) as exc:
        print(json.dumps(dict(ok=False, error=str(exc)), ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
