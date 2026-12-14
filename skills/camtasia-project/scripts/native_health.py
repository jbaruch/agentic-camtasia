#!/usr/bin/env python3
"""Read-only macOS preflight for serialized Camtasia verification.

Refuses additional native work while a CLThumbnailer remains, multiple editors
are running, or the system privacy service is unhealthy/has changed during a
verification operation. Also reads (never sends clicks or keys) the windows of
the running Camtasia process through System Events and reports any dialog or
sheet as a blocking problem. Does not launch/kill apps or alter permissions.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Any


def process_rows(text: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split(maxsplit=2)
        if len(parts) != 3 or not parts[0].isdigit() or not parts[1].isdigit():
            raise ValueError("Cannot parse process inventory; inspect macOS before native work")
        pid, parent = int(parts[0]), int(parts[1])
        if pid <= 0:
            raise ValueError("Invalid process identity; inspect macOS before native work")
        rows.append({"pid": pid, "parentPid": parent, "executable": parts[2]})
    return rows


def service_fields(text: str) -> dict[str, Any]:
    """Read launchd status; macOS 27 reports an exit reason instead of an exit code."""
    fields: dict[str, Any] = {}
    for key in ("state", "pid", "last exit code", "last exit reason", "properties"):
        match = re.search(r"^\t" + re.escape(key) + r" = ([^\n]+)$", text, re.MULTILINE)
        if match is not None:
            fields[key] = match[1].strip()
        elif key in ("state", "pid"):
            raise ValueError("Cannot read system privacy service status; stop native work")
    if not str(fields["pid"]).isdigit() or int(fields["pid"]) <= 0:
        raise ValueError("System privacy service has no live PID; stop native work")
    fields["pid"] = int(fields["pid"])
    return fields


def clean_last_exit(privacy: dict[str, Any]) -> bool:
    """Accept no prior exit, a zero code, or a launchd pressured (jetsam) idle exit."""
    if "last exit code" in privacy:
        return privacy["last exit code"] in ("(never exited)", "0")
    reason = privacy.get("last exit reason")
    if reason is None:
        return True
    pressured = "supports pressured exit" in privacy.get("properties", "")
    return reason == "OS_REASON_JETSAM" and pressured


def assess(processes: str, service: str, expected_tcc_pid: int | None = None) -> dict[str, Any]:
    rows, privacy = process_rows(processes), service_fields(service)
    thumbnailers = [row["pid"] for row in rows if Path(row["executable"]).name == "CLThumbnailer"]
    editor_rows = [row for row in rows if Path(row["executable"]).name == "Camtasia"]
    editors = [row["pid"] for row in editor_rows]
    problems = []
    if thumbnailers:
        problems.append(
            "Camtasia thumbnail helpers are still running; stop scheduling projects, "
            "observe their exit, and investigate persistent helpers before retrying"
        )
    if len(editors) > 1:
        problems.append("Multiple Camtasia editors are running; use one editor/project at a time")
    if privacy["state"] != "running" or not clean_last_exit(privacy):
        problems.append(
            "The system privacy service is not healthy; stop native automation and "
            "inspect macOS diagnostics without resetting permissions"
        )
    if not any(
        row["pid"] == privacy["pid"] and Path(row["executable"]).name == "tccd" for row in rows
    ):
        problems.append(
            "Privacy-service PID is absent from the process snapshot; recheck before acting"
        )
    if expected_tcc_pid is not None and privacy["pid"] != expected_tcc_pid:
        problems.append(
            "The system privacy service restarted during verification; stop native work"
        )
    return {
        "ok": not problems,
        "problems": problems,
        "thumbnailerPids": thumbnailers,
        "editorPids": editors,
        "editorProcesses": [
            {"pid": row["pid"], "executable": row["executable"]} for row in editor_rows
        ],
        "privacyService": privacy,
        "limits": "A preflight observes current health; it cannot guarantee future OS stability.",
    }


WINDOW_SCRIPT = """tell application "System Events"
	if not (exists process "Camtasia") then return ""
	set report to ""
	set windowNumber to 0
	repeat with w in windows of process "Camtasia"
		set windowNumber to windowNumber + 1
		try
			set sr to subrole of w
			if sr is missing value or sr is "" then error "Missing window subrole"
			if sr is "AXDialog" or sr is "AXSheet" then
				set report to report & my dialogRow(w, sr)
			end if
		on error number errNum
			set report to report & "windowStateUnreadable" & tab & windowNumber & tab & "subrole (" & errNum & ")" & linefeed
		end try
		try
			repeat with attachedSheet in (sheets of w)
				set report to report & my dialogRow(attachedSheet, "AXSheet")
			end repeat
		on error number errNum
			set report to report & "windowStateUnreadable" & tab & windowNumber & tab & "sheets (" & errNum & ")" & linefeed
		end try
	end repeat
	return report
