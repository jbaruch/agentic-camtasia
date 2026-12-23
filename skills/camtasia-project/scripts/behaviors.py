#!/usr/bin/env python3
"""Construct from native templates and edit existing Mac behavior phase controls.

inspect PROJECT lists GenericBehaviorEffect instances and stable optional tokens.
add PROJECT --clip-id ID --behavior NAME --template-project TEMPLATE
--template-clip-id ID [--template-effect-token TOKEN] --output CANDIDATE copies
one complete same-build saved behavior. It requires matching visual owner kinds,
linked layout, project rate and all complete owner clocks. No outer interval or
phase retiming is inferred. Linked copies receive a fresh stable effectIndex;
direct copies retain native metadata and refuse ambiguous repeated identities.
Selected reset companions are copied without overwriting conflicting defaults.
The added behavior becomes the wrapper/direct owner's last-applied name.

copy-phase PROJECT --clip-id ID --behavior NAME --phase in|center|out
--template-project TEMPLATE --template-clip-id ID [--effect-token TOKEN]
[--template-effect-token TOKEN] --output CANDIDATE replaces one complete phase
from an existing same-name native behavior. Native style, timing, parameters,
integer point frames and opaque phase data copy together, including none phases.
Owner kinds, linked layouts, edit rate, complete owner clocks and behavior outer
intervals must match; no clock conversion or style-name constructor is inferred.
Target tokens, bypass, reset companions, other phases and unrelated payload
survive. Donor owner/effect metadata and reset companions are not imported.

set PROJECT --clip-id ID --behavior NAME [--effect-token TOKEN] --spec SPEC
--output CANDIDATE edits existing phase timing/static parameters and/or bypass.
remove uses that selector without a spec and leaves all other tokens unchanged.
Spec schema_version 1 accepts bypassed (boolean) and phases (in/center/out maps).
Each phase map accepts attributes and/or parameters, naming existing fields.
TICK_ATTRIBUTES are entered as rational seconds and compiled to exact project
ticks. secondsPerLoop is positive rational seconds; numberOfLoops is an integer
at least -1 (the observed indefinite-loop sentinel). No UI speed percentage or
per-character total duration is inferred. Other selectors, dimensionless overlap,
phase identifiers, structured/animated parameters and unrelated data survive.
Only named supported timing attributes and static scalar parameters are patched.
Inactive none phases are preserved and cannot be edited into active phases.

NAMES and PHASE_NAMES own the exact observed outer/phase identifiers, separately.
Edits require a verified Mac format-10 build and visual owners in OWNERS.
Mirrored controls/tokens and complete owner clocks must agree; audio is untouched.
Direct moving/frozen recordings and stitched parents retain cursor data, child
clocks, virtual holds and source selection. Their complete native behavior
intervals are copied, not retimed: moving/stitched outer origins can follow
source in-points, while held recordings use local zero. Root and Group-contained
linked moving ScreenVMFile recordings share verified wrapper/video mirrors and
preserve their same-source AMFile. The constructor_owners opt-in guard in
effects owns their complete clock, source/audio and stable-token checks.
Group ancestors retain their timing, geometry, effects and layer arrangement.
Copy-phase and set support root linked A/V stitches with one parent behavior
interval in the virtual stitch clock. Set also supports a root frame extension:
a same-source ScreenVMFile/AMFile pair followed by a silent same-source
ScreenIMFile whose hold the parent end bounds; copy-phase refuses it. Other held
and nested stitches are refused.
No recording/freeze/stitch constructor is inferred. Hidden
stitched descendants are refused; select their independently verified parent.
A redundant static-double zero-point frame reproduces a 2025 parser hazard;
this helper also refuses that unsupported shape in a 2026 template, without
claiming a 2026 crash. No vendor preset, shader, media or resource is copied.

Existing native owner reset fields survive. A first entry/exit duration edit
seeds its observed default-Speed-NAME companion from the prior duration. Linked
moving recordings convert that prior source duration through inverse
speed to integral timeline reset ticks; fractional reset ticks require a native
capture. Existing reset companions survive unchanged. Edits
with differing unrecorded phase defaults refuse instead of choosing one reset.
Other attribute controls do not manufacture reset descriptors; retain native
reset companions when the requested reset behavior matters.

No editor/input/media is written. Staging is exclusive or an identical no-op;
follow project diff/validate/apply and matching native save/reopen/export.
JSON stdout schema_version 1 owner camtasia-behaviors reports hashes, inventory,
changed/written and nativeVerified false. Exit 0 success, 1 input/I/O refusal,
2 CLI syntax (JSON stderr). Help emits the same owner/version with ok true
and a formatted help string. Native acceptance
and correct per-glyph layout remain separate from these structural checks.
"""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
import sys
from typing import Any, NoReturn

