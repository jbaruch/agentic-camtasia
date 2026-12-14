#!/usr/bin/env python3
"""Inspect and stage Mac Camtasia source bundles and editable Library assets.

inspect PROJECT reads a .cmproj tree and source-manifest; source rows add
referenceKind, symlink and hardLinkCount. stage PROJECT --expected-sha256 HASH
--copy-source ID (repeat for every source-bin ID) --output NEW.cmproj copies the
complete closed bundle and selected local regular source files. All source IDs
must be explicitly selected; URLs, missing/foreign sources, application-bundle
resources and physical font files refuse. No vendor resource is discovered or
copied from logical installation selectors. Obtain media redistribution rights
before selecting it. Existing source-bin IDs, streams, clocks, unknown payload,
companion bytes and authoring identity survive. Source paths change for external
media and for SVGs that need a portable copy.
External files receive relative ID-specific slots under an unused media-packed
folder. SVGs with local absolute PNG references receive a copy in the same
layout with PNG bytes embedded. Inspect reports these dependencies on the SVG
source row as svgPngs (imageIndex, path, resolvedPath, sizeBytes, sha256). Review
the PNGs and their redistribution rights when selecting the SVG source.
When the report has a non-null svgDependenciesSha256, pass it to stage as
--expected-svg-sha256. It binds the SVG hashes and the PNG dependency records
to the caller's inspection. Stage verifies the exact bytes it embeds against
those records. Missing or changed dependencies and unsafe rewrites refuse.
Ordinary internal paths survive. Bundle symlinks/special files refuse;
external source symlinks are snapshotted as regular independent copies. All hard
links are broken. Empty directories and file modes survive; no xattr, resource
fork or archive transport guarantee is made.

Stages require macOS project.ensure_closed ownership checks, an unchanged
project hash and stable source/companion content. Work happens in
a disposable sibling directory before publication. An identical complete output
is a no-op; aliases, nested outputs and different occupied outputs refuse.
Stdout schema_version 1 owner camtasia-bundles
contains projectSha256, svgDependenciesSha256, the live source manifest,
companion hashes and limits;
stage adds output, candidateSha256, written and a destination source manifest.
Stage rechecks the live files and document ownership.
template TEMPLATE --output NEW.cmproj copies an installed template directory
or .camtemplate ZIP into a new bundle and rewrites local source paths.
Stdout reports output, candidateSha256, written and nativeVerified. Use the
native adopt action to save an editable Mac 2027.0.2 copy.
The template command owns the bundle-root .agentic-template.json marker.
Schema 1 contains schema_version, template Id and Name (null when absent),
and projectSha256, the SHA-256 of the staged project.tscproj bytes. Adopt
requires a matching marker and project. Restage to refresh either file.
allSourcesBundled is source-bin containment, not full dependency closure. Fonts,
other SVG/Lottie resources, installation assets and licenses require their own checks.
No input is changed. nativeVerified is always false; save/reopen, relocate with
prior paths absent, inspect actual media handles and compare native exports.
Exit 0 inspection/staging success; 1 refusal, unresolved sources or I/O error;
2 syntax error. --help is human-readable; errors are JSON on stderr.

asset PROJECT --expected-sha256 HASH --name NAME [--clip-id ID ...] --output DIR.asset builds
NAME.assetproj and independent source-bin file copies from a closed project.
The output must be new. Stdout gives asset, assetproj and sources (sourceId,
relative path and sha256). Copying covers source-bin files only.
"""

from __future__ import annotations

import argparse
import copy
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from typing import Any
import unicodedata
import zipfile
import zlib

import lottie_images
import project
import svg_images

# Camtasia scans this tree for installed Libraries; assets are staged outside it.
CAMTASIA_LIBRARY_ROOT = Path.home() / "Library/Application Support/TechSmith/Camtasia/Library"

FONT_SUFFIXES = frozenset({".ttf", ".otf", ".ttc", ".dfont", ".woff", ".woff2"})


class ArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:
        self.exit(2, json.dumps(dict(ok=False, error=message, action="run --help")) + "\n")


def tree(root: Path) -> tuple[set[str], dict[str, dict[str, Any]]]:
    """Snapshot regular companion files and directories without following links."""

    def fail(error: OSError) -> None:
        raise error

    directories: set[str] = set()
    files: dict[str, dict[str, Any]] = {}
    for folder, dirs, names in os.walk(root, followlinks=False, onerror=fail):
        for name in dirs + names:
            path = Path(folder) / name
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode) or not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError(
                    f"replace the linked/special bundle companion in a working copy: {path}"
                )
            relative = path.relative_to(root).as_posix()
            if stat.S_ISDIR(mode):
                directories.add(relative)
            else:
                files[relative] = dict(**project.source_file_digest(path), mode=stat.S_IMODE(mode))
    return directories, files


def inspect_bundle(source: Path) -> tuple[dict[str, Any], bytes, dict[str, Any]]:
    if source.is_symlink() or source.suffix.lower() != ".cmproj" or not source.is_dir():
        raise ValueError("select a saved nonsymlink .cmproj bundle directory")
    source = source.resolve()
    directories, companions = tree(source)
    doc, raw = project.load(source)
    manifest = project.source_manifest(doc, raw, source)
    svg_dependencies = []
    for row in manifest["sources"]:
        stored = Path(row["storedPath"])
        row["referenceKind"] = "absolute" if stored.is_absolute() else "relative"
        row["symlink"] = False
        row["hardLinkCount"] = None
        if row["status"] == "available":
            referenced = stored if stored.is_absolute() else source / stored
            row["symlink"] = referenced.absolute() != referenced.resolve()
            row["hardLinkCount"] = referenced.stat().st_nlink
            if stored.suffix.lower() == ".svg":
                svg = Path(row["resolvedPath"])
                document = svg_images.read_document(svg)
                if project.digest(document.raw) != row["sha256"]:
                    raise ValueError(f"{svg}: SVG changed while inspecting; rerun inspection")
                pngs = []
                for index, path in svg_images.local_png_references(svg, document):
                    resolved = path.resolve(strict=True)
                    if (
                        any(
                            part.lower().endswith(".app")
                            for candidate in (path, resolved)
                            for part in candidate.parts
                        )
                        or resolved.suffix.lower() in FONT_SUFFIXES
                    ):
                        raise ValueError(
                            f"{svg}: SVG image {index} uses an application or font resource; "
                            "select an independent PNG before staging"
                        )
                    pngs.append(
                        dict(
                            imageIndex=index,
                            path=str(path),
                            resolvedPath=str(resolved),
                            **project.source_file_digest(resolved),
                        )
                    )
                row["svgPngs"] = pngs
                if pngs:
                    svg_dependencies.append((row["sourceId"], row["sha256"], pngs))
        else:
            row["referenceKind"] = "unresolved"
    return (
        doc,
        raw,
        dict(
            schema_version=1,
            owner="camtasia-bundles",
            ok=manifest["ok"],
            projectSha256=project.digest(raw),
            svgDependenciesSha256=(
                project.digest(json.dumps(svg_dependencies, sort_keys=True).encode())
                if svg_dependencies
                else None
            ),
            sources=manifest,
            directories=sorted(directories),
            companions=companions,
            nativeVerified=False,
            limits=manifest["limits"]
            + [
                "Physical file copies do not establish redistribution rights or internal resource closure."
            ],
        ),
    )


