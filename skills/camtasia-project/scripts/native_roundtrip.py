#!/usr/bin/env python3
"""Back up a closed candidate, then save/close/reopen it through Camtasia.

macOS only. Lua readback compares loaded top-level clip lanes, timing, geometry,
and effect and animation counts with the original JSON. Use --schema with the
pinned upstream schema to audit the saved JSON against the matching build's
profile, including effect identifiers. Without it, schemaAudit is null.
Check the headless MP4 from export.py for rendered behavior.
The AppleScript touches only the document whose file URL matches the candidate.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
from typing import Any

import project
import native_health

SCHEMA_ERROR_LIMIT = 10


SUPPORTED_BUILD = project.SUPPORTED_BUILD
SUPPORTED_PROJECT = (
    "The plugin supports only Camtasia Mac 2027.0.2 (build 2027.147, project format 10.0). "
    "The owner must first open and save an older project in Camtasia 2027.0.2 "
    "before the plugin can edit it."
)
OTHER_DOCUMENTS_REFUSAL = "Other Camtasia documents are open"


def editor_recovery(error: str = "") -> str:
    guidance = ""
    if OTHER_DOCUMENTS_REFUSAL in error:
        guidance = "Stop, change nothing and record the open-documents state as a residual; no non-UI route closes another person's documents. "
    return guidance + (
        "Do not retry or write again until the failure has been investigated. "
        "Observe the operation already in progress and preserve project state and diagnostics. "
        "Run native_health.py to confirm one healthy editor and follow the failure procedure in the "
        "'Serialized native work and stability' section of references/native-verification.md. "
        "If a modal blocks automation, report it as a residual."
    )


def select_editor(
    document: dict[str, Any] | None, health: dict[str, Any], requested: Path | None = None
) -> dict[str, Any]:
    """Resolve the sole running Mac editor without launching an application."""
    editors = health.get("editorProcesses")
    if not isinstance(editors, list) or len(editors) != 1:
        raise ValueError(
            "launch Camtasia Mac 2027.0.2 (build 2027.147) with `open -a` as the sole editor, then retry"
        )
    editor = editors[0]
    if (
        not isinstance(editor, dict)
        or type(editor.get("pid")) is not int
        or editor["pid"] <= 0
        or not isinstance(editor.get("executable"), str)
    ):
        raise ValueError("cannot identify the running editor; repeat the native health check")
    executable = Path(editor["executable"]).resolve(strict=True)
    if executable.name != "Camtasia" or executable.parent.name != "MacOS":
        raise ValueError(
            "unexpected editor executable; launch the verified 2027.0.2 bundle with `open -a`"
        )
    contents = executable.parent.parent
    application = contents.parent
    if contents.name != "Contents" or application.suffix.lower() != ".app":
        raise ValueError(
            "cannot locate the editor bundle; launch the verified 2027.0.2 bundle with `open -a`"
        )
    if requested is not None and requested.expanduser().resolve() != application:
        raise ValueError(
            "the requested editor is not the running bundle; launch the verified 2027.0.2 bundle with `open -a`"
        )
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    if (
        not isinstance(info, dict)
        or info.get("CFBundleIdentifier") != "com.techsmith.camtasia"
        or info.get("CFBundleExecutable") != executable.name
        or not isinstance(info.get("CFBundleShortVersionString"), str)
    ):
        raise ValueError("cannot verify the running Camtasia identity; inspect its app bundle")
    app_version = info["CFBundleShortVersionString"]
    if (app_version, info.get("CFBundleVersion")) != SUPPORTED_BUILD:
        raise ValueError(
            "the running editor is not the verified native build; "
            "launch Camtasia Mac 2027.0.2 (build 2027.147) with `open -a`"
        )
    if document is not None and document.get("version") != "10.0":
        raise ValueError(
            f"the project format does not match this verified authoring build. {SUPPORTED_PROJECT}"
        )
    if document is not None and (
        not project.is_native_format10(document)
        or document["authoringClientName"]["version"] != app_version
    ):
        raise ValueError(
            f"the running editor does not match the project's Mac authoring build. {SUPPORTED_PROJECT}"
        )
    return {"app": str(application), "pid": editor["pid"], "version": app_version}


def roundtrip(
    path: Path, editor_app: Path | None = None, *, schema_path: Path | None = None
) -> dict[str, Any]:
    path = path.resolve()
    target = project.project_file(path)
    before, raw = project.load(target)
    report = project.validate(before, target.parent)
    if not report["ok"]:
        raise ValueError(
            "candidate has structural or native compatibility errors; validate it first"
        )
    project.ensure_closed(target)
    health_before = native_health.require_healthy()
    editor = select_editor(before, health_before, editor_app)
    schema = profile = None
    if schema_path is not None:
        try:
            import schema_audit
            from jsonschema.exceptions import SchemaError
        except ModuleNotFoundError as exc:
            if exc.name != "jsonschema":
                raise
            raise ValueError(
                "--schema requires jsonschema; install the verification extra"
            ) from exc
        try:
            schema = schema_audit.read_schema(schema_path, require_pinned=True)
            profile = schema_audit.read_profile(f"mac-{editor['version']}")
        except (OSError, ValueError, SchemaError) as exc:
            raise ValueError(
                f"cannot load {schema_path}; use the pinned schema from fetch: {exc}"
            ) from exc
        schema_audit.require_matching_profile(before, profile)
    backup = target.with_name(f"{target.stem}.before-native-{project.digest(raw)}.tscproj")
    try:
        with backup.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
    except FileExistsError:
        if backup.read_bytes() != raw:
            raise ValueError(
                f"backup collision at {backup}; preserve that file and choose another candidate"
            )
    script = Path(__file__).with_suffix(".applescript")
    backup_notice = (
        f"Original JSON is at {backup}. Preserve that backup. "
        "Once stable, use project.py validate on the candidate and project.py diff "
        "to compare the backup with the candidate."
    )
    # Lua sessions use select_editor from this module.
    import native_lua

    for _ in range(2):
        try:
            native_lua.applescript("empty", path, editor)
            native_lua.open_document(path, editor)
            result = subprocess.run(
                ["osascript", str(script), str(path), editor["app"]],
                capture_output=True,
                text=True,
                check=False,
                timeout=60,
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise ValueError(
                f"native invocation did not complete: {exc}. {backup_notice} {editor_recovery()}"
            ) from exc
        except ValueError as exc:
            recovery = editor_recovery(str(exc))
            detail = str(exc).removesuffix(recovery).rstrip()
            raise ValueError(
                f"native roundtrip failed: {detail} {backup_notice} {recovery}"
            ) from exc
        if result.returncode:
            error = result.stderr.strip()
            raise ValueError(
                f"native roundtrip failed: {error}. {backup_notice} {editor_recovery(error)}"
            )
        if Path(result.stdout.strip()).resolve() != path:
            raise ValueError(f"unexpected native response. {backup_notice} {editor_recovery()}")
    try:
        health_after = native_health.require_healthy(health_before["privacyService"]["pid"])
        if editor["pid"] not in health_after["editorPids"]:
            raise ValueError("the editor instance changed during native verification")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"native save returned but stability checks failed: {exc}. "
            f"{backup_notice} {editor_recovery()}"
        ) from exc
    try:
        after, saved = project.load(target)
    except (OSError, ValueError) as exc:
        raise ValueError(
            f"cannot read the native-saved candidate: {exc}. {backup_notice} {editor_recovery()} "
            "After investigation, restage a new candidate from the preserved backup."
        ) from exc
    if after.get("authoringClientName") != before.get("authoringClientName") or after.get(
        "version"
    ) != before.get("version"):
        raise ValueError(
            f"native save changed the editor/format identity. {backup_notice} {editor_recovery()}"
        )
    after_report = project.validate(after, target.parent)
    readback = {"clips": None, "mismatches": []}
    if after_report["ok"]:
        try:
            # Preserve the original clip expectations across Camtasia's save.
            loaded = native_lua.readback(
                path,
                before,
                argparse.Namespace(
                    editor_app=Path(editor["app"]), timeout=native_lua.DEFAULT_TIMEOUT
                ),
            )
            if loaded["editor"] != editor:
                raise ValueError("the editor instance changed before Lua readback")
            health_after = native_health.require_healthy(health_before["privacyService"]["pid"])
            if editor["pid"] not in health_after["editorPids"]:
                raise ValueError("the editor instance changed during native verification")
            readback = {"clips": loaded["clips"], "mismatches": loaded["mismatches"]}
        except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError) as exc:
            recovery = editor_recovery(str(exc))
            detail = str(exc).removesuffix(recovery).rstrip()
            raise ValueError(
                f"native save succeeded but loaded-state readback failed: {detail} "
                f"{backup_notice} {recovery}"
            ) from exc
    schema_result = None
    if schema is not None:
        import schema_audit
        from jsonschema.exceptions import SchemaError

        try:
            audited = schema_audit.audit(after, schema, profile)
        except (KeyError, ValueError, SchemaError) as exc:
            raise ValueError(
                f"native save succeeded but the schema audit could not complete: {exc}. "
                f"{backup_notice}"
            ) from exc
        errors = audited["errors"] + [
            {"message": message} for message in audited["nativeCompatibilityErrors"]
        ]
        schema_result = {"ok": audited["ok"], "errors": errors[:SCHEMA_ERROR_LIMIT]}
    return {
        "ok": after_report["ok"]
        and not readback["mismatches"]
        and (schema_result is None or schema_result["ok"]),
        "candidate": str(path),
        "editor": editor,
        "backup": str(backup),
        "beforeSha256": project.digest(raw),
        "afterSha256": project.digest(saved),
        "saveReopen": True,
        "renderVerified": False,
        "nativeHealth": {"before": health_before, "after": health_after},
        "authoringClient": after.get("authoringClientName"),
        "validation": after_report,
        "readback": readback,
        "schemaAudit": schema_result,
        "next": "Render with export.py and inspect the decoded MP4 for the requested behavior.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--editor-app", type=Path, help="Require this exact running Camtasia .app")
    parser.add_argument(
        "--schema", type=Path, help="Audit the saved project with this pinned schema"
    )
    args = parser.parse_args(argv)
    try:
        result = roundtrip(args.candidate, args.editor_app, schema_path=args.schema)
        print(json.dumps(result))
        if result["ok"]:
            return 0
        mismatches = result["readback"]["mismatches"]
        if mismatches:
            failure = f"loaded-state mismatch ({mismatches[0]}); inspect readback.mismatches"
        elif result["schemaAudit"] is not None and not result["schemaAudit"]["ok"]:
            failure = "schema audit failed; inspect schemaAudit.errors"
        else:
            failure = "saved project validation failed; inspect validation"
        print(
            f"Native roundtrip: {failure}. Preserve the backup at {result['backup']}",
            file=sys.stderr,
        )
        return 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Native roundtrip: {exc}", file=sys.stderr)
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