import effects
import hotspots
import project

OWNERS = frozenset(
    {"VMFile", "IMFile", "Callout", "Group", "ScreenVMFile", "ScreenIMFile", "StitchedMedia"}
)

NAMES = frozenset(
    {
        "drifting",
        "explode",
        "fade",
        "flyIn",
        "jumpAndFall",
        "popUp",
        "pulsating",
        "reveal",
        "scale",
        "shifting",
        "sliding",
        "tremble",
        "wiggle",
    }
)
PHASE_NAMES = {
    "in": frozenset(
        {
            "drifting",
            "implode",
            "fadeIn",
            "flyIn",
            "bounceIn",
            "hinge",
            "grow",
            "reveal",
            "shifting",
            "sliding",
            "none",
        }
    ),
    "center": frozenset(
        {
            "drifting",
            "none",
            "jump",
            "popUp",
            "pulsate",
            "reveal",
            "shifting",
            "fading",
            "tremble",
            "wiggle",
        }
    ),
    "out": frozenset(
        {
            "drifting",
            "explode",
            "fadeOut",
            "flyOut",
            "drop",
            "hinge",
            "shrink",
            "reveal",
            "shifting",
            "sliding",
            "none",
        }
    ),
}
TICK_ATTRIBUTES = frozenset(
    {"suggestedDurationPerCharacter", "offsetBetweenCharacters", "delayBetweenLoops"}
)
PHASE_ATTRIBUTES = {
    "in": frozenset({"suggestedDurationPerCharacter", "offsetBetweenCharacters"}),
    "center": frozenset(
        {"offsetBetweenCharacters", "secondsPerLoop", "numberOfLoops", "delayBetweenLoops"}
    ),
    "out": frozenset({"suggestedDurationPerCharacter", "offsetBetweenCharacters"}),
}
CONTROLS = ("_type", "effectName", "bypassed", "start", "duration", "in", "center", "out")


class JsonArgumentParser(argparse.ArgumentParser):
    def format_help(self) -> str:
        return (
            json.dumps(
                dict(
                    schema_version=1,
                    owner="camtasia-behaviors",
                    ok=True,
                    help=super().format_help(),
                ),
                ensure_ascii=False,
            )
            + "\n"
        )

    def error(self, message: str) -> NoReturn:
        self.exit(2, json.dumps(dict(ok=False, error=message), ensure_ascii=False) + "\n")


def require_native(doc: dict[str, Any]) -> None:
    if not project.is_native_format10(doc):
        raise ValueError("use a verified Camtasia Mac format-10 behavior contract")
    if project.number(doc.get("editRate")) <= 0:
        raise ValueError("repair the positive project edit rate before behavior edits")


def validate_behavior(behavior: dict[str, Any]) -> None:
    name = behavior.get("effectName")
    if (
        not isinstance(name, str)
        or name not in NAMES
        or behavior.get("_type") != "GenericBehaviorEffect"
    ):
        raise ValueError(
            "select an observed outer behavior from NAMES; phase names are not outer names"
        )
    if type(behavior.get("bypassed")) is not bool:
        raise ValueError("inspect the native behavior bypass representation")
    if project.number(behavior.get("start")) < 0 or project.number(behavior.get("duration")) <= 0:
        raise ValueError("capture a positive native behavior interval before editing")
    effects.token_of(behavior)
    for phase, names in PHASE_NAMES.items():
        data = behavior.get(phase)
        if not isinstance(data, dict) or not isinstance(data.get("attributes"), dict):
            raise ValueError(
                "preserve complete native behavior phases and their attributes: " + phase
            )
        if (
            not isinstance(data["attributes"].get("name"), str)
            or data["attributes"]["name"] not in names
        ):
            raise ValueError(
                "select an observed native phase identifier from PHASE_NAMES: " + phase
            )
        parameters = data.get("parameters", {})
        if not isinstance(parameters, dict):
            raise ValueError("inspect the native behavior phase parameters: " + phase)
        for parameter in parameters.values():
            if not isinstance(parameter, dict) or parameter.get("type") != "double":
                continue
            frames = parameter.get("keyframes")
            if isinstance(frames, list) and len(frames) == 1 and isinstance(frames[0], dict):
                frame = frames[0]
                if (
                    frame.get("time") == 0
                    and frame.get("duration", 0) == 0
                    and frame.get("endTime", 0) == 0
                    and frame.get("value") == parameter.get("defaultValue")
                ):
                    raise ValueError(
                        "capture native phase controls without the redundant static zero-point frame; this shape reproduces the 2025 parser hazard"
                    )


