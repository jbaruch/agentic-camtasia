from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import call, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import native_lua  # noqa: E402
import native_roundtrip  # noqa: E402
import project  # noqa: E402
import schema_audit  # noqa: E402


ROUNDTRIP_SCRIPT = Path(native_roundtrip.__file__).with_suffix(".applescript")
LUA_SCRIPT = Path(native_lua.__file__).with_suffix(".applescript")


class NativeRoundtripTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.bundle = Path(self.temp.name) / "Candidate with spaces.cmproj"
        self.bundle.mkdir()
        self.target = self.bundle / "project.tscproj"
        self.doc = {
            "version": "10.0",
            "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
            "width": 640,
            "height": 360,
            "editRate": 100,
            "timeline": {"sceneTrack": {"scenes": [{"csml": {"tracks": []}}]}},
        }
        self.raw = json.dumps(self.doc).encode()
        self.target.write_bytes(self.raw)
        self.app = self.make_editor("Camtasia 2027.app", "2027.0.2", "2027.147")
        self.editor = {"app": str(self.app.resolve()), "pid": 731, "version": "2027.0.2"}
        self.health_report = self.editor_health(self.app)
        health = patch.object(
            native_roundtrip.native_health,
            "require_healthy",
            return_value=self.health_report,
        )
        health.start()
        self.addCleanup(health.stop)

    def make_editor(self, name: str, version: str, build: str) -> Path:
        app = Path(self.temp.name) / "Editors with spaces" / name
        executable = app / "Contents/MacOS/Camtasia"
        executable.parent.mkdir(parents=True)
        executable.write_text("not executable; metadata-only unit fixture")
        (app / "Contents/Info.plist").write_bytes(
            plistlib.dumps(
                {
                    "CFBundleIdentifier": "com.techsmith.camtasia",
                    "CFBundleExecutable": "Camtasia",
                    "CFBundleShortVersionString": version,
                    "CFBundleVersion": build,
                }
            )
        )
        return app

    def editor_health(self, app: Path) -> dict:
        return {
            "ok": True,
            "privacyService": {"pid": 409},
            "editorPids": [731],
            "editorProcesses": [{"pid": 731, "executable": str(app / "Contents/MacOS/Camtasia")}],
        }

    def test_original_bytes_are_backed_up_before_native_execution(self) -> None:
        def native(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.assertEqual(args[-1], str(self.app.resolve()))
            backups = list(self.bundle.glob("*.before-native-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_bytes(), self.raw)
            changed = dict(self.doc, title="Native save")
            self.target.write_text(json.dumps(changed))
            return subprocess.CompletedProcess(args, 0, str(self.bundle) + "\n", "")

        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", side_effect=native) as run,
            patch.object(native_lua, "session", return_value=([], self.editor)),
        ):
            result = native_roundtrip.roundtrip(self.bundle)
        candidate, app = str(self.bundle.resolve()), self.editor["app"]
        self.assertEqual(
            run.call_args_list,
            [
                call(
                    ["osascript", str(LUA_SCRIPT), "empty", candidate, app],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=90,
                ),
                call(["open", "-a", app, candidate], check=True, timeout=30),
                call(
                    ["osascript", str(LUA_SCRIPT), "check", candidate, app],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=90,
                ),
                call(
                    ["osascript", str(ROUNDTRIP_SCRIPT), candidate, app],
                    capture_output=True,
                    text=True,
                    check=False,
                    timeout=60,
                ),
            ]
            * 2,
        )
        self.assertTrue(result["saveReopen"])
        self.assertFalse(result["renderVerified"])
        self.assertNotEqual(result["beforeSha256"], result["afterSha256"])
        self.assertEqual(result["editor"]["app"], str(self.app.resolve()))
        self.assertEqual(result["readback"], {"clips": 0, "mismatches": []})
        self.assertIsNone(result["schemaAudit"])

    def test_invalid_saved_candidate_skips_readback(self) -> None:
        def save(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.target.write_text(json.dumps(dict(self.doc, timeline={})))
            return subprocess.CompletedProcess(args, 0, str(self.bundle), "")

        with (
            patch.object(project, "ensure_closed"),
            patch.object(subprocess, "run", side_effect=save),
            patch.object(native_lua, "session") as session,
        ):
            result = native_roundtrip.roundtrip(self.bundle)
        self.assertFalse(result["ok"])
        self.assertFalse(result["validation"]["ok"])
        self.assertEqual(result["readback"], {"clips": None, "mismatches": []})
        session.assert_not_called()

    def test_readback_timeout_preserves_open_document_and_names_backup(self) -> None:
        stdout, stderr = StringIO(), StringIO()
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, str(self.bundle), ""),
            ),
            patch.object(
                native_lua, "preflight", return_value=(self.health_report, self.editor, self.app)
            ),
            patch.object(
                native_lua, "call_mcp", side_effect=subprocess.TimeoutExpired("CamtasiaMCP", 60)
            ),
            patch.object(
                native_lua, "applescript", wraps=native_lua.applescript
            ) as document_command,
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = native_roundtrip.main([str(self.bundle)])
        self.assertEqual(
            [command.args[0] for command in document_command.call_args_list],
            ["empty", "check", "empty", "check", "check"],
        )
        self.assertEqual(status, 1)
        error = json.loads(stdout.getvalue())["error"]
        self.assertIn("timed out", error)
        self.assertEqual(error.count(native_roundtrip.editor_recovery()), 1)
        self.assertNotIn("inspect Camtasia before retrying", error)
        (backup,) = self.bundle.glob("*.before-native-*")
        self.assertEqual(backup.read_bytes(), self.raw)
        self.assertIn(str(backup.resolve()), error)
        self.assertIn(error, stderr.getvalue())

    def test_readback_os_error_names_retained_original_backup(self) -> None:
        stdout, stderr = StringIO(), StringIO()
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                subprocess,
                "run",
                return_value=subprocess.CompletedProcess([], 0, str(self.bundle), ""),
            ),
            patch.object(native_lua, "readback", side_effect=OSError("readback I/O failed")),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = native_roundtrip.main([str(self.bundle)])

        self.assertEqual(status, 1)
        error = json.loads(stdout.getvalue())["error"]
        self.assertIn("loaded-state readback failed: readback I/O failed", error)
        (backup,) = self.bundle.glob("*.before-native-*")
        self.assertEqual(backup.read_bytes(), self.raw)
        self.assertIn(str(backup.resolve()), error)
        self.assertIn(error, stderr.getvalue())

    def test_loaded_state_controls_roundtrip_exit_status(self) -> None:
        for case in ("matches", "retimed clip", "invalid reply row", "missing reply field"):
            with self.subTest(case=case):
                clip = {
                    "id": 5,
                    "_type": "Callout",
                    "start": 0,
                    "duration": 100,
                    "mediaStart": 0,
                    "mediaDuration": 100,
                    "scalar": 1,
                }
                doc = dict(
                    self.doc,
                    version="10.0",
                    authoringClientName=dict(self.doc["authoringClientName"], version="2027.0.2"),
                    timeline={
                        "sceneTrack": {"scenes": [{"csml": {"tracks": [{"medias": [clip]}]}}]}
                    },
                )
                raw = json.dumps(doc).encode()
                self.target.write_bytes(raw)

                def save(args, **kwargs):
                    if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                        return subprocess.CompletedProcess(args, 0, "", "")
                    # Model clip retiming during save, plus the normal ID renumbering.
                    clip["id"] = 6
                    if case == "retimed clip":
                        clip["duration"] = 90
                    self.target.write_text(json.dumps(doc))
                    return subprocess.CompletedProcess(args, 0, str(self.bundle) + "\n", "")

                def reopen(*args):
                    saved, _ = project.load(self.target)
                    self.assertEqual(native_lua.top_clips(saved)[0]["id"], 6)
                    if case == "invalid reply row":
                        return [None], self.editor
                    if case == "missing reply field":
                        return [{"lane": 1}], self.editor
                    return native_lua.expected(saved), self.editor

                stdout, stderr = StringIO(), StringIO()
                with (
                    patch.object(project, "ensure_closed"),
                    patch.object(native_roundtrip.subprocess, "run", side_effect=save),
                    patch.object(native_lua, "session", side_effect=reopen),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    status = native_roundtrip.main([str(self.bundle)])
                result = json.loads(stdout.getvalue())
                self.assertEqual(status, 0 if case == "matches" else 1)
                self.assertEqual(result["ok"], case == "matches")
                if case in ("invalid reply row", "missing reply field"):
                    self.assertIn("loaded-state readback failed", result["error"])
                    self.assertIn(result["error"], stderr.getvalue())
                    backup = self.target.with_name(
                        f"{self.target.stem}.before-native-{project.digest(raw)}.tscproj"
                    )
                    self.assertIn(str(backup), result["error"])
                    self.assertEqual(backup.read_bytes(), raw)
                else:
                    self.assertTrue(result["saveReopen"])
                    self.assertTrue(result["validation"]["ok"])
                    self.assertEqual(result["readback"]["clips"], 1)
                    self.assertEqual(
                        result["readback"]["mismatches"],
                        ["lane 1 clip 1 (id 5): duration JSON 100 vs Camtasia 90"]
                        if case == "retimed clip"
                        else [],
                    )
                    if case == "retimed clip":
                        self.assertIn(result["readback"]["mismatches"][0], stderr.getvalue())
                        self.assertIn(result["backup"], stderr.getvalue())

    def test_schema_audit_checks_saved_effect_id_when_loaded_counts_match(self) -> None:
        effect = {"effectName": "ColorAdjustment"}
        clip = dict(
            id=5,
            _type="Callout",
            start=0,
            duration=100,
            mediaStart=0,
            mediaDuration=100,
            scalar=1,
            effects=[effect],
        )
        doc = dict(
            self.doc,
            version="10.0",
            authoringClientName=dict(self.doc["authoringClientName"], version="2027.0.2"),
            timeline={"sceneTrack": {"scenes": [{"csml": {"tracks": [{"medias": [clip]}]}}]}},
        )
        raw = json.dumps(doc).encode()
        schema_path = Path(self.temp.name) / "schema.json"
        effect_schema = {"properties": {"effectName": {"enum": ["ColorAdjustment"]}}}
        clip_schema = {"properties": {"effects": {"items": {"$ref": "#/definitions/effect"}}}}
        track_schema = {"properties": {"medias": {"items": clip_schema}}}
        csml_schema = {"properties": {"tracks": {"items": track_schema}}}
        scene_track_schema = {
            "properties": {"scenes": {"items": {"properties": {"csml": csml_schema}}}}
        }
        timeline_schema = {"properties": {"sceneTrack": scene_track_schema}}
        schema = {
            "properties": {"timeline": timeline_schema},
            "definitions": {"effect": effect_schema},
        }
        schema_bytes = json.dumps(schema).encode()
        schema_path.write_bytes(schema_bytes)
        profile_path = Path(self.temp.name) / "mac-2027.0.2-profile.json"
        profile_path.write_text(
            json.dumps(
                {
                    "id": "mac-2027.0.2-fixture",
                    "appliesTo": {
                        "formatVersion": doc["version"],
                        "authoringClient": doc["authoringClientName"],
                    },
                    "changes": [
                        {
                            "operation": "append-enum",
                            "path": ["definitions", "effect", "properties", "effectName", "enum"],
                            "value": "Border",
                        }
                    ],
                }
            )
        )

        for effect_name, expected_status in (("Border", 0), ("ProbeUnknownEffect", 1)):
            with self.subTest(effect_name=effect_name):
                self.target.write_bytes(raw)

                def save(args, **kwargs):
                    if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                        return subprocess.CompletedProcess(args, 0, "", "")
                    effect["effectName"] = effect_name
                    self.target.write_text(json.dumps(doc))
                    return subprocess.CompletedProcess(args, 0, str(self.bundle) + "\n", "")

                def reopen(*args):
                    saved, _ = project.load(self.target)
                    return native_lua.expected(saved), self.editor

                stdout, stderr = StringIO(), StringIO()
                with (
                    patch.object(project, "ensure_closed"),
                    patch.object(native_roundtrip.subprocess, "run", side_effect=save),
                    patch.object(native_lua, "session", side_effect=reopen),
                    patch.object(schema_audit, "PROFILE_FILES", {"mac-2027.0.2": profile_path}),
                    patch.object(schema_audit, "UPSTREAM_SHA256", project.digest(schema_bytes)),
                    redirect_stdout(stdout),
                    redirect_stderr(stderr),
                ):
                    status = native_roundtrip.main([str(self.bundle), "--schema", str(schema_path)])
                result = json.loads(stdout.getvalue())
                self.assertEqual(status, expected_status)
                self.assertEqual(result["ok"], expected_status == 0)
                self.assertTrue(result["saveReopen"])
                self.assertTrue(result["validation"]["ok"])
                self.assertEqual(result["readback"], {"clips": 1, "mismatches": []})
                audit = result["schemaAudit"]
                self.assertEqual(audit["ok"], expected_status == 0)
                if expected_status:
                    self.assertIn("schema audit failed", stderr.getvalue())
                    self.assertIn(result["backup"], stderr.getvalue())
                    self.assertEqual(len(audit["errors"]), 1)
                    self.assertTrue(audit["errors"][0]["path"].endswith("/effects/0/effectName"))
                    self.assertIn(effect_name, audit["errors"][0]["message"])
                else:
                    self.assertEqual(audit["errors"], [])

    def test_unpinned_schema_is_refused_before_backup_or_automation(self) -> None:
        schema_path = Path(self.temp.name) / "schema.json"
        schema_path.write_text("{}")
        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "requires the reviewed upstream schema hash"):
                native_roundtrip.roundtrip(self.bundle, schema_path=schema_path)
        run.assert_not_called()
        self.assertFalse(list(self.bundle.glob("*.before-native-*")))

    def test_schema_profile_mismatch_is_refused_before_backup_or_automation(self) -> None:
        schema_path = Path(self.temp.name) / "schema.json"
        schema_path.write_text("{}")
        profile = {
            "appliesTo": {
                "formatVersion": "9.0",
                "authoringClient": self.doc["authoringClientName"],
            }
        }

        stdout, stderr = StringIO(), StringIO()
        with (
            patch.object(project, "ensure_closed"),
            patch.object(subprocess, "run") as run,
            patch.object(schema_audit, "UPSTREAM_SHA256", project.digest(b"{}")),
            patch.object(schema_audit, "read_profile", return_value=profile),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = native_roundtrip.main([str(self.bundle), "--schema", str(schema_path)])

        self.assertEqual(status, 1)
        error = json.loads(stdout.getvalue())["error"]
        self.assertIn("compatibility profile does not match", error)
        self.assertIn(error, stderr.getvalue())
        run.assert_not_called()
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.assertFalse(list(self.bundle.glob("*.before-native-*")))

    def test_missing_schema_profile_path_names_retained_original_backup(self) -> None:
        schema_path = Path(self.temp.name) / "schema.json"
        schema_path.write_text("{}")
        saved = json.dumps(dict(self.doc, title="Native save")).encode()

        def save(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.target.write_bytes(saved)
            return subprocess.CompletedProcess(args, 0, str(self.bundle), "")

        stdout, stderr = StringIO(), StringIO()
        with (
            patch.object(project, "ensure_closed"),
            patch.object(subprocess, "run", side_effect=save),
            patch.object(native_lua, "session", return_value=([], self.editor)),
            patch.object(schema_audit, "UPSTREAM_SHA256", project.digest(b"{}")),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            status = native_roundtrip.main([str(self.bundle), "--schema", str(schema_path)])

        self.assertEqual(status, 1)
        error = json.loads(stdout.getvalue())["error"]
        self.assertIn("schema audit could not complete: 'definitions'", error)
        (backup,) = self.bundle.glob("*.before-native-*")
        self.assertEqual(backup.read_bytes(), self.raw)
        self.assertEqual(self.target.read_bytes(), saved)
        self.assertIn(str(backup.resolve()), error)
        self.assertIn(error, stderr.getvalue())

    def test_open_failure_stops_before_save(self) -> None:
        candidate, app = str(self.bundle.resolve()), self.editor["app"]
        opening = ["open", "-a", app, candidate]
        check = ["osascript", str(LUA_SCRIPT), "check", candidate, app]
        for failure, message, tail in (
            (subprocess.CalledProcessError(1, opening), "did not complete", [opening]),
            (
                subprocess.CompletedProcess(check, 1, "", "wrong project"),
                "wrong project",
                [opening, check],
            ),
            (
                subprocess.CompletedProcess(check, 1, "", "still loading (3)"),
                "did not finish opening",
                [opening, check],
            ),
        ):

            def invoke(args, **kwargs):
                if args == opening and isinstance(failure, subprocess.CalledProcessError):
                    raise failure
                if args == check:
                    return failure
                return subprocess.CompletedProcess(args, 0, "", "")

            with (
                self.subTest(message=message),
                patch.object(project, "ensure_closed"),
                patch.object(subprocess, "run", side_effect=invoke) as run,
                patch.object(
                    native_lua.time, "monotonic", side_effect=[0, native_lua.OPEN_WAIT + 1]
                ),
                self.assertRaisesRegex(ValueError, message + ".*Original JSON.*Do not retry"),
            ):
                native_roundtrip.roundtrip(self.bundle)
            self.assertEqual(
                [command.args[0] for command in run.call_args_list],
                [["osascript", str(LUA_SCRIPT), "empty", candidate, app], *tail],
            )
            (backup,) = self.bundle.glob("*.before-native-*")
            self.assertEqual(backup.read_bytes(), self.raw)
            self.assertEqual(self.target.read_bytes(), self.raw)

    def test_native_failure_keeps_original_and_names_backup(self) -> None:
        for refusal in (
            "Other Camtasia documents are open; stop and record the open-documents state as a residual before running the native adapter",
            "Expected only the requested candidate; no document was saved",
            "Camtasia did not open the requested candidate; no document was saved",
        ):
            result = subprocess.CompletedProcess([], 1, "", f"execution error: {refusal} (-2700)")
            with (
                self.subTest(refusal=refusal),
                patch.object(project, "ensure_closed"),
                patch.object(native_roundtrip.subprocess, "run", return_value=result),
                self.assertRaisesRegex(
                    ValueError,
                    r"Original JSON is at .*before-native-.*\.tscproj.*Preserve that backup.*"
                    r"Do not retry or write again",
                ) as raised,
            ):
                native_roundtrip.roundtrip(self.bundle)
            self.assertIn(refusal, str(raised.exception))
            self.assertIn("project.py validate", str(raised.exception))
            self.assertIn("project.py diff", str(raised.exception))
            if refusal.startswith("Other Camtasia documents"):
                self.assertIn(
                    "record the open-documents state as a residual",
                    str(raised.exception),
                )
            self.assertNotIn("kill ", str(raised.exception))
        self.assertEqual(self.target.read_bytes(), self.raw)
        backups = list(self.bundle.glob("*.before-native-*"))
        self.assertEqual([backup.read_bytes() for backup in backups], [self.raw])

    def test_live_project_is_refused_before_backup_or_automation(self) -> None:
        with (
            patch.object(project, "ensure_closed", side_effect=ValueError("open")),
            patch.object(native_roundtrip.subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "open"):
                native_roundtrip.roundtrip(self.bundle)
        run.assert_not_called()
        self.assertEqual(list(self.bundle.glob("*.before-native-*")), [])

    def test_wrong_native_document_response_is_an_error(self) -> None:
        result = subprocess.CompletedProcess([], 0, "/another/project.cmproj\n", "")
        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", return_value=result),
        ):
            with self.assertRaisesRegex(
                ValueError, "unexpected native response.*Original JSON.*Do not retry or write again"
            ) as raised:
                native_roundtrip.roundtrip(self.bundle)
        self.assertNotIn("kill ", str(raised.exception))

    def test_unhealthy_desktop_is_refused_before_backup_and_automation(self) -> None:
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                native_roundtrip.native_health,
                "require_healthy",
                side_effect=ValueError("helpers still running"),
            ),
            patch.object(native_roundtrip.subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "helpers still running"):
                native_roundtrip.roundtrip(self.bundle)
        run.assert_not_called()
        self.assertEqual(list(self.bundle.glob("*.before-native-*")), [])
        self.assertEqual(self.target.read_bytes(), self.raw)

    def test_post_save_instability_names_retained_original_backup(self) -> None:
        response = subprocess.CompletedProcess([], 0, str(self.bundle) + "\n", "")
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                native_roundtrip.native_health,
                "require_healthy",
                side_effect=[
                    self.health_report,
                    ValueError("privacy service restarted"),
                ],
            ),
            patch.object(native_roundtrip.subprocess, "run", return_value=response),
        ):
            with self.assertRaisesRegex(ValueError, "stability checks failed.*Original JSON"):
                native_roundtrip.roundtrip(self.bundle)
        self.assertEqual(list(self.bundle.glob("*.before-native-*"))[0].read_bytes(), self.raw)

    def test_selection_follows_running_bundle_even_with_two_installed_copies(self) -> None:
        other = self.make_editor("Camtasia 2027 Copy.app", "2027.0.2", "2027.147")
        selected = native_roundtrip.select_editor(self.doc, self.editor_health(other))
        self.assertEqual(selected, {"app": str(other.resolve()), "pid": 731, "version": "2027.0.2"})
        with self.assertRaisesRegex(ValueError, "requested editor"):
            native_roundtrip.select_editor(self.doc, self.editor_health(other), self.app)

    def test_known_editor_with_mismatched_project_format_is_refused(self) -> None:
        with self.assertRaisesRegex(
            ValueError,
            r"project format.*supports only Camtasia Mac 2027\.0\.2 "
            r"\(build 2027\.147, project format 10\.0\).*"
            r"owner must first open and save an older project in Camtasia 2027\.0\.2",
        ):
            native_roundtrip.select_editor(dict(self.doc, version="9.0"), self.health_report)

    def test_selection_accepts_supported_project_and_requested_editor(self) -> None:
        result = native_roundtrip.select_editor(self.doc, self.health_report, self.app)
        self.assertEqual(result["version"], "2027.0.2")

    def test_supported_editor_refuses_project_with_different_authoring_version(self) -> None:
        doc = dict(
            self.doc,
            authoringClientName={"name": "Camtasia", "platform": "Mac", "version": "2026.2.5"},
        )
        with self.assertRaisesRegex(
            ValueError,
            r"plugin supports only Camtasia Mac 2027\.0\.2 \(build 2027\.147, project format 10\.0\)\. "
            r"The owner must first open and save an older project in Camtasia 2027\.0\.2 "
            r"before the plugin can edit it\.",
        ):
            native_roundtrip.select_editor(doc, self.health_report)

    def test_unsupported_app_pairs_are_refused_before_backup_or_automation(self) -> None:
        cases = [
            ("2025.0.3", "2025.1022", "9.0"),
            ("2026.2.4", "2026.132", "10.0"),
            ("2026.2.5", "2026.136", "10.0"),
            ("2027.0.2", "2026.136", "10.0"),
            ("2026.2.5", "2027.147", "10.0"),
            ("2027.0.3", "2027.147", "10.0"),
            ("2027.0.3", "2027.148", "10.0"),
        ]
        for version, build, project_format in cases:
            app = self.make_editor(f"Camtasia {version}-{build}.app", version, build)
            doc = dict(
                self.doc,
                version=project_format,
                authoringClientName={"name": "Camtasia", "platform": "Mac", "version": version},
            )
            original = json.dumps(doc).encode()
            self.target.write_bytes(original)
            with (
                self.subTest(version=version, build=build),
                patch.object(project, "ensure_closed"),
                patch.object(
                    native_roundtrip.native_health,
                    "require_healthy",
                    return_value=self.editor_health(app),
                ),
                patch.object(native_roundtrip.subprocess, "run") as run,
            ):
                with self.assertRaisesRegex(ValueError, "verified native build"):
                    native_roundtrip.roundtrip(self.bundle, app)
                run.assert_not_called()
                self.assertEqual(list(self.bundle.glob("*.before-native-*")), [])
                self.assertEqual(self.target.read_bytes(), original)

    def test_extra_authoring_field_blocks_multiscene_roundtrip_without_schema(self) -> None:
        self.doc["authoringClientName"]["build"] = "2027.147"
        self.doc["timeline"]["sceneTrack"]["scenes"].append({"csml": {"tracks": []}})
        original = json.dumps(self.doc).encode()
        self.target.write_bytes(original)
        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run") as run,
        ):
            with self.assertRaisesRegex(ValueError, "authoring build"):
                native_roundtrip.roundtrip(self.bundle)
            run.assert_not_called()
        self.assertEqual(list(self.bundle.glob("*.before-native-*")), [])
        self.assertEqual(self.target.read_bytes(), original)

    def test_supported_project_requires_a_running_supported_editor(self) -> None:
        old_app = self.make_editor("Camtasia 2026.app", "2026.2.4", "2026.132")
        cases = [
            (dict(self.health_report, editorProcesses=[]), "sole editor"),
            (self.editor_health(old_app), "verified native build"),
        ]
        for report, error in cases:
            with (
                self.subTest(error=error),
                patch.object(project, "ensure_closed"),
                patch.object(
                    native_roundtrip.native_health, "require_healthy", return_value=report
                ),
                patch.object(native_roundtrip.subprocess, "run") as run,
            ):
                with self.assertRaisesRegex(ValueError, error):
                    native_roundtrip.roundtrip(self.bundle)
                run.assert_not_called()
                self.assertEqual(list(self.bundle.glob("*.before-native-*")), [])
                self.assertEqual(self.target.read_bytes(), self.raw)

    def test_unidentified_or_non_mac_projects_are_refused(self) -> None:
        for identity in [
            None,
            {"name": "Camtasia", "platform": "Windows", "version": "2027.0.2"},
            {"name": "Other", "platform": "Mac", "version": "2027.0.2"},
        ]:
            with (
                self.subTest(identity=identity),
                self.assertRaisesRegex(ValueError, "authoring build"),
            ):
                native_roundtrip.select_editor(
                    dict(self.doc, authoringClientName=identity), self.health_report
                )

    def test_wrong_app_identity_and_non_bundle_process_paths_are_refused(self) -> None:
        info = self.app / "Contents/Info.plist"
        data = plistlib.loads(info.read_bytes())
        data["CFBundleIdentifier"] = "other.app"
        info.write_bytes(plistlib.dumps(data))
        with self.assertRaisesRegex(ValueError, "verify"):
            native_roundtrip.select_editor(self.doc, self.health_report)
        with self.assertRaises(ValueError):
            native_roundtrip.select_editor(
                self.doc, {"editorProcesses": [{"pid": 731, "executable": str(self.target)}]}
            )

    def test_editor_restart_during_save_retains_the_original_backup(self) -> None:
        response = subprocess.CompletedProcess([], 0, str(self.bundle) + "\n", "")
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                native_roundtrip.native_health,
                "require_healthy",
                side_effect=[self.health_report, dict(self.health_report, editorPids=[732])],
            ),
            patch.object(native_roundtrip.subprocess, "run", return_value=response),
        ):
            with self.assertRaisesRegex(ValueError, "editor instance changed.*Original JSON"):
                native_roundtrip.roundtrip(self.bundle)
        self.assertEqual(list(self.bundle.glob("*.before-native-*"))[0].read_bytes(), self.raw)

    def test_unreadable_native_save_points_to_restage_from_original(self) -> None:
        def native(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.target.write_bytes(b"{")
            return subprocess.CompletedProcess(args, 0, str(self.bundle), "")

        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", side_effect=native),
            self.assertRaisesRegex(ValueError, "cannot read.*restage.*backup") as raised,
        ):
            native_roundtrip.roundtrip(self.bundle)
        (backup,) = self.bundle.glob("*.before-native-*")
        self.assertIn(str(backup), str(raised.exception))
        self.assertEqual(backup.read_bytes(), self.raw)
        self.assertEqual(self.target.read_bytes(), b"{")

    def test_native_format_conversion_is_reported_instead_of_certified(self) -> None:
        def native(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.target.write_text(json.dumps(dict(self.doc, version="9.0")))
            return subprocess.CompletedProcess(args, 0, str(self.bundle) + "\n", "")

        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", side_effect=native),
        ):
            with self.assertRaisesRegex(ValueError, "changed the editor/format identity"):
                native_roundtrip.roundtrip(self.bundle)
        self.assertEqual(list(self.bundle.glob("*.before-native-*"))[0].read_bytes(), self.raw)

    def test_invocation_timeout_names_the_retained_original(self) -> None:
        with (
            patch.object(project, "ensure_closed"),
            patch.object(
                native_roundtrip.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired("osascript", 60),
            ),
        ):
            with self.assertRaisesRegex(
                ValueError,
                r"did not complete.*Original JSON is at.*Preserve that backup.*"
                r"Do not retry or write again.*preserve project state and diagnostics.*"
                r"Run native_health\.py.*Serialized native work and stability.*"
                r"references/native-verification\.md",
            ) as raised:
                native_roundtrip.roundtrip(self.bundle)
        backup = list(self.bundle.glob("*.before-native-*"))[0]
        self.assertIn(str(backup), str(raised.exception))
        self.assertEqual(backup.read_bytes(), self.raw)

    def test_apple_event_timeout_points_to_failure_procedure(self) -> None:
        result = subprocess.CompletedProcess(
            [], 1, "", "execution error: AppleEvent timed out. (-1712)"
        )
        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", return_value=result),
            self.assertRaisesRegex(
                ValueError,
                r"AppleEvent timed out.*Original JSON is at.*Do not retry or write again.*"
                r"Observe the operation.*Run native_health\.py.*"
                r"Serialized native work and stability.*references/native-verification\.md",
            ) as raised,
        ):
            native_roundtrip.roundtrip(self.bundle)
        for instruction in ("kill ", "relaunch", "rerun", "open -a"):
            self.assertNotIn(instruction, str(raised.exception))

    def test_unreadable_native_save_names_the_retained_original(self) -> None:
        def native(args, **kwargs):
            if args[:2] != ["osascript", str(ROUNDTRIP_SCRIPT)]:
                return subprocess.CompletedProcess(args, 0, "", "")
            self.target.write_text('{"version":')
            return subprocess.CompletedProcess(args, 0, str(self.bundle) + "\n", "")

        with (
            patch.object(project, "ensure_closed"),
            patch.object(native_roundtrip.subprocess, "run", side_effect=native),
        ):
            with self.assertRaisesRegex(ValueError, "cannot read.*Original JSON is at"):
                native_roundtrip.roundtrip(self.bundle)
        self.assertEqual(list(self.bundle.glob("*.before-native-*"))[0].read_bytes(), self.raw)


if __name__ == "__main__":
    unittest.main()
