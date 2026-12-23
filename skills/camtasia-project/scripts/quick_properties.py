#!/usr/bin/env python3
"""Stage native Group Quick Property bindings and value edits.

inspect PROJECT inventories raw properties and their resolved descendant owners.
bindings PROJECT --group-id ID --spec SPEC stages an ordered property array:
{schema_version:1, expected:[old entries], properties:[desired entries]}.
This covers rename/reorder/remove/re-add and explicit child-ID rebinding. New
entries use native type/name/objects shapes, without invented mappings. Existing
opaque entry fields survive. Creating shared controls uses link, not bindings.

link/unlink PROJECT --group-id ID --index N --spec SPEC require
{schema_version:1, expected:[complete old entries]}. Link merges the selected row
with its predecessor: first label/text or media source, second mappings (absence
removes the first mapping). Dynamic color linking additionally requires an
explicit color:[R,G,B,A] to synchronize its values. Media linking uses
skills/camtasia-project/scripts/media_replacement.py's replacement contract.
Unlink emits one row per binding and keeps current content/mappings.

value PROJECT --group-id ID --index N --spec SPEC requires schema_version:1,
expected (the selected entry), and text/rich/definition for text/appearance or
color:[R,G,B,A] normalized channels for a dynamic source color. Uniform native
rich runs keep all fields and resize UTF-8 byte ranges. No theme is applied here.
apply-theme PROJECT --group-id ID --theme PATH.tsctheme --output CANDIDATE
resolves mapped fill, bound Callout outline and rich font values and records the
theme UUID. Logo mappings are reported and skipped.

Changing mappings or linking with an active AppliedThemeId requires the native
Theme Manager, because storing mappings alone does not apply resources. Labels,
order and visibility can change while that theme remains applied.

Only demonstrated type-0 text, type-1 Callout appearance or {media,property}
dynamic color, and type-2 media bindings are editable. All IDs must identify
unique descendants of the selected Group; AV media binds the wrapper. Mixed,
partial or animated content requires its feature contract and is refused.
No source/editor/media writes occur. Exclusive staged candidates or identical
existing output are supported. Stdout schema_version:1 owner camtasia-quick-
properties includes hashes, changed/written, properties and nativeVerified:false.
Exit 0 success, 1 actionable JSON stderr refusal, 2 JSON stderr CLI usage.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import sys
from typing import Any
from uuid import UUID

import annotations
import effects
import hotspots
import project

COLOR_SLOTS = frozenset({"foreground-1", "background-1", "background-2", "accent-1", "accent-2"})
MAPPINGS = {
    0: {"font-family": {"font-1", "font-2"}, "font-color": COLOR_SLOTS},
    1: {"fill": COLOR_SLOTS, "outline": COLOR_SLOTS},
    2: {"logo-1": {"logo-1"}},
}
MEDIA_TYPES = frozenset({"UnifiedMedia", "IMFile", "Callout"})


def selected(doc: dict[str, Any], clip_id: int) -> dict[str, Any]:
    if type(clip_id) is not int:
        raise ValueError("select a numeric clip ID from inspection")
    matches = [
        node
        for _, node in hotspots.clips(doc)
        if type(node.get("id")) is int and node["id"] == clip_id
    ]
    if len(matches) != 1:
        raise ValueError("select a unique native clip ID from inspection")
    return matches[0]


def group(doc: dict[str, Any], clip_id: int) -> dict[str, Any]:
    annotations.require_native(doc)
    owner = selected(doc, clip_id)
    if owner.get("_type") != "Group" or not isinstance(owner.get("attributes"), dict):
        raise ValueError("select a saved native Group with attributes.assetProperties")
    properties(owner)
    return owner


def properties(owner: dict[str, Any]) -> list[dict[str, Any]]:
    attrs = owner.get("attributes")
    # Camtasia Mac 2027.0.2 omits an empty assetProperties array from a saved Group.
    rows = attrs.get("assetProperties", []) if isinstance(attrs, dict) else None
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("capture a native Group assetProperties array before editing")
    return rows


def descendants(doc: dict[str, Any], owner: dict[str, Any]) -> dict[int, dict[str, Any]]:
    result = {}
    for _, child in hotspots.clips({"timeline": owner}):
        clip_id = child.get("id")
        if type(clip_id) is not int or clip_id in result or selected(doc, clip_id) is not child:
            raise ValueError("repair descendant numeric clip identities before binding properties")
        result[clip_id] = child
    return result


def bindings(
    doc: dict[str, Any], owner: dict[str, Any], row: dict[str, Any]
) -> list[dict[str, Any]]:
    kind, objects = row.get("type"), row.get("objects")
    if (
        type(kind) is not int
        or kind not in MAPPINGS
        or not isinstance(row.get("name"), str)
        or not row["name"].strip()
    ):
        raise ValueError("use a native property type and a nonempty display name")
    if not isinstance(objects, list) or not objects:
        raise ValueError("bind a nonempty native objects array")
    children, result, seen = descendants(doc, owner), [], set()
    shape = type(objects[0])
    for binding in objects:
        if type(binding) is not shape or shape not in (int, dict):
            raise ValueError("preserve uniform integer or dynamic-color binding shapes")
        clip_id = binding if shape is int else binding.get("media")
        prop = None if shape is int else binding.get("property")
        if shape is dict and (not isinstance(prop, str) or not prop):
            raise ValueError("use a captured native dynamic color property name")
        if type(clip_id) is not int or clip_id not in children or (clip_id, prop) in seen:
            raise ValueError(
                "bind unique descendant IDs; source IDs and external clips are not children"
            )
        child = children[clip_id]
        if shape is dict:
            if (
                kind != 1
                or set(binding) != {"media", "property"}
                or not isinstance(prop, str)
                or not prop
            ):
                raise ValueError("use the captured {media,property} dynamic-color binding")
            color_parameters(child, prop)
        elif kind == 0:
            definition = child.get("def")
            if (
                child.get("_type") != "Callout"
                or not isinstance(definition, dict)
                or not isinstance(definition.get("text"), str)
            ):
                raise ValueError("bind text properties to native text Callouts")
        elif kind == 1:
            if child.get("_type") != "Callout" or not isinstance(child.get("def"), dict):
                raise ValueError("bind appearance properties to native Callouts")
        elif child.get("_type") not in MEDIA_TYPES:
            raise ValueError("bind media to a native AV wrapper, image or cleared Callout")
        seen.add((clip_id, prop))
        result.append(child)
    mapping = row.get("themeMappings", {})
    if not isinstance(mapping, dict) or any(
        k not in MAPPINGS[kind] or not isinstance(v, str) or v not in MAPPINGS[kind][k]
        for k, v in mapping.items()
    ):
        raise ValueError("preserve observed native theme mapping keys and slots")
    if shape is dict and mapping.keys() - {"fill"}:
        raise ValueError("use only the captured fill mapping for dynamic colors")
    return result


def color_parameters(child: dict[str, Any], prop: str) -> dict[str, Any]:
    source = child.get("sourceEffect", {})
    params = source.get("parameters") if isinstance(source, dict) else None
    if not isinstance(params, dict) or any(
        prop + "-" + c not in params for c in ("red", "green", "blue", "alpha")
    ):
        raise ValueError("capture the child's native dynamic color components before binding")
    return params


def check_rows(doc: dict[str, Any], owner: dict[str, Any], rows: list[dict[str, Any]]) -> None:
    seen = set()
    for row in rows:
        bindings(doc, owner, row)
        for obj in row["objects"]:
            identity = (row["type"], json.dumps(obj, sort_keys=True))
            if identity in seen:
                raise ValueError(
                    "expose each binding once per property type; use a shared row for links"
                )
            seen.add(identity)


def spec_version(spec: dict[str, Any], keys: set[str], required: set[str]) -> None:
    if (
        type(spec.get("schema_version")) is not int
        or spec["schema_version"] != 1
        or set(spec) - (keys | {"schema_version"})
        or not required <= set(spec)
    ):
        raise ValueError("use schema_version 1 with the documented required spec fields")


def no_active_theme(owner: dict[str, Any]) -> None:
    metadata = owner.get("metadata", {})
    if not isinstance(metadata, dict) or metadata.get("AppliedThemeId"):
        raise ValueError(
            "edit mapped bindings through the native Theme Manager while a theme is applied"
        )


def descriptor(row: dict[str, Any], *, objects: bool = True) -> dict[str, Any]:
    omitted = {"name", "themeMappings"} if objects else {"name", "themeMappings", "objects"}
    return {k: v for k, v in row.items() if k not in omitted}


def set_bindings(doc: dict[str, Any], group_id: int, spec: dict[str, Any]) -> dict[str, Any]:
    spec_version(spec, {"expected", "properties"}, {"expected", "properties"})
    result = copy.deepcopy(doc)
    owner = group(result, group_id)
    old, new = properties(owner), spec["properties"]
    if (
        not isinstance(spec["expected"], list)
        or not isinstance(new, list)
        or any(not isinstance(r, dict) for r in new)
    ):
        raise ValueError("supply complete expected and desired property arrays")
    check_rows(result, owner, old)
    check_rows(result, owner, new)
    if old == new:
        return result
    if old != spec["expected"]:
        raise ValueError("reinspect properties and refresh the stale expected array")
    for row in new:
        same = [r for r in old if r["type"] == row["type"] and r["objects"] == row["objects"]]
        if len(row["objects"]) > 1 and not same:
            raise ValueError("create shared rows with link so bound content is synchronized")
        if same:
            if descriptor(same[0]) != descriptor(row):
                raise ValueError("preserve opaque property descriptors when renaming or mapping")
            if same[0].get("themeMappings") != row.get("themeMappings"):
                no_active_theme(owner)
        elif set(row) - {"type", "name", "objects"}:
            raise ValueError(
                "re-add native bindings without invented mappings or opaque descriptors"
            )
    owner["attributes"]["assetProperties"] = copy.deepcopy(new)
    return result


def row_at(doc: dict[str, Any], group_id: int, index: int) -> tuple[dict[str, Any], dict[str, Any]]:
    owner = group(doc, group_id)
    rows = properties(owner)
    if type(index) is not int or not 0 <= index < len(rows):
        raise ValueError("select a zero-based property index from inspection")
    bindings(doc, owner, rows[index])
    return owner, rows[index]


def set_value(
    doc: dict[str, Any], group_id: int, index: int, spec: dict[str, Any]
) -> dict[str, Any]:
    spec_version(spec, {"expected", "text", "rich", "definition", "color"}, {"expected"})
    result = copy.deepcopy(doc)
    owner, row = row_at(result, group_id, index)
    if row != spec["expected"]:
        raise ValueError("reinspect the selected property and refresh its expected descriptor")
    changes = {k: v for k, v in spec.items() if k not in {"schema_version", "expected"}}
    if not changes:
        raise ValueError("name a bound text, style or color value to change")
    children = bindings(result, owner, row)
    if isinstance(row["objects"][0], dict):
        color = changes.get("color")
        if (
            set(changes) != {"color"}
            or not isinstance(color, list)
            or len(color) != 4
            or any(not 0 <= project.number(c) <= 1 for c in color)
        ):
            raise ValueError("supply color:[R,G,B,A] with four normalized native channels")
        for child, binding in zip(children, row["objects"]):
            parameters = color_parameters(child, binding["property"])
            for channel, value in zip(("red", "green", "blue", "alpha"), color):
                effects.patch_parameter(parameters, binding["property"] + "-" + channel, value)
        return result
    allowed = {0: {"text", "rich"}, 1: {"definition"}, 2: set()}
    if set(changes) - allowed[row["type"]]:
        raise ValueError(
            "use text/rich for Text, definition for appearance, and media_replacement.py for media"
        )
    for child in children:
        result = annotations.edit_annotation(result, child["id"], dict(schema_version=1, **changes))
    return result


def theme_resource(theme: dict[str, Any], section: str, slot: str) -> Any:
    settings = theme.get(section)
    resources = settings.get("resources") if isinstance(settings, dict) else None
    matches = (
        [
            resource
            for resource in resources
            if isinstance(resource, dict) and resource.get("name") == slot
        ]
        if isinstance(resources, list)
        else []
    )
    if len(matches) != 1 or "value" not in matches[0]:
        raise ValueError(f"supply one theme resource {slot!r} with a value in {section}.resources")
    return matches[0]["value"]


def theme_changes(theme: dict[str, Any], key: str, slot: str) -> dict[str, Any]:
    if key == "font-family":
        font = theme_resource(theme, "fontSettings", slot)
        return {"rich": {"fontName": font.get("fontName") if isinstance(font, dict) else None}}
    value = theme_resource(theme, "colorSettings", slot)
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{8}", value):
        raise ValueError(f"use a #AARRGGBB color for theme resource {slot!r}")
    rgba = [int(value[i : i + 2], 16) for i in (3, 5, 7, 1)]
    if key == "font-color":
        return {"rich": {"fgColor": "(" + ",".join(map(str, rgba)) + ")"}}
    return {"color": [channel / 255 for channel in rgba]}


def apply_theme(
    doc: dict[str, Any], group_id: int, theme: dict[str, Any]
) -> tuple[dict[str, Any], list[str]]:
    theme_id = theme.get("id")
    if not isinstance(theme_id, str):
        raise ValueError("supply a theme with a UUID in id")
    try:
        UUID(theme_id)
    except ValueError as exc:
        raise ValueError("supply a theme with a UUID in id") from exc

    result = copy.deepcopy(doc)
    owner = group(result, group_id)
    skipped = set()
    for index, row in enumerate(properties(owner)):
        mappings = row.get("themeMappings", {})
        if not isinstance(mappings, dict):
            raise ValueError("use an object for themeMappings")
        if not mappings:
            continue
        if row.get("type") == 2:
            if any(
                not isinstance(slot, str) or slot not in MAPPINGS[2].get(key, ())
                for key, slot in mappings.items()
            ):
                raise ValueError("preserve observed native logo theme mapping keys and slots")
            skipped.update(mappings)
            continue
        unsupported = mappings.keys() - {"fill", "outline", "font-color", "font-family"}
        if unsupported:
            raise ValueError(
                f"remove unsupported theme mappings {sorted(unsupported)} before applying"
            )
        bound = bindings(result, group(result, group_id), row)
        for key, slot in mappings.items():
            changes = theme_changes(theme, key, slot)
            if key in ("fill", "outline") and type(row["objects"][0]) is int:
                prefix = "fill-color" if key == "fill" else "stroke-color"
                for child in bound:
                    definition = child["def"]
                    alpha = "alpha" if f"{prefix}-alpha" in definition else "opacity"
                    fields = {
                        f"{prefix}-{channel}": value
                        for channel, value in zip(("red", "green", "blue", alpha), changes["color"])
                    }
                    result = annotations.edit_annotation(
                        result, child["id"], dict(schema_version=1, definition=fields)
                    )
            elif key == "outline":
                raise ValueError("bind an outline theme mapping to annotation ids")
            else:
                result = set_value(
                    result, group_id, index, dict(schema_version=1, expected=row, **changes)
                )
    metadata = group(result, group_id).setdefault("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("use a Group with object metadata")
    metadata["AppliedThemeId"] = theme_id
    return result, sorted(skipped)


def theme_candidate_bytes(raw: bytes, before: dict[str, Any], after: dict[str, Any]) -> bytes:
    """Splice changed value tokens and new metadata into validated UTF-8 JSON."""
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("save the project JSON as UTF-8 before applying a theme") from exc
    if b"\x00" in raw:
        raise ValueError("save the project JSON as UTF-8 before applying a theme")
    offset = 3 if raw.startswith(b"\xef\xbb\xbf") else 0
    tokens = iter(
        re.compile(rb'"(?:[^"\\]|\\.)*"|[^\s{}\[\],:"]+|[{}\[\],:]').finditer(raw, offset)
    )
    edits: list[tuple[int, int, bytes]] = []

    def encode(value: Any) -> bytes:
        return json.dumps(value, ensure_ascii=True, separators=(",", ":")).encode("ascii")

    def visit(old: Any, new: Any) -> None:
        token = next(tokens)
        if isinstance(old, dict):
            for index, (key, value) in enumerate(old.items()):
                if index:
                    next(tokens)  # comma
                next(tokens)  # key
                next(tokens)  # colon
                visit(value, new[key])
            end = next(tokens).start()
            additions = {key: new[key] for key in new.keys() - old.keys()}
            if additions:
                edits.append((end, end, (b"," if old else b"") + encode(additions)[1:-1]))
        elif isinstance(old, list):
            for index, (value, replacement) in enumerate(zip(old, new, strict=True)):
                if index:
                    next(tokens)  # comma
                visit(value, replacement)
            next(tokens)  # closing bracket
        elif old != new:
            edits.append((token.start(), token.end(), encode(new)))

    visit(before, after)
    chunks, start = [], 0
    for left, right, replacement in edits:
        chunks.extend((raw[start:left], replacement))
        start = right
    return b"".join([*chunks, raw[start:]])


def link_rows(
    doc: dict[str, Any], group_id: int, index: int, spec: dict[str, Any], *, unlink: bool = False
) -> dict[str, Any]:
    spec_version(spec, {"expected", "color"}, {"expected"})
    result = copy.deepcopy(doc)
    owner, row = row_at(result, group_id, index)
    rows = properties(owner)
    if rows != spec["expected"]:
        raise ValueError("reinspect properties and refresh the expected array before linking")
    check_rows(result, owner, rows)
    no_active_theme(owner)
    if unlink:
        if "color" in spec:
            raise ValueError("unlink keeps current values; omit color from its spec")
        rows[index : index + 1] = [
            dict(copy.deepcopy(row), objects=[copy.deepcopy(obj)]) for obj in row["objects"]
        ]
        return result
    if index == 0:
        raise ValueError("select a property with an adjacent compatible item above")
    first = rows[index - 1]
    if first["type"] != row["type"] or type(first["objects"][0]) is not type(row["objects"][0]):
        raise ValueError("link adjacent properties of the same native binding kind")
    if descriptor(first, objects=False) != descriptor(row, objects=False):
        raise ValueError(
            "preserve conflicting opaque property descriptors; record linking as a residual"
        )
    if row["type"] == 1 and type(row["objects"][0]) is int:
        raise ValueError(
            "capture a native Callout appearance link separately; dynamic colors use explicit color"
        )
    if row["type"] != 1 and "color" in spec:
        raise ValueError("supply color only when linking dynamic color bindings")
    children = bindings(result, owner, first)
    donor = copy.deepcopy(children[0])
    first["objects"] += copy.deepcopy(row["objects"])
    if "themeMappings" in row:
        first["themeMappings"] = copy.deepcopy(row["themeMappings"])
    else:
        first.pop("themeMappings", None)
    rows.pop(index)
    check_rows(result, owner, rows)
    if first["type"] == 2:
        import media_replacement

        for child in bindings(result, owner, first):
            if project.number(child.get("mediaStart")) != 0:
                raise ValueError(
                    "use native untrimmed media when linking; replace trims explicitly"
                )
            media_replacement.replace_child(result, child, donor, linking=True)
        return result
    changes = {"text": donor["def"]["text"]} if first["type"] == 0 else {"color": spec.get("color")}
    return set_value(
        result,
        group_id,
        index - 1,
        dict(schema_version=1, expected=copy.deepcopy(first), **changes),
    )


def inventory(doc: dict[str, Any]) -> list[dict[str, Any]]:
    result = []
    for path, owner in hotspots.clips(doc):
        if owner.get("_type") == "Group":
            properties(owner)
            result.append(
                dict(
                    groupId=owner.get("id"),
                    path=path,
                    properties=copy.deepcopy(properties(owner)),
                    descendants=[
                        dict(clipId=i, ownerType=child.get("_type"))
                        for i, child in descendants(doc, owner).items()
                    ],
                )
            )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = annotations.JsonArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("project", type=Path)
    for name in ("bindings", "value", "link", "unlink", "apply-theme"):
        command = commands.add_parser(name)
        command.add_argument("project", type=Path)
        command.add_argument("--group-id", type=int, required=True)
        command.add_argument(
            "--theme" if name == "apply-theme" else "--spec", type=Path, required=True
        )
        command.add_argument("--output", type=Path, required=True)
        if name not in {"bindings", "apply-theme"}:
            command.add_argument("--index", type=int, required=True)
    args = parser.parse_args(argv)
    try:
        doc, raw = project.load(args.project)
        report: dict[str, Any] = dict(
            schema_version=1,
            owner="camtasia-quick-properties",
            ok=True,
            projectSha256=project.digest(raw),
        )
        if args.command == "inspect":
            report["groups"] = inventory(doc)
        else:
            if args.command == "apply-theme":
                if args.output.resolve() == args.theme.resolve():
                    raise ValueError("choose a candidate path separate from the theme file")
                candidate, skipped = apply_theme(doc, args.group_id, project.load(args.theme)[0])
                candidate_raw = theme_candidate_bytes(raw, doc, candidate)
                report["skippedLogoMappings"] = skipped
            else:
                spec = project.load(args.spec)[0]
                if args.command == "bindings":
                    candidate = set_bindings(doc, args.group_id, spec)
                elif args.command == "value":
                    candidate = set_value(doc, args.group_id, args.index, spec)
                else:
                    candidate = link_rows(
                        doc, args.group_id, args.index, spec, unlink=args.command == "unlink"
                    )
                candidate_raw = project.encode_document(candidate)
            report.update(
                groups=inventory(candidate),
                output=str(args.output),
                written=hotspots.stage_bytes(args.project, args.output, candidate_raw),
                candidateSha256=project.digest(candidate_raw),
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