def matching(owner: dict[str, Any], name: str, token: str | None) -> list[dict[str, Any]]:
    found = [
        value
        for value in effects.effects_of(owner)
        if value.get("_type") == "GenericBehaviorEffect" and value.get("effectName") == name
    ]
    if token is not None:
        found = [value for value in found if effects.token_of(value) == token]
    if len(found) > 1:
        raise ValueError("select a unique effectIndex token for repeated behavior names")
    return found


def linked_stitch(owner: dict[str, Any]) -> bool:
    return owner.get("_type") == "StitchedMedia" and any(
        child.get("_type") == "UnifiedMedia" for _, child in project.objects(owner.get("medias"))
    )


def behavior_owners(
    doc: dict[str, Any], clip_id: int, *, linked_stitch_phases: bool = False
) -> list[dict[str, Any]]:
    """Resolve verified owners for both template selection and lifecycle operations."""
    path, owner = hotspots.visual_target(doc, clip_id, visual_types=OWNERS)
    ancestors = [node for parent, node in hotspots.clips(doc) if path.startswith(parent + "/")]
    if any(node.get("_type") == "StitchedMedia" for node in ancestors):
        raise ValueError("select the stitched parent; capture independent child behavior ownership")
    if linked_stitch(owner):
        if not linked_stitch_phases or ancestors:
            raise ValueError("select a top-level linked A/V stitch for copy-phase or set")
        children = owner["medias"]
        if not isinstance(children, list) or len(children) < 2:
            raise ValueError("select a native linked A/V stitch with at least two moving children")
        held = children[-1]
        extended = isinstance(held, dict) and held.get("_type") == "ScreenIMFile"
        if extended and len(children) != 2:
            raise ValueError("select one linked moving pair followed by its silent held frame")
        end = project.number(0)
        for child in children[:-1] if extended else children:
            if not isinstance(child, dict) or child.get("_type") != "UnifiedMedia":
                raise ValueError("select a linked A/V stitch containing only moving A/V children")
            video, audio = child.get("video"), child.get("audio")
            if (
                not isinstance(video, dict)
                or video.get("_type") != ("ScreenVMFile" if extended else "VMFile")
                or not isinstance(audio, dict)
                or audio.get("_type") != "AMFile"
                or type(video.get("src")) is not int
                or type(audio.get("src")) is not int
                or video["src"] != audio["src"]
            ):
                raise ValueError(
                    "select a linked A/V stitch with same-source VMFile and AMFile children"
                )
            duration = project.number(child.get("duration"))
            if (
                project.number(child.get("start")) != end
                or duration <= 0
                or any(
                    project.number(stream.get("mediaDuration")) != duration
                    or project.number(stream.get("scalar")) != 1
                    for stream in (child, video, audio)
                )
            ):
                raise ValueError("select contiguous moving children on the virtual stitch clock")
            end += duration
        if extended:
            media = project.number(video.get("mediaStart"))
            if (
                "audio" in held
                or held.get("src") != video["src"]
                or project.number(held.get("start")) != end
                or project.number(held.get("scalar")) != 1
                or project.number(held.get("mediaDuration")) != 1
                or not media <= project.number(held.get("mediaStart")) < media + duration
                or not end
                < project.number(owner.get("duration"))
                <= end + project.number(held.get("duration"))
            ):
                raise ValueError(
                    "select a frame extension whose silent same-source held frame covers the parent end"
                )
        elif end != project.number(owner.get("duration")):
            raise ValueError("select a parent covering the complete virtual stitch clock")
        return [owner]
    return effects.constructor_owners(
        doc, clip_id, visual_types=OWNERS, linked_recordings=True, grouped_recordings=True
    )