def copy_snapshot(source: Path, output: Path, expected: dict[str, Any]) -> None:
    checksum = hashlib.sha256()
    with os.fdopen(os.open(source, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0)), "rb") as inp:
        before = os.fstat(inp.fileno())
        if not stat.S_ISREG(before.st_mode):
            raise ValueError(f"select a regular file before copying: {source}")
        with output.open("xb") as out:
            while chunk := inp.read(project.HASH_CHUNK_BYTES):
                checksum.update(chunk)
                out.write(chunk)
        after = os.fstat(inp.fileno())
    current = source.stat()
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")
    if any(
        getattr(before, key) != getattr(after, key) or getattr(after, key) != getattr(current, key)
        for key in fields
    ):
        raise ValueError(f"source changed while copying; finish writes and retry: {source}")
    if after.st_size != expected["sizeBytes"] or checksum.hexdigest() != expected["sha256"]:
        raise ValueError(f"source content changed; inspect and stage again: {source}")
    output.chmod(expected.get("mode", stat.S_IMODE(before.st_mode)))


def stage_bundle(
    source: Path,
    output: Path,
    expected: str,
    selected: list[int],
    *,
    expected_svg: str | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("supply the inspected project SHA-256")
    doc, raw, report = inspect_bundle(source)
    source = source.resolve()
    output = output.absolute()
    if output.is_symlink() or output.suffix.lower() != ".cmproj":
        raise ValueError("choose a separate nonsymlink .cmproj output")
    output = output.parent.resolve(strict=True) / output.name
    if (
        output.is_relative_to(source)
        or source.is_relative_to(output)
        or any(os.path.samefile(source, p) for p in output.parents)
        or (output.exists() and any(os.path.samefile(output, p) for p in [source, *source.parents]))
    ):
        raise ValueError("choose an output outside the input bundle and its ancestors")
    if project.digest(raw) != expected:
        raise ValueError("project changed; inspect the saved bundle and supply its current SHA-256")
    if report["svgDependenciesSha256"] != expected_svg:
        raise ValueError(
            "SVG dependency hash missing or changed; rerun inspection, review the SVG and PNG "
            "dependencies, and pass the reported svgDependenciesSha256 as --expected-svg-sha256 "
            "when present"
        )
    if not project.is_native_format10(doc):
        raise ValueError(
            "use a verified Mac format-10 project saved by Camtasia 2027.0.2 or record a residual"
        )
    project.ensure_closed(source / "project.tscproj")
    rows = report["sources"]["sources"]
    if (
        any(type(sid) is not int for sid in selected)
        or len(selected) != len(set(selected))
        or set(selected) != {r["sourceId"] for r in rows}
    ):
        raise ValueError(
            "select every source-bin ID once with --copy-source after reviewing the manifest"
        )
    if not report["ok"]:
        raise ValueError("relink every missing, remote or foreign source before staging the bundle")
    for row in rows:
        path = Path(row["resolvedPath"])
        if path.suffix.lower() in FONT_SUFFIXES or any(
            part.lower().endswith(".app") for part in path.parts
        ):
            raise ValueError(
                "retain physical fonts and application resources outside this source-copy workflow"
            )
    directories, files = set(report["directories"]), report["companions"]
    for name in files:
        path = Path(name)
        if path.suffix.lower() in FONT_SUFFIXES or any(
            part.lower().endswith(".app") for part in path.parts
        ):
            raise ValueError(
                "remove physical fonts/application resources from a separate working bundle before source-only staging"
            )
    slot = "media-packed"
    index = 0
    while slot in directories or slot in files:
        index += 1
        slot = f"media-packed-{index}"
    candidate = copy.deepcopy(doc)
    additions = []
    for row, entry in zip(rows, candidate.get("sourceBin", []), strict=True):
        if not row["bundled"] or row.get("svgPngs"):
            name = f"{slot}/source-{row['sourceId']}/{Path(row['storedPath']).name}"
            entry["src"] = "./" + name
            additions.append((row, name))
    encoded = project.encode_document(candidate)
    temporary = Path(tempfile.mkdtemp(prefix=".camtasia-bundle-", dir=output.parent))
    reserved = None
    try:
        for name in sorted(directories, key=lambda p: (p.count("/"), p)):
            (temporary / name).mkdir()
        for name, record in files.items():
            copy_snapshot(source / name, temporary / name, record)
        (temporary / "project.tscproj").chmod(0o600)
        (temporary / "project.tscproj").write_bytes(encoded)
        (temporary / "project.tscproj").chmod(files["project.tscproj"]["mode"])
        for row, name in additions:
            target = temporary / name
            target.parent.mkdir(parents=True, exist_ok=True)
            path = Path(row["resolvedPath"])
            if row.get("svgPngs"):
                mode = stat.S_IMODE(path.stat().st_mode)
                svg = portable_svg(path, row)
                with target.open("xb") as stream:
                    stream.write(svg)
                target.chmod(mode)
            else:
                copy_snapshot(path, target, row)
        # Recheck the complete input tree, all source links/content, and ownership
        # after the copy; a retained inspection report never grants mutation.
        _, latest_raw, latest = inspect_bundle(source)
        if raw != latest_raw or latest != report:
            raise ValueError("input bundle or source files changed; inspect and stage again")
        project.ensure_closed(source / "project.tscproj")
        destination = project.source_manifest(candidate, encoded, temporary)
        validation = project.validate(candidate, temporary)
        if not destination["allSourcesBundled"] or not validation["ok"]:
            raise ValueError(
                "repair the staged source references or project structure before native use"
            )
        planned = tree(temporary)
        written = True
        if output.exists():
            if not output.is_dir() or tree(output) != planned:
                raise ValueError("output contains different data; choose a new .cmproj path")
            if any((output / name).stat().st_nlink != 1 for name in planned[1]):
                raise ValueError(
                    "output contains hard-linked files; choose a new independent .cmproj path"
                )
            written = False
        else:
            output.mkdir()
            reserved = output.stat()
            os.replace(temporary, output)
            reserved = None
        report.update(
            output=str(output),
            candidateSha256=project.digest(encoded),
            written=written,
            destination=project.source_manifest(candidate, encoded, output),
            validation=validation,
        )
        return report
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
        if reserved is not None and output.is_dir() and output.stat().st_ino == reserved.st_ino:
            output.rmdir()


def portable_svg(source: Path, row: dict[str, Any]) -> bytes:
    document = svg_images.read_document(source)
    if project.digest(document.raw) != row["sha256"]:
        raise ValueError(f"{source}: SVG changed before staging; rerun inspection")
    images = {}
    for png in row["svgPngs"]:
        path = Path(png["resolvedPath"])
        raw = lottie_images.read_file(path, "PNG")
        if project.digest(raw) != png["sha256"]:
            raise ValueError(f"{source}: PNG {path} changed before staging; rerun inspection")
        images[png["imageIndex"]] = raw
    try:
        return svg_images.embed_pngs(document, images)
    except ValueError as exc:
        raise ValueError(f"{source}: cannot embed SVG PNGs: {exc}") from exc


def publish_asset(temporary: Path, output: Path) -> None:
    """Publish a complete directory without replacing any existing entry."""
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(temporary), os.fsencode(output)
    if sys.platform == "darwin":
        rename_excl = 0x00000004
        result = libc.renamex_np(src, dst, rename_excl)
    elif sys.platform == "linux":
        at_fdcwd = -100
        rename_noreplace = 1
        result = libc.renameat2(at_fdcwd, src, at_fdcwd, dst, rename_noreplace)
    else:
        raise ValueError("publish the asset on macOS or Linux with exclusive rename support")
    if result != 0:
        error = ctypes.get_errno()
        if error == errno.EEXIST:
            raise ValueError("output already exists; choose a new .asset path")
        raise OSError(error, f"cannot publish asset: {os.strerror(error)}", output)


def select_asset_clips(doc: dict[str, Any], selected: set[int]) -> None:
    """Trim a single-scene donor in memory, keeping lane indices and child clocks."""
    tracks = project.scene_tracks(doc)[0]
    top = [clip for track in tracks for clip in track.get("medias", [])]
    timeline = doc["timeline"]
    paths = project.clip_paths(doc)
    ids = [node.get("id") for path, node in project.objects(timeline, "/timeline") if path in paths]
    if any(type(cid) is not int for cid in ids) or len(set(ids)) != len(ids):
        raise ValueError("repair missing, noninteger or duplicate clip IDs before selecting")
    top_ids = {clip["id"] for clip in top}
    for cid in sorted(selected - top_ids):
        reason = "is nested; select its top-level container" if cid in ids else "is unknown"
        raise ValueError(f"clip ID {cid} {reason}; use scene-0 top-level IDs from inspection")

    offset = min(project.number(clip["start"]) for clip in top if clip["id"] in selected)
    removed = top_ids - selected
    sources = doc.get("sourceBin", [])
    if not isinstance(sources, list) or any(
        not isinstance(entry, dict) or type(entry.get("id")) is not int for entry in sources
    ):
        raise ValueError("repair the source bin and its numeric IDs before selecting clips")

    # Timeline and lane controls are in the outer clock. Leave clip-local controls
    # on retained clips, but refuse ambiguous controls that would need remapping.
    if removed or offset:
        for owner in [timeline, doc, *tracks]:
            if any(
                owner.get(key)
                for key in ("parameters", "markers", "captions", "animationTracks", "zoomNPan")
            ):
                raise ValueError("use the whole timeline or resolve timeline/lane controls first")
        for _, node in project.objects(doc):
            if any(
                node.get(key)
                for key in (
                    "linkId",
                    "linkGroup",
                    "linkedClips",
                    "linkedGroup",
                    "linkedGroups",
                    "groupId",
                )
            ):
                raise ValueError("use the whole timeline for ambiguous linked clip groups")

        for clip in top:
            for _, node in project.objects(clip):
                if node.get("modifier") == "dynamicCaption":
                    raise ValueError("use the whole timeline to preserve dynamic caption bindings")
                if clip["id"] in removed and (
                    node.get("_type") == "Caption"
                    or any(
                        node.get(key)
                        for key in ("captions", "captionData", "toc", "markers", "animationTracks")
                    )
                ):
                    raise ValueError(
                        f"include clip ID {clip['id']} to preserve its captions, markers or animation"
                    )
                hotspot = node.get("hotspot")
                if (
                    clip["id"] in selected
                    and isinstance(hotspot, dict)
                    and hotspot.get("action") in (1, 3)
                ):
                    raise ValueError("use the whole timeline to preserve hotspot destinations")

    for track in tracks:
        medias = track.get("medias", [])
        local = {clip["id"]: clip for clip in medias}
        removed_starts = {project.number(clip["start"]) for clip in medias if clip["id"] in removed}
        removed_ends = {
            project.number(clip["start"]) + project.number(clip["duration"])
            for clip in medias
            if clip["id"] in removed
        }
        transitions = track.get("transitions", [])
        if not isinstance(transitions, list):
            raise ValueError("repair the lane transitions array before selecting")
        kept_transitions = []
        for transition in transitions:
            if not isinstance(transition, dict):
                raise ValueError("repair the lane transition before selecting")
            endpoints = [
                transition[key]
                for key in ("leftMedia", "rightMedia")
                if transition.get(key) is not None
            ]
            if not endpoints or any(type(cid) is not int or cid not in local for cid in endpoints):
                raise ValueError("repair transition endpoints before selecting")
            if selected.intersection(endpoints):
                if removed.intersection(endpoints):
                    raise ValueError("include both clips at the transition boundary")
                if len(endpoints) == 1:
                    clip = local[endpoints[0]]
                    start = project.number(clip["start"])
                    end = start + project.number(clip["duration"])
                    if (
                        transition.get("leftMedia") is None
                        and start in removed_ends
                        or transition.get("rightMedia") is None
                        and end in removed_starts
                    ):
                        raise ValueError("include the adjoining clip at the transition boundary")
                kept_transitions.append(transition)
        if "transitions" in track:
            track["transitions"] = kept_transitions
        if "medias" in track:
            track["medias"] = [clip for clip in medias if clip["id"] in selected]
        for clip in track.get("medias", []):
            members = [clip]
            if clip.get("_type") == "UnifiedMedia":
                for key in ("video", "audio"):
                    child = clip.get(key)
                    if not isinstance(child, dict) or project.number(
                        child.get("start")
                    ) != project.number(clip["start"]):
                        raise ValueError("repair linked A/V child start clocks before selecting")
                    members.append(child)
            start = project.number(clip["start"]) - offset
            for member in members:
                member["start"] = start.numerator if start.denominator == 1 else str(start)

    source_ids = {entry["id"] for entry in sources}
    referenced = set()
    paths = project.clip_paths(doc)
    for path, node in project.objects(timeline, "/timeline"):
        if path in paths:
            if error := project.source_reference_error(path, node, source_ids):
                raise ValueError(f"{error}; repair the selected clip's source reference")
            if "src" in node:
                referenced.add(node["src"])
    doc["sourceBin"] = [entry for entry in sources if entry["id"] in referenced]


def build_asset(
    source: Path,
    output: Path,
    expected: str,
    name: str,
    clip_ids: list[int] | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("supply the inspected project SHA-256")
    if not name.strip() or name in {".", ".."} or any(char in name for char in "/\\:\0"):
        raise ValueError("choose an asset name that is a single filename stem")
    if source.is_symlink() or source.suffix.lower() != ".cmproj" or not source.is_dir():
        raise ValueError("select a saved nonsymlink .cmproj bundle directory")
    source = source.resolve()
    target = source / "project.tscproj"
    if target.is_symlink() or not target.is_file():
        raise ValueError("select a bundle with a regular project.tscproj file")
    if output.suffix != ".asset":
        raise ValueError("choose a new .asset output directory")
    parent = output.parent.resolve(strict=True)
    output = parent / output.name
    if output.exists() or output.is_symlink():
        raise ValueError("output already exists; choose a new .asset path")
    if any(os.path.samefile(source, ancestor) for ancestor in output.parents):
        raise ValueError("choose an output outside the input bundle")
    # Filesystem identity, not path text: macOS paths are usually case-insensitive.
    if CAMTASIA_LIBRARY_ROOT.exists() and any(
        os.path.samefile(CAMTASIA_LIBRARY_ROOT, ancestor) for ancestor in output.parents
    ):
        raise ValueError("choose an output outside Camtasia's installed Library")
    project.ensure_closed(target)
    doc, raw = project.load(target, for_write=True)
    if project.digest(raw) != expected:
        raise ValueError("project changed; inspect the saved bundle and supply its current SHA-256")
    fields = ("width", "height", "version", "editRate", "timeline")
    if not all(field in doc for field in fields):
        raise ValueError("save a complete project with canvas dimensions, edit rate and timeline")
    if project.number(doc["editRate"]) <= 0:
        raise ValueError("save the project with a positive edit rate before building the asset")
    project.asset_timeline_end(doc, target)
    if clip_ids:
        select_asset_clips(doc, set(clip_ids))
    manifest = project.source_manifest(doc, raw, source)
    if not manifest["ok"]:
        raise ValueError("relink every missing, remote or foreign source before building the asset")

    candidate = {field: doc[field] for field in fields}
    entries = copy.deepcopy(doc.get("sourceBin", []))
    candidate.update(ident=name, clientName="Camtasia", sourceBin=entries, duration=0)
    filename = f"{name}.assetproj"
    used = {unicodedata.normalize("NFD", filename.casefold())}
    copies = []
    with tempfile.TemporaryDirectory(prefix=".camtasia-asset-", dir=parent) as folder:
        temporary = Path(folder)
        for row, entry in zip(manifest["sources"], entries, strict=True):
            path = Path(row["resolvedPath"])
            if path.suffix.lower() in FONT_SUFFIXES or any(
                part.lower().endswith(".app") for part in path.parts
            ):
                raise ValueError(
                    "retain physical fonts and application resources outside the asset"
                )
            stored = Path(row["storedPath"])
            basename = stored.name
            index = 0
            while unicodedata.normalize("NFD", basename.casefold()) in used:
                index += 1
                basename = f"{stored.stem}-{index}{stored.suffix}"
            used.add(unicodedata.normalize("NFD", basename.casefold()))
            copy_snapshot(path, temporary / basename, row)
            entry["src"] = "./" + basename
            copies.append(dict(sourceId=row["sourceId"], path=entry["src"], sha256=row["sha256"]))
        (temporary / filename).write_bytes(project.encode_document(candidate))
        project.ensure_closed(target)
        if target.read_bytes() != raw or project.source_manifest(doc, raw, source) != manifest:
            raise ValueError("input project or source files changed; inspect and build again")
        publish_asset(temporary, output)
    return dict(ok=True, asset=str(output), assetproj=str(output / filename), sources=copies)


def template_path(value: str) -> PurePosixPath:
    normalized = value.replace("\\", "/")
    path = PurePosixPath(normalized)
    if (
        not path.name
        or normalized.endswith("/")
        or path.is_absolute()
        or ".." in path.parts
        or "\0" in value
        or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", normalized)
    ):
        raise ValueError(f"unsafe template path {value!r}; use local relative paths")
    return path


def unpack_template(source: Path, root: Path) -> None:
    with zipfile.ZipFile(source) as archive:
        for member in archive.infolist():
            name = member.orig_filename.removesuffix("/")
            target = root / template_path(name)
            kind = stat.S_IFMT(member.external_attr >> 16)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR) or member.flag_bits & 1:
                raise ValueError(f"select a template ZIP with regular unencrypted files: {name!r}")
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(member) as inp, target.open("xb") as out:
                    shutil.copyfileobj(inp, out)


def rename_new_bundle(source: Path, output: Path) -> None:
    """Publish a complete directory with the host's exclusive rename."""
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        result = libc.renamex_np(
            os.fsencode(source), os.fsencode(output), 0x00000004
        )  # RENAME_EXCL
    elif sys.platform == "linux":
        result = libc.renameat2(
            -100, os.fsencode(source), -100, os.fsencode(output), 1
        )  # AT_FDCWD, RENAME_NOREPLACE
    else:
        raise ValueError("use macOS or Linux for exclusive bundle publication")
    if result != 0:
        code = ctypes.get_errno()
        if code == errno.EEXIST:
            raise FileExistsError("output already exists; choose a new .cmproj path")
        raise OSError(code, os.strerror(code), output)


def template_path_key(path: PurePosixPath) -> str:
    return unicodedata.normalize("NFC", path.as_posix()).casefold()


def write_template_bundle(root: Path, output: Path) -> dict[str, Any]:
    _, files = tree(root)
    templates = [name for name in files if Path(name).suffix.lower() == ".tsctemplate"]
    if len(templates) != 1 or Path(templates[0]).parent != Path("."):
        raise ValueError("select a template with exactly one top-level .tsctemplate file")
    template = templates[0]
    doc, _ = project.load(root / template)
    if doc.get("version") != "10.0":
        raise ValueError("select a format 10.0 template")
    info_path = "templateInfo.json"
    info = project.load(root / info_path)[0] if info_path in files else {}
    metadata = {template, info_path, f"{Path(template).stem}_Template_Preview.png"}
    companions = {}
    for name in files.keys() - metadata:
        path = template_path(name)
        if path.as_posix() != name:
            raise ValueError(f"unsafe template companion path {name!r}; use POSIX filenames")
        key = template_path_key(path)
        if key in companions:
            raise ValueError(f"ambiguous template companion path {name!r}; rename one companion")
        companions[key] = name

    entries = doc.get("sourceBin", [])
    if not isinstance(entries, list):
        raise ValueError("select a template with a sourceBin array")
    for index, entry in enumerate(entries):
        value = entry.get("src") if isinstance(entry, dict) else None
        if not isinstance(value, str):
            raise ValueError(f"/sourceBin/{index}/src must be a local relative path")
        path = template_path(value)
        companion = companions.get(template_path_key(path))
        if companion is None:
            raise ValueError(f"missing template companion {str(path)!r}; restore it and retry")
        entry["src"] = f"./media/{companion}"

    encoded = project.encode_document(doc)
    sha256 = project.digest(encoded)
    marker = dict(schema_version=1, Id=info.get("Id"), Name=info.get("Name"), projectSha256=sha256)
    with tempfile.TemporaryDirectory(prefix=".camtasia-template-", dir=output.parent) as folder:
        temporary = Path(folder)
        media = temporary / "media"
        media.mkdir()
        for name in companions.values():
            target = media / name
            target.parent.mkdir(parents=True, exist_ok=True)
            copy_snapshot(root / name, target, files[name])
        (temporary / "project.tscproj").write_bytes(encoded)
        validation = project.validate(doc, temporary)
        if not validation["ok"]:
            errors = "\n".join(validation["errors"])
            raise ValueError(f"repair template validation errors before staging:\n{errors}")
        (temporary / ".agentic-template.json").write_text(json.dumps(marker), encoding="utf-8")
        rename_new_bundle(temporary, output)
    return dict(
        schema_version=1,
        owner="camtasia-bundles",
        ok=True,
        output=str(output),
        candidateSha256=sha256,
        written=True,
        nativeVerified=False,
    )


def create_from_template(source: Path, output: Path) -> dict[str, Any]:
    if output.suffix.lower() != ".cmproj":
        raise ValueError("choose a new .cmproj output")
    output = output.parent.resolve(strict=True) / output.name
    if any(parent.suffix.lower() == ".cmproj" for parent in output.parents):
        raise ValueError("choose an output outside existing .cmproj bundles")
    if os.path.lexists(output):
        raise ValueError("output already exists; choose a new .cmproj path")
    if source.is_symlink():
        raise ValueError("select a nonsymlink template directory or .camtemplate ZIP")
    source = source.resolve(strict=True)
    if source.is_dir():
        if output.is_relative_to(source) or any(
            os.path.samefile(source, parent) for parent in output.parents
        ):
            raise ValueError("choose an output outside the template")
        return write_template_bundle(source, output)
    if source.suffix.lower() != ".camtemplate" or not source.is_file():
        raise ValueError("select a template directory or .camtemplate ZIP")
    with tempfile.TemporaryDirectory(prefix="camtasia-template-") as folder:
        root = Path(folder)
        unpack_template(source, root)
        return write_template_bundle(root, output)


def main(argv: list[str] | None = None) -> int:
    parser = ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    inspect = commands.add_parser("inspect")
    inspect.add_argument("project", type=Path)
    stage = commands.add_parser("stage")
    stage.add_argument("project", type=Path)
    stage.add_argument("--expected-sha256", required=True)
    stage.add_argument("--expected-svg-sha256")
    stage.add_argument("--copy-source", type=int, action="append", default=[])
    stage.add_argument("--output", type=Path, required=True)
    asset = commands.add_parser("asset")
    asset.add_argument("project", type=Path)
    asset.add_argument("--expected-sha256", required=True)
    asset.add_argument("--name", required=True)
    asset.add_argument("--clip-id", type=int, action="append", help="scene-0 top-level clip ID")
    asset.add_argument("--output", type=Path, required=True)
    template = commands.add_parser("template")
    template.add_argument("template", type=Path)
    template.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            result = inspect_bundle(args.project)[2]
        elif args.command == "template":
            result = create_from_template(args.template, args.output)
        elif args.command == "stage":
            result = stage_bundle(
                args.project,
                args.output,
                args.expected_sha256,
                args.copy_source,
                expected_svg=args.expected_svg_sha256,
            )
        else:
            result = build_asset(
                args.project, args.output, args.expected_sha256, args.name, args.clip_id
            )
        print(json.dumps(result, ensure_ascii=False))
        return 0 if result["ok"] else 1
    except (OSError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile, zlib.error) as exc:
        print(
            json.dumps(
                dict(
                    ok=False,
                    error=str(exc),
                    action="inspect the source bundle and choose a separate output",
                )
            ),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