end tell

on dialogRow(elementRef, dialogKind)
	set wt to ""
	set txt to ""
	tell application "System Events"
		try
			set elementName to name of elementRef
			if elementName is not missing value then set wt to elementName
		end try
		try
			repeat with s in (static texts of elementRef)
				try
					set txt to txt & (value of s as text) & " | "
				end try
			end repeat
		end try
	end tell
	return dialogKind & tab & wt & tab & txt & linefeed
end dialogRow"""


def dialog_observation(text: str) -> tuple[list[dict[str, str]], list[str]]:
    """Parse dialog and unreadable-window rows; malformed rows fail closed."""
    dialogs: list[dict[str, str]] = []
    problems: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3 or parts[0] not in ("AXDialog", "AXSheet", "windowStateUnreadable"):
            raise ValueError("Cannot parse Camtasia window state; stop native work")
        if parts[0] == "windowStateUnreadable":
            problems.append(
                f"windowStateUnreadable: Cannot read {parts[2]} for Camtasia window {parts[1]}; "
                "stop native work, check System Events access, and follow the recovery "
                "procedure in native-verification.md before retrying"
            )
            continue
        dialog = {"subrole": parts[0], "title": parts[1], "text": parts[2].strip()}
        dialogs.append(dialog)
        problems.append(
            "blockingDialog: Camtasia shows a "
            f"{dialog['subrole']} titled {dialog['title']!r} with text {dialog['text']!r}; "
            "stop native work and follow the recovery procedure in native-verification.md. "
            "Never answer the dialog"
        )
    return dialogs, problems


def read_dialogs(editor_pids: list[int]) -> tuple[list[dict[str, str]], list[str]]:
    """Read-only window check; access denial or a timeout is its own problem.

    Skipped when no editor runs, so the preflight triggers no System Events request.
    """
    if not editor_pids:
        return [], []
    try:
        result = subprocess.run(
            ["osascript", "-e", WINDOW_SCRIPT],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
    except subprocess.TimeoutExpired:
        return [], [
            "systemEventsTimeout: System Events did not answer for Camtasia windows within 5s; "
            "the editor may be blocked by a dialog. Stop native work and check for a dialog "
            "without answering it"
        ]
    if result.returncode != 0:
        return [], [
            "systemEventsAccess: System Events could not read Camtasia windows "
            f"({result.stderr.strip() or 'no diagnostic'}); window health is unknown, so stop "
            "native work until automation access is granted to the host terminal"
        ]
    return dialog_observation(result.stdout)


def require_healthy(expected_tcc_pid: int | None = None) -> dict[str, Any]:
    if sys.platform != "darwin":
        raise ValueError("Native health checks require macOS; continue portable inspection/staging")
    processes = subprocess.run(
        ["ps", "-axo", "pid=,ppid=,comm="],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    service = subprocess.run(
        ["launchctl", "print", "system/com.apple.tccd.system"],
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
    )
    report = assess(processes.stdout, service.stdout, expected_tcc_pid)
    dialogs, window_problems = read_dialogs(report["editorPids"])
    report["dialogs"] = dialogs
    report["problems"] = report["problems"] + window_problems
    report["ok"] = not report["problems"]
    if not report["ok"]:
        raise ValueError("; ".join(report["problems"]))
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-tcc-pid", type=int)
    args = parser.parse_args(argv)
    try:
        report = require_healthy(args.expected_tcc_pid)
        print(json.dumps(report))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        message = f"Native health: {exc}"
        print(message, file=sys.stderr)
        print(json.dumps({"ok": False, "error": message}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
