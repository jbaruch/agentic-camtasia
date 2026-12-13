#!/usr/bin/env python3
"""Check the pinned community schema, with explicit native-verified corrections.

Schema validity, editor acceptance, and rendered behavior are separate results.
The compatibility profile is restricted to its observed editor build and format.
The format-10 audit view permits omitted Caption metadata only with Group-only
ancestry. Root Captions retain required metadata; source documents stay unchanged.
Captioned stitches must pass the caption helper's observed ordinary AV/audio predicate;
unsupported source/child layouts produce explicit compatibility errors.
Install jsonschema through the repository's verification extra or the documented
isolated uv invocation. Fetch downloads data only and never executes it.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any, Iterator

import jsonschema
from jsonschema.exceptions import SchemaError

import captions

from project import clip_paths, is_native_format10, load, native_hazards, nonfinite_errors, objects

UPSTREAM_COMMIT = "443a41e37cddb460c0aa6e046c951cb17f241bf3"
UPSTREAM_URL = (
    "https://raw.githubusercontent.com/grandmasteri/pycamtasia/"
    + UPSTREAM_COMMIT
    + "/src/camtasia/resources/camtasia-project-schema.json"
)
UPSTREAM_SHA256 = "e8df2fab865f9a42b953985c01a47bfc898da3641b50dc7d0af80af53794f08a"
PROFILE_FILE = Path(__file__).resolve().parent.parent / "assets/mac-2025.0.3-profile.json"
PROFILE_FILES = {
    "mac-2025.0.3": PROFILE_FILE,
    "mac-2026.2.4": PROFILE_FILE.with_name("mac-2026.2.4-profile.json"),
    "mac-2026.2.5": PROFILE_FILE.with_name("mac-2026.2.5-profile.json"),
    "mac-2027.0.2": PROFILE_FILE.with_name("mac-2027.0.2-profile.json"),
}
MAX_MESSAGE = 240


def read_document(path: Path) -> dict[str, Any]:
    return load(path)[0]


def read_schema(path: Path, *, require_pinned: bool) -> dict[str, Any]:
    raw = path.read_bytes()
    schema = json.loads(raw)
    jsonschema.Draft7Validator.check_schema(schema)
    if require_pinned and hashlib.sha256(raw).hexdigest() != UPSTREAM_SHA256:
        raise ValueError("profile requires the reviewed upstream schema hash; run fetch")
    return schema


def read_profile(name: str) -> dict[str, Any]:
    """Resolve one local correction-set reference without changing build scope."""
    profile = read_document(PROFILE_FILES[name])
    if "changesFrom" in profile:
        base_name = profile["changesFrom"]
        if base_name not in PROFILE_FILES or "changes" in profile:
            raise ValueError("profile requires one known correction set")
        base = read_document(PROFILE_FILES[base_name])
        if "changesFrom" in base or any(
            profile[key] != base[key] for key in ("upstreamCommit", "upstreamSha256")
        ):
            raise ValueError("profile correction set requires the same schema and no chaining")
        profile["changes"] = base["changes"] + profile.get("additionalChanges", [])
    return profile


def fetch_schema(output: Path) -> dict[str, Any]:
    result = subprocess.run(
        ["curl", "--fail", "--silent", "--show-error", "--location", UPSTREAM_URL],
        capture_output=True,
        check=True,
    )
    if hashlib.sha256(result.stdout).hexdigest() != UPSTREAM_SHA256:
        raise ValueError(
            "download hash differs from the reviewed schema; keep the current baseline"
        )
    jsonschema.Draft7Validator.check_schema(json.loads(result.stdout))
    if output.exists() and output.read_bytes() != result.stdout:
        raise ValueError(f"{output} contains different data; choose another cache path")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result.stdout)
    return {"schema": str(output), "sha256": UPSTREAM_SHA256, "commit": UPSTREAM_COMMIT}


def descend(schema: dict[str, Any], path: list[str]) -> Any:
    value: Any = schema
    for part in path:
        value = value[part]
    return value


def apply_profile(schema: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    result = copy.deepcopy(schema)
    for change in profile["changes"]:
        target = descend(result, change["path"])
        if change["operation"] == "optional":
            target.remove(change["value"])
        elif change["operation"] == "append-enum":
            if change["value"] not in target:
                target.append(change["value"])
        elif change["operation"] == "append-branch":
            if change["schema"] not in target:
                target.append(change["schema"])
        elif change["operation"] == "add-property":
            if change["name"] in target:
                raise ValueError(f"profile would replace an existing property: {change['name']}")
            target[change["name"]] = change["schema"]
        elif change["operation"] == "replace-property":
            if target.get(change["name"]) != change["expected"]:
                raise ValueError(
                    f"profile replacement differs from its expected schema: {change['name']}"
                )
            target[change["name"]] = change["schema"]
        else:
            raise ValueError(f"unknown profile operation {change['operation']!r}")
    jsonschema.Draft7Validator.check_schema(result)
    return result


def error_leaves(error: Any) -> Iterator[Any]:
    children = error.context
    # A media union emits misleading failures for every other clip family.
    # Select the branch matching the instance's _type when the schema declares it.
    if children and isinstance(error.instance, dict):
        family = error.instance.get("_type")
        if family is None and "effectName" in error.instance:
            family = "effect"
        options = error.schema.get(error.validator, [])
        match = next(
            (
                i
                for i, option in enumerate(options)
                if family is not None and option.get("$ref", "").rsplit("/", 1)[-1] == family
            ),
            None,
        )
        if match is not None:
            children = [c for c in children if c.schema_path[0] == match]
    if not children:
        yield error
    else:
        for child in children:
            yield from error_leaves(child)


def errors_for(schema: dict[str, Any], doc: dict[str, Any]) -> list[dict[str, Any]]:
    errors = []
    for error in jsonschema.Draft7Validator(schema).iter_errors(doc):
        for leaf in error_leaves(error):
            path = "/" + "/".join(
                str(p).replace("~", "~0").replace("/", "~1") for p in leaf.absolute_path
            )
            errors.append({"path": path, "message": leaf.message[:MAX_MESSAGE]})
    return sorted(errors, key=lambda e: (e["path"], e["message"]))


def group_caption_schema_view(doc: dict[str, Any]) -> dict[str, Any]:
    """Check observed omitted Group Caption metadata without repairing the input."""
    paths = clip_paths(doc)
    nodes = [(p, n) for p, n in objects(doc) if p in paths]
    omitted = set()
    for path, node in nodes:
        if node.get("_type") != "Caption" or "metadata" in node:
            continue
        ancestors = [n for p, n in nodes if path.startswith(p + "/")]
        if ancestors and all(n.get("_type") == "Group" for n in ancestors):
            omitted.add(path)
    if not omitted:
        return doc
    result = copy.deepcopy(doc)
    for path, node in objects(result):
        if path in omitted:
            node["metadata"] = {}
    return result


def require_matching_profile(doc: dict[str, Any], profile: dict[str, Any]) -> None:
    match = profile["appliesTo"]
    if (
        doc.get("version") != match["formatVersion"]
        or doc.get("authoringClientName") != match["authoringClient"]
    ):
        raise ValueError(
            "compatibility profile does not match this document's editor build and format"
        )


def audit(
    doc: dict[str, Any], schema: dict[str, Any], profile: dict[str, Any] | None = None
) -> dict[str, Any]:
    raw_errors = errors_for(schema, doc)
    corrected_errors = raw_errors
    if profile is not None:
        require_matching_profile(doc, profile)
        checked = group_caption_schema_view(doc) if is_native_format10(doc) else doc
        corrected_errors = errors_for(apply_profile(schema, profile), checked)
    hazards = native_hazards(doc) + nonfinite_errors(doc)
    if profile is not None and is_native_format10(doc):
        for path, node in objects(doc.get("timeline", {}), "/timeline"):
            parameters = node.get("parameters")
            if (
                node.get("_type") == "StitchedMedia"
                and isinstance(parameters, dict)
                and "captions" in parameters
            ):
                try:
                    captions.stitched_children(doc, node)
                except ValueError as exc:
                    hazards.append(
                        f"{path}/parameters/captions: unverified captioned stitch: {exc}"
                    )
    return {
        "ok": not corrected_errors and not hazards,
        "formatVersion": doc.get("version"),
        "authoringClient": doc.get("authoringClientName"),
        "upstreamErrors": raw_errors,
        "profile": profile["id"] if profile else None,
        "errors": corrected_errors,
        "nativeCompatibilityErrors": hazards,
        "meaning": "Schema structure only; editor roundtrip and rendered behavior are separate checks.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    fetch = sub.add_parser("fetch")
    fetch.add_argument("--out", type=Path, required=True)
    check = sub.add_parser("check")
    check.add_argument("--schema", type=Path, required=True)
    check.add_argument("--profile", choices=sorted(PROFILE_FILES))
    check.add_argument("projects", nargs="+", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "fetch":
            print(json.dumps(fetch_schema(args.out)))
            return 0
        schema = read_schema(args.schema, require_pinned=bool(args.profile))
        profile = read_profile(args.profile) if args.profile else None
        reports = []
        for path in args.projects:
            report = audit(read_document(path), schema, profile)
            reports.append({"project": str(path), **report})
        print(
            json.dumps(
                {"ok": all(r["ok"] for r in reports), "projects": reports}, ensure_ascii=False
            )
        )
        return 0 if all(r["ok"] for r in reports) else 1
    except (
        OSError,
        ValueError,
        KeyError,
        subprocess.SubprocessError,
        SchemaError,
    ) as exc:
        print(f"Schema audit: {exc}", file=sys.stderr)
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