def targets(
    doc: dict[str, Any],
    clip_id: int,
    name: str,
    token: str | None,
    *,
    absent_ok: bool = False,
    linked_stitch_phases: bool = False,
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    require_native(doc)
    if not isinstance(name, str) or name not in NAMES:
        raise ValueError(
            "select a native outer behavior from NAMES; no phase-name constructor is inferred"
        )
    if token is not None:
        effects.canonical_token(token)
    owners = behavior_owners(doc, clip_id, linked_stitch_phases=linked_stitch_phases)
    found = [matching(owner, name, token) for owner in owners]
    if len({bool(values) for values in found}) != 1:
        raise ValueError("repair missing linked behavior mirrors before editing")
    if not found[-1]:
        if absent_ok:
            return []
        raise ValueError(
            "select an existing native behavior from inspection or add from a native template"
        )
    pairs = [(owner, values[0]) for owner, values in zip(owners, found)]
    for owner, behavior in pairs:
        validate_behavior(behavior)
        if linked_stitch(owner) and (
            project.number(owner.get("mediaStart")) != 0
            or project.number(owner.get("scalar")) != 1
            or project.number(behavior["start"]) != 0
            or project.number(behavior["duration"]) != project.number(owner.get("duration"))
            or project.number(owner.get("mediaDuration")) != project.number(owner["duration"])
        ):
            raise ValueError(
                "select a behavior covering the complete zero-origin virtual stitch clock"
            )
    if len(pairs) == 2:
        first, second = pairs[0][1], pairs[1][1]
        if effects.token_of(first) != effects.token_of(second) or any(
            first.get(key) != second.get(key) for key in CONTROLS
        ):
            raise ValueError("repair conflicting linked behavior controls or effectIndex tokens")
        for field in effects.CLOCK_FIELDS:
            if project.number(owners[0].get(field)) != project.number(owners[1].get(field)):
                raise ValueError("repair conflicting complete linked visual owner clocks")
    return pairs


def reset_companions(owner: dict[str, Any], name: str) -> dict[str, Any]:
    metadata = owner.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("inspect native owner metadata before copying behavior reset values")
    values = {
        key: value
        for key, value in metadata.items()
        if key.startswith("default-") and key.endswith("-" + name)
    }
    return values


def add_behavior(
    doc: dict[str, Any],
    clip_id: int,
    template: dict[str, Any],
    template_clip_id: int,
    name: str,
    *,
    template_token: str | None = None,
) -> dict[str, Any]:
    require_native(doc)
    source = targets(template, template_clip_id, name, template_token)
    project.require_same_authoring_build(doc, template)
    if project.number(doc["editRate"]) != project.number(template["editRate"]):
        raise ValueError("select a native template with the destination project edit rate")
    result = copy.deepcopy(doc)
    destination = behavior_owners(result, clip_id)
    if len(source) != len(destination) or any(
        a.get("_type") != b.get("_type") for (a, _), b in zip(source, destination)
    ):
        raise ValueError("select matching native visual owner kinds and linked layouts")
    for (original, _), owner in zip(source, destination):
        if any(
            project.number(original.get(field)) != project.number(owner.get(field))
            for field in effects.CLOCK_FIELDS
        ):
            raise ValueError(
                "select matching complete owner clocks; behavior/phase retiming is not inferred"
            )
    token = effects.next_constructor_token(destination) if len(destination) == 2 else None
    if len(destination) == 1:
        source_token = effects.token_of(source[0][1])
        repeated = [
            value
            for value in effects.effects_of(destination[0])
            if value.get("_type") == "GenericBehaviorEffect" and value.get("effectName") == name
        ]
        if repeated and (
            source_token is None
            or any(effects.token_of(value) in (None, source_token) for value in repeated)
        ):
            raise ValueError(
                "capture unique native effectIndex tokens with native_lua.py construct --behavior or record a residual"
            )
    for owner_index, ((original, native), owner) in enumerate(zip(source, destination)):
        companions = reset_companions(original, name)
        metadata = owner.get("metadata", {})
        if not isinstance(metadata, dict) or any(
            key in metadata and metadata[key] != value for key, value in companions.items()
        ):
            raise ValueError(
                "preserve conflicting destination reset metadata; apply this behavior natively"
            )
        behavior = copy.deepcopy(native)
        if token is not None:
            behavior.setdefault("metadata", {})["effectIndex"] = token
        effects.effects_of(owner)
        owner.setdefault("effects", []).append(behavior)
        if companions or owner_index == 0:
            metadata = owner.setdefault("metadata", {})
            if owner_index == 0:
                metadata["effectApplied"] = name
            for key, value in companions.items():
                metadata.setdefault(key, copy.deepcopy(value))
    return result


def attribute_value(name: str, value: Any, rate: Any) -> int | str:
    number = project.number(value)
    if name == "numberOfLoops":
        if number.denominator != 1 or number < -1:
            raise ValueError("supply an integral loop count at least -1")
        return int(number)
    if number < 0 or (name == "secondsPerLoop" and number == 0):
        raise ValueError("supply nonnegative phase seconds and a positive secondsPerLoop")
    if name in TICK_ATTRIBUTES:
        ticks = number * project.number(rate)
        if ticks.denominator != 1:
            raise ValueError("choose phase seconds that map to exact native project ticks")
        return int(ticks)
    return int(number) if number.denominator == 1 else str(number)


def copy_phase(
    doc: dict[str, Any],
    clip_id: int,
    name: str,
    phase: str,
    template: dict[str, Any],
    template_clip_id: int,
    *,
    token: str | None = None,
    template_token: str | None = None,
) -> dict[str, Any]:
    """Replace one saved native phase without changing its behavior or owner."""
    if not isinstance(phase, str) or phase not in PHASE_NAMES:
        raise ValueError("select phase in, center or out for a complete native phase copy")
    source = targets(template, template_clip_id, name, template_token, linked_stitch_phases=True)
    result = copy.deepcopy(doc)
    destination = targets(result, clip_id, name, token, linked_stitch_phases=True)
    if any(
        linked_stitch(owner) and owner["medias"][-1].get("_type") == "ScreenIMFile"
        for owner, _ in source + destination
    ):
        raise ValueError("copy-phase lacks native evidence for frame extensions; use set")
    project.require_same_authoring_build(doc, template)
    if project.number(doc["editRate"]) != project.number(template["editRate"]):
        raise ValueError("select a native phase template with the destination project edit rate")
    if len(source) != len(destination) or any(
        a.get("_type") != b.get("_type") or linked_stitch(a) != linked_stitch(b)
        for (a, _), (b, _) in zip(source, destination)
    ):
        raise ValueError("select matching native phase owner kinds and linked layouts")
    for (original, native), (owner, behavior) in zip(source, destination):
        if any(field not in original or field not in owner for field in effects.CLOCK_FIELDS):
            raise ValueError("capture complete native template and destination owner clocks")
        if any(
            project.number(original[field]) != project.number(owner[field])
            for field in effects.CLOCK_FIELDS
        ) or any(
            project.number(native[field]) != project.number(behavior[field])
            for field in ("start", "duration")
        ):
            raise ValueError(
                "select matching owner clocks and behavior intervals; phase retiming is not inferred"
            )
        behavior[phase] = copy.deepcopy(native[phase])
    return result


def edit_behavior(
    doc: dict[str, Any], clip_id: int, name: str, spec: dict[str, Any], *, token: str | None = None
) -> dict[str, Any]:
    if (
        not isinstance(spec, dict)
        or not {"schema_version"} <= set(spec)
        or set(spec) - {"schema_version", "phases", "bypassed"}
        or type(spec["schema_version"]) is not int
        or spec["schema_version"] != 1
    ):
        raise ValueError("supply behavior schema_version 1 with phases and/or bypassed")
    phases = spec.get("phases", {})
    if (
        not isinstance(phases, dict)
        or set(phases) - set(PHASE_NAMES)
        or (not phases and "bypassed" not in spec)
    ):
        raise ValueError("supply existing in/center/out phase controls or a bypass change")
    if "bypassed" in spec and type(spec["bypassed"]) is not bool:
        raise ValueError("supply a boolean behavior bypass")
    result = copy.deepcopy(doc)
    pairs = targets(result, clip_id, name, token, linked_stitch_phases=True)
    linked_recording = (
        len(pairs) == 2 and pairs[-1][0].get("_type") in effects.LINKED_RECORDING_TYPES
    )
    for owner_index, (owner, behavior) in enumerate(pairs):
        speed_defaults = []
        for phase, change in phases.items():
            if (
                not isinstance(change, dict)
                or not change
                or set(change) - {"attributes", "parameters"}
            ):
                raise ValueError("supply each phase with attributes and/or static parameters")
            data = behavior[phase]
            if data["attributes"]["name"] == "none":
                raise ValueError(
                    "preserve inactive none phases; capture the requested active phase natively"
                )
            attributes, parameters = change.get("attributes", {}), change.get("parameters", {})
            if (
                not isinstance(attributes, dict)
                or not isinstance(parameters, dict)
                or not (attributes or parameters)
                or set(attributes) - PHASE_ATTRIBUTES[phase]
            ):
                raise ValueError(
                    "supply supported phase timing attributes and/or static parameters"
                )
            for key, value in attributes.items():
                if key not in data["attributes"]:
                    raise ValueError(
                        "capture the existing native phase timing field before editing: " + key
                    )
                converted = attribute_value(key, value, result["editRate"])
                if key == "suggestedDurationPerCharacter" and converted != data["attributes"][key]:
                    previous = project.number(data["attributes"][key])
                    if previous.denominator != 1 or previous < 0:
                        raise ValueError(
                            "inspect the existing native duration before recording reset ticks"
                        )
                    speed_defaults.append(str(previous.numerator))
                data["attributes"][key] = converted
            if parameters:
                if not isinstance(data.get("parameters"), dict):
                    raise ValueError("capture existing native phase parameters before editing")
                for key, value in parameters.items():
                    effects.patch_parameter(data["parameters"], key, value)
        if speed_defaults and owner_index == 0:
            metadata = owner.setdefault("metadata", {})
            if not isinstance(metadata, dict):
                raise ValueError("inspect native reset metadata before editing phase duration")
            key = "default-Speed-" + name
            if key not in metadata:
                if len(set(speed_defaults)) != 1:
                    raise ValueError(
                        "capture native reset defaults for differing entry/exit durations before editing both"
                    )
                if linked_recording:
                    reset_ticks = project.number(speed_defaults[0]) * project.number(
                        owner["scalar"]
                    )
                    if reset_ticks.denominator != 1:
                        raise ValueError(
                            "capture integral native timeline reset ticks before editing linked phase duration"
                        )
                    metadata[key] = str(reset_ticks.numerator)
                else:
                    metadata[key] = speed_defaults[0]
        if "bypassed" in spec:
            behavior["bypassed"] = spec["bypassed"]
    return result


def remove_behavior(
    doc: dict[str, Any], clip_id: int, name: str, *, token: str | None = None
) -> dict[str, Any]:
    result = copy.deepcopy(doc)
    for owner, behavior in targets(result, clip_id, name, token, absent_ok=True):
        effects.effects_of(owner).remove(behavior)
    return result


def inventory(doc: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for path, owner in hotspots.clips(doc):
        for index, behavior in enumerate(effects.effects_of(owner)):
            if behavior.get("_type") == "GenericBehaviorEffect":
                rows.append(
                    dict(
                        clipId=owner.get("id"),
                        ownerType=owner.get("_type"),
                        effectIndex=index,
                        effectToken=effects.token_of(behavior),
                        path=project.pointer(project.pointer(path, "effects"), index),
                        behavior=behavior,
                    )
                )
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = JsonArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("project", type=Path)
    for name in ["add", "set", "remove", "copy-phase"]:
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        command.add_argument("--clip-id", type=int, required=True)
        command.add_argument("--behavior", required=True)
        command.add_argument("--output", type=Path, required=True)
        if name in ("add", "copy-phase"):
            command.add_argument("--template-project", type=Path, required=True)
            command.add_argument("--template-clip-id", type=int, required=True)
            command.add_argument("--template-effect-token")
        if name != "add":
            command.add_argument("--effect-token")
        if name == "set":
            command.add_argument("--spec", type=Path, required=True)
        if name == "copy-phase":
            command.add_argument("--phase", choices=tuple(PHASE_NAMES), required=True)
    args = parser.parse_args(argv)
    try:
        doc, raw = project.load(args.project)
        report: dict[str, Any] = dict(
            schema_version=1, owner="camtasia-behaviors", ok=True, projectSha256=project.digest(raw)
        )
        if args.command == "inspect":
            report["behaviors"] = inventory(doc)
        else:
            if args.command == "add":
                candidate = add_behavior(
                    doc,
                    args.clip_id,
                    project.load(args.template_project)[0],
                    args.template_clip_id,
                    args.behavior,
                    template_token=args.template_effect_token,
                )
            elif args.command == "set":
                candidate = edit_behavior(
                    doc,
                    args.clip_id,
                    args.behavior,
                    project.load(args.spec)[0],
                    token=args.effect_token,
                )
            elif args.command == "copy-phase":
                candidate = copy_phase(
                    doc,
                    args.clip_id,
                    args.behavior,
                    args.phase,
                    project.load(args.template_project)[0],
                    args.template_clip_id,
                    token=args.effect_token,
                    template_token=args.template_effect_token,
                )
            else:
                candidate = remove_behavior(
                    doc, args.clip_id, args.behavior, token=args.effect_token
                )
            report.update(
                behaviors=inventory(candidate),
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
