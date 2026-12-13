from __future__ import annotations

import contextlib
from fractions import Fraction
import io
import json
import os
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import export  # noqa: E402
import font_resources  # noqa: E402
import project  # noqa: E402
from test_font_resources import font_file  # noqa: E402
from test_lottie_images import png  # noqa: E402
from test_luts import CUBE  # noqa: E402
from test_project import clip, document  # noqa: E402
from test_svg_images import svg  # noqa: E402

# A stand-in for CLExporter: records its arguments, then behaves per STUB_MODE.
STUB = """#!/usr/bin/env python3
import hashlib, json, os, pathlib, plistlib, sys, time
args = sys.argv[1:]
values = dict(zip(args[::2], args[1::2]))
log = pathlib.Path(os.environ["STUB_LOG"])
settings = plistlib.loads(pathlib.Path(values["--combinedSettings"]).read_bytes())
font = pathlib.Path(values["--fontSearchFolder"]) / "Regular.ttf"
log.write_text(json.dumps({
    "args": args, "settings": settings, "stdin": sys.stdin.read(),
    "fontSha256": hashlib.sha256(font.read_bytes()).hexdigest() if font.is_file() else None,
}))
mode = os.environ.get("STUB_MODE", "ok")
if mode == "hang":
    time.sleep(30)
if mode in ("ok", "silent", "empty", "exit2", "missing-file"):
    pathlib.Path(values["--outputFile"]).write_bytes(b"" if mode == "empty" else b"movie")
if mode != "silent":
    print("!!!progress=1!!!\\n\\nTotal production time in seconds: 0.5")
print("[PLCrashReporter] noise", file=sys.stderr)
print("error: unable to load project from file.", file=sys.stderr)
if mode == "missing-file":
    print("No such file or directory (os error 2)", file=sys.stderr)
sys.exit(2 if mode == "exit2" else 3)
"""


def native() -> dict:
    doc = document()
    doc.update(
        version="10.0",
        editRate=705600000,
        width=1080.0,
        height=1920.0,
        authoringClientName={"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
    )
    return doc


def app_fixture(root: Path, version: str = "2027.0.2", build: str = "2027.147") -> Path:
    app = root / "Camtasia.app"
    resources = app / "Contents/Resources"
    resources.mkdir(parents=True)
    (app / "Contents/Info.plist").write_bytes(
        plistlib.dumps(
            {
                "CFBundleIdentifier": "com.techsmith.camtasia",
                "CFBundleShortVersionString": version,
                "CFBundleVersion": build,
            }
        )
    )
    exporter = resources / "CLExporter"
    exporter.write_text(STUB)
    exporter.chmod(0o755)
    return app


class ExportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.app = app_fixture(self.root / "app")
        self.project = self.root / "short.tscproj"
        self.project.write_text(json.dumps(native()))
        media = self.root / "media"
        media.mkdir()
        (media / "source.mp4").write_bytes(b"source media")
        self.output = self.root / "out" / "short.mp4"
        self.output.parent.mkdir()
        self.log = self.root / "stub.json"
        self.env = patch.dict("os.environ", {"STUB_LOG": str(self.log), "STUB_MODE": "ok"})
        self.env.start()
        profile = self.root / "sRGB.icc"
        profile.write_bytes(b"profile")
        self.profile = patch.object(export, "SRGB_PROFILE", profile)
        self.profile.start()

    def tearDown(self) -> None:
        self.profile.stop()
        self.env.stop()
        self.directory.cleanup()

    def run_export(self, **options):
        return export.export(self.project, self.output, self.app, **options)

    def stub(self) -> dict:
        return json.loads(self.log.read_text())

    def leftovers(self) -> list[str]:
        return sorted(path.name for path in self.output.parent.iterdir())

    def write_lut_project(self, *names: object) -> None:
        doc = native()
        video = project.scene_tracks(doc)[0][0]["medias"][0]
        video["effects"] = [
            {"effectName": "LutEffect", "parameters": {"lutSource": name}} for name in names
        ]
        self.project.write_text(json.dumps(doc))

    def test_lut_folders_resolve_installed_user_and_custom_sources(self) -> None:
        home = self.root / "home"
        installed = self.app / "Contents/Resources/Color LUTs"
        user = home / "Library/Application Support/TechSmith/Camtasia/Color LUTs"
        first, second = self.root / "LUT folder", self.root / "other"
        names = ("Installed.cube", "User.cube", "First.cube", "Second.CUBE")
        for directory, name in zip((installed, user, first, second), names, strict=True):
            directory.mkdir(parents=True)
            (directory / name).write_text(CUBE)
        self.write_lut_project(*names)
        argv = [str(self.project), "--output", str(self.output), "--app", str(self.app)]
        with patch.object(Path, "home", return_value=home):
            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                self.assertEqual(export.main(argv), 1)
            self.assertRegex(json.loads(stderr.getvalue())["error"], "First.cube.*--lut-folder")
            self.assertFalse(self.log.exists())
            self.assertEqual(self.leftovers(), [])
            with contextlib.redirect_stdout(io.StringIO()) as stdout:
                self.assertEqual(
                    export.main([*argv, "--lut-folder", str(first), "--lut-folder", str(second)]),
                    0,
                )
        self.assertEqual(json.loads(stdout.getvalue())["lutFolders"], [str(first), str(second)])
        args = self.stub()["args"]
        paths = [
            value
            for flag, value in zip(args[::2], args[1::2], strict=True)
            if flag == "--colorLUTSearchPath"
        ]
        self.assertEqual(paths[-2:], [str(first), str(second)])
        self.assertIn(str(user), paths)

    def test_invalid_lut_folders_and_selectors_refuse_before_rendering(self) -> None:
        regular_file = self.root / "file.cube"
        regular_file.write_text(CUBE)
        for directory in (self.root / "absent", regular_file):
            with (
                self.subTest(directory=directory),
                self.assertRaisesRegex(ValueError, "--lut-folder .* existing directory"),
            ):
                self.run_export(lut_folders=(directory,))
        for name in (None, "", "../file.cube", "folder\\file.cube", "file.txt"):
            self.write_lut_project(name)
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, r"/effects/0/parameters/lutSource:.*\.cube"),
            ):
                self.run_export()
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def stage_font_handoff(self) -> Path:
        doc = native()
        callout = clip(kind="Callout", fontName="Fixture Handoff")
        del callout["src"]
        project.scene_tracks(doc)[0][0]["medias"] = [callout]
        self.project.write_text(json.dumps(doc))
        font = self.root / "Regular.ttf"
        font.write_bytes(font_file())
        notice = self.root / "COPYRIGHT.txt"
        notice.write_text("Fixed fixture redistribution notice.\n")
        spec = self.root / "spec.json"
        spec.write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "redistribution_confirmed": True,
                    "fonts": [
                        {
                            "path": font.name,
                            "sha256": project.digest(font.read_bytes()),
                            "postscript_names": ["FixtureHandoff-Regular"],
                            "license_id": "fixture",
                        }
                    ],
                    "licenses": [
                        {
                            "id": "fixture",
                            "path": notice.name,
                            "sha256": project.digest(notice.read_bytes()),
                        }
                    ],
                }
            )
        )
        handoff = self.root / "font handoff"
        with patch.object(project, "ensure_closed"):
            font_resources.stage_handoff(
                self.project, spec, handoff, project.digest(self.project.read_bytes())
            )
        return handoff

    def test_whole_timeline_renders_at_canvas_size_and_publishes_atomically(self) -> None:
        result = self.run_export()
        self.assertEqual(self.output.read_bytes(), b"movie")
        self.assertEqual(self.leftovers(), ["short.mp4"])
        self.assertEqual(result["exporterExit"], 3)
        self.assertEqual(result["productionSeconds"], 0.5)
        self.assertEqual(
            result["app"],
            {"path": str(self.app.resolve()), "version": "2027.0.2", "build": "2027.147"},
        )
        self.assertFalse(result["renderVerified"])
        common = self.stub()["settings"]["commonSettings"]
        self.assertEqual((common["width"], common["height"]), (1080, 1920))
        self.assertEqual(common["rangeStartTime"], 0)
        self.assertEqual(common["rangeDuration"], export.WHOLE_TIMELINE)
        self.assertEqual(self.stub()["settings"]["AVFSettings"]["codec"], "avc1")
        args = self.stub()["args"]
        self.assertEqual(args[args.index("--project") + 1], str(self.project.absolute()))
        self.assertIn(str(self.app.resolve() / "Contents/Resources/fonts"), args)
        self.assertEqual(self.stub()["stdin"], "")

    def test_range_and_size_use_project_ticks(self) -> None:
        result = self.run_export(width=540, height=960, start=Fraction(2), duration=Fraction(3, 2))
        common = self.stub()["settings"]["commonSettings"]
        self.assertEqual(common["rangeStartTime"], 1411200000)
        self.assertEqual(common["rangeDuration"], 1058400000)
        self.assertEqual((common["width"], common["height"]), (540, 960))
        self.assertEqual(result["settings"]["rangeDurationTicks"], 1058400000)

    def test_failed_renders_refuse_and_leave_no_partial_file(self) -> None:
        for mode in ("exit2", "silent", "empty"):
            with self.subTest(mode=mode), patch.dict("os.environ", {"STUB_MODE": mode}):
                with self.assertRaisesRegex(ValueError, "exporter failed") as caught:
                    self.run_export()
                self.assertNotIn("PLCrashReporter", str(caught.exception))
                self.assertEqual(self.leftovers(), [])

    def test_missing_file_diagnostic_refuses_even_with_summary_and_output(self) -> None:
        with patch.dict("os.environ", {"STUB_MODE": "missing-file"}):
            with self.assertRaisesRegex(ValueError, "exit code 3: No such file or directory"):
                self.run_export()
        self.assertTrue(self.log.is_file())
        self.assertEqual(self.leftovers(), [])

    def test_missing_referenced_bundle_source_refuses_before_rendering(self) -> None:
        bundle = self.root / "short.cmproj"
        bundle.mkdir()
        doc = native()
        doc["sourceBin"][0]["src"] = "./withheld.mp4"
        (bundle / "project.tscproj").write_text(json.dumps(doc))
        self.project = bundle
        with self.assertRaisesRegex(ValueError, r"/sourceBin/0/src: missing media.*withheld.mp4"):
            self.run_export()
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])
        (bundle / "withheld.mp4").write_bytes(b"restored media")
        self.assertTrue(self.run_export()["ok"])

    def test_missing_unused_source_allows_rendering(self) -> None:
        doc = native()
        doc["sourceBin"].append({"id": 2, "src": "./unused.mp4"})
        self.project.write_text(json.dumps(doc))
        self.assertTrue(self.run_export()["ok"])
        self.assertEqual(self.output.read_bytes(), b"movie")

    def test_missing_timeline_svg_png_refuses_before_rendering(self) -> None:
        doc = native()
        doc["sourceBin"][0]["src"] = "./media/art.svg"
        self.project.write_text(json.dumps(doc))
        svg_path = self.root / "media/art.svg"
        image = self.root / "outside PNG.png"
        file_uri = image.absolute().as_uri().encode()
        for href in (os.fsencode(image), file_uri, file_uri.replace(b"file:", b"FiLe:", 1)):
            with self.subTest(href=href):
                svg_path.write_bytes(svg(href))
                with self.assertRaisesRegex(
                    ValueError, r"art.svg: SVG image 0 missing PNG.*outside PNG.png"
                ):
                    self.run_export()
                self.assertFalse(self.log.exists())
                self.assertEqual(self.leftovers(), [])
        image.write_bytes(png())
        self.assertTrue(self.run_export()["ok"])

    def test_missing_png_in_unused_svg_allows_rendering(self) -> None:
        doc = native()
        doc["sourceBin"].append({"id": 2, "src": "./media/unused.svg"})
        self.project.write_text(json.dumps(doc))
        (self.root / "media/unused.svg").write_bytes(svg(os.fsencode(self.root / "absent.png")))
        self.assertTrue(self.run_export()["ok"])

    def test_dangling_source_refuses_before_rendering(self) -> None:
        for source_bin in ([], [{"id": 2, "src": "./media/source.mp4"}], None):
            with self.subTest(source_bin=source_bin):
                doc = native()
                if source_bin is None:
                    del doc["sourceBin"]
                else:
                    doc["sourceBin"] = source_bin
                self.project.write_text(json.dumps(doc))
                with self.assertRaisesRegex(ValueError, r"/medias/0/src: dangling source ID 1"):
                    self.run_export()
                self.assertFalse(self.log.exists())
                self.assertEqual(self.leftovers(), [])

    def test_file_clip_without_src_refuses_before_rendering(self) -> None:
        for kind in ("VMFile", "AMFile"):
            with self.subTest(kind=kind):
                doc = native()
                media = clip(kind=kind)
                del media["src"]
                project.scene_tracks(doc)[0][0]["medias"] = [media]
                self.project.write_text(json.dumps(doc))
                with self.assertRaisesRegex(
                    ValueError, rf"/medias/0/src: {kind} needs a source-bin reference"
                ):
                    self.run_export()
                self.assertFalse(self.log.exists())
                self.assertEqual(self.leftovers(), [])

    def test_callout_without_src_allows_rendering(self) -> None:
        doc = native()
        callout = clip(kind="Callout")
        del callout["src"]
        project.scene_tracks(doc)[0][0]["medias"] = [callout]
        self.project.write_text(json.dumps(doc))
        self.assertTrue(self.run_export()["ok"])
        self.assertEqual(self.output.read_bytes(), b"movie")

    def test_missing_nested_source_refuses_before_rendering(self) -> None:
        child = clip(11, src=2)
        containers = (
            clip(12, "Group", tracks=[{"trackIndex": 0, "medias": [child]}]),
            clip(12, "StitchedMedia", medias=[child]),
            clip(12, "UnifiedMedia", video=clip(13), audio=clip(14, "AMFile", src=2)),
        )
        for container in containers:
            with self.subTest(kind=container["_type"]):
                doc = native()
                doc["sourceBin"].append({"id": 2, "src": "./nested.mp4"})
                del container["src"]
                project.scene_tracks(doc)[0][0]["medias"] = [container]
                self.project.write_text(json.dumps(doc))
                with self.assertRaisesRegex(
                    ValueError, r"/sourceBin/1/src: missing media.*nested.mp4"
                ):
                    self.run_export()
                self.assertFalse(self.log.exists())
                self.assertEqual(self.leftovers(), [])

    def test_empty_timeline_without_source_bin_allows_rendering(self) -> None:
        doc = native()
        del doc["sourceBin"]
        project.scene_tracks(doc)[0][0]["medias"] = []
        self.project.write_text(json.dumps(doc))
        self.assertTrue(self.run_export()["ok"])
        self.assertEqual(self.output.read_bytes(), b"movie")

    def test_missing_and_nondirectory_font_folders_refuse_before_rendering(self) -> None:
        for directory in (self.root / "absent", self.project):
            with self.subTest(directory=directory):
                with self.assertRaisesRegex(ValueError, "--font-folder .* existing directory"):
                    self.run_export(font_folders=(directory,))
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def test_cli_passes_verified_handoff_and_manual_font_folders_to_renderer(self) -> None:
        handoff = self.stage_font_handoff()
        manual = self.root / "manual fonts"
        manual.mkdir()
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = export.main(
                [
                    str(self.project),
                    "--output",
                    str(self.output),
                    "--app",
                    str(self.app),
                    "--font-handoff",
                    str(handoff),
                    "--font-folder",
                    str(manual),
                ]
            )
        self.assertEqual(code, 0)
        expected = [str(manual), str(handoff / "fonts/0")]
        self.assertEqual(json.loads(stdout.getvalue())["fontFolders"], expected)
        stub = self.stub()
        args = stub["args"]
        bundled, explicit, snapshot = (
            value
            for flag, value in zip(args[::2], args[1::2], strict=True)
            if flag == "--fontSearchFolder"
        )
        self.assertEqual(bundled, str(self.app.resolve() / "Contents/Resources/fonts"))
        self.assertEqual(explicit, str(manual))
        self.assertNotEqual(snapshot, expected[1])
        self.assertEqual(
            stub["fontSha256"], project.digest((handoff / "fonts/0/Regular.ttf").read_bytes())
        )
        self.assertEqual(self.leftovers(), ["short.mp4"])

    def test_font_changed_after_verification_refuses_before_rendering(self) -> None:
        handoff = self.stage_font_handoff()
        verify = font_resources.verify_handoff

        def verify_then_change(root):
            report = verify(root)
            font = root / "fonts/0/Regular.ttf"
            font.write_bytes(b"x" * font.stat().st_size)
            return report

        with patch.object(font_resources, "verify_handoff", side_effect=verify_then_change):
            with self.assertRaisesRegex(ValueError, "handoff content changed"):
                self.run_export(font_handoff=handoff)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def test_render_reads_verified_bytes_if_original_font_changes_before_launch(self) -> None:
        handoff = self.stage_font_handoff()
        font = handoff / "fonts/0/Regular.ttf"
        expected = project.digest(font.read_bytes())
        search_arguments = export.search_arguments

        def change_before_launch(app):
            font.write_bytes(b"tampered")
            return search_arguments(app)

        with patch.object(export, "search_arguments", side_effect=change_before_launch):
            self.assertTrue(self.run_export(font_handoff=handoff)["ok"])
        self.assertEqual(self.stub()["fontSha256"], expected)
        self.assertEqual(self.leftovers(), ["short.mp4"])

    def test_handoff_output_destinations_refuse_before_creating_temporary_files(self) -> None:
        handoff = self.stage_font_handoff()
        alias = self.root / "alias"
        alias.symlink_to(handoff / "fonts/0", target_is_directory=True)
        for directory in (handoff, alias, self.output.parent / ".." / handoff.name):
            with self.subTest(directory=directory):
                destination = directory / "preview.mp4"
                with patch.object(export.tempfile, "TemporaryDirectory") as temporary:
                    with self.assertRaisesRegex(ValueError, "outside the font handoff"):
                        export.export(self.project, destination, self.app, font_handoff=handoff)
                    temporary.assert_not_called()
                self.assertFalse(destination.exists())
        self.assertFalse(self.log.exists())
        self.assertTrue(font_resources.verify_handoff(handoff)["ok"])

    def test_tampered_handoff_font_refuses_before_rendering(self) -> None:
        handoff = self.stage_font_handoff()
        (handoff / "fonts/0/Regular.ttf").write_bytes(b"tampered")
        with self.assertRaisesRegex(ValueError, "handoff content changed"):
            self.run_export(font_handoff=handoff)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def test_handoff_for_different_project_bytes_refuses_before_rendering(self) -> None:
        handoff = self.stage_font_handoff()
        self.project.write_bytes(self.project.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "font handoff project hash mismatch"):
            self.run_export(font_handoff=handoff)
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def test_nonexistent_handoff_refuses_before_rendering(self) -> None:
        with self.assertRaisesRegex(ValueError, "select a nonsymlink font handoff directory"):
            self.run_export(font_handoff=self.root / "absent")
        self.assertFalse(self.log.exists())
        self.assertEqual(self.leftovers(), [])

    def test_a_destination_created_during_export_is_never_replaced(self) -> None:
        real_link = export.os.link

        def racing_link(source, target):
            Path(target).write_bytes(b"other writer")
            return real_link(source, target)

        with patch.object(export.os, "link", side_effect=racing_link):
            with self.assertRaisesRegex(ValueError, "appeared during export"):
                self.run_export()
        self.assertEqual(self.output.read_bytes(), b"other writer")
        self.assertEqual(self.leftovers(), ["short.mp4"])

    def test_malformed_canvas_or_rate_refuses_with_value_error(self) -> None:
        for field, value in (("editRate", None), ("width", None)):
            broken = native()
            if value is None and field == "editRate":
                del broken[field]
            else:
                broken[field] = value
            self.project.write_text(json.dumps(broken))
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "numeric editRate"):
                self.run_export()
        self.assertFalse(self.log.exists())

    def test_existing_partial_like_siblings_are_untouched(self) -> None:
        sibling = self.output.with_name(f".short.partial-{os.getpid()}.mp4")
        sibling.write_bytes(b"someone else's")
        self.run_export()
        self.assertEqual(sibling.read_bytes(), b"someone else's")
        self.assertEqual(self.output.read_bytes(), b"movie")

    def test_timeout_refuses_and_cleans_up(self) -> None:
        with patch.dict("os.environ", {"STUB_MODE": "hang"}):
            with self.assertRaisesRegex(ValueError, "did not finish"):
                self.run_export(timeout=1)
        self.assertEqual(self.leftovers(), [])

    def test_inputs_are_refused_before_rendering(self) -> None:
        self.output.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "exists"):
            self.run_export()
        self.assertEqual(self.output.read_bytes(), b"keep")
        self.output.unlink()
        cases = [
            ({"start": Fraction(1, 705600001)}, "whole at the project editRate"),
            ({"duration": Fraction(0)}, "positive"),
            ({"width": -1}, "positive"),
            ({"width": 0}, "positive"),
            ({"height": 0}, "positive"),
        ]
        for options, message in cases:
            with self.subTest(options=options), self.assertRaisesRegex(ValueError, message):
                self.run_export(**options)
        with self.assertRaisesRegex(ValueError, ".mp4"):
            export.export(self.project, self.root / "out.mov", self.app)
        self.assertFalse(self.log.exists())

    def test_historical_builds_refuse_before_rendering(self) -> None:
        old_app = app_fixture(self.root / "older", "2026.2.5", "2026.136")
        with self.assertRaisesRegex(ValueError, "2027.0.2"):
            export.export(self.project, self.output, old_app)
        old = native()
        old["authoringClientName"]["version"] = "2026.2.4"
        self.project.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError, "2027.0.2"):
            self.run_export()
        self.assertFalse(self.log.exists())
        self.assertFalse(self.output.exists())

    def test_unverified_project_or_app_builds_are_refused(self) -> None:
        old = native()
        old["authoringClientName"]["version"] = "2027.0.3"
        self.project.write_text(json.dumps(old))
        with self.assertRaisesRegex(ValueError, "verified Mac format-10"):
            self.run_export()
        self.project.write_text(json.dumps(native()))
        for version, build in (("2027.0.2", "2026.136"), ("2027.0.3", "2027.147")):
            app = app_fixture(self.root / f"{version}-{build}", version, build)
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "verified"):
                export.export(self.project, self.output, app)
        (self.app / "Contents/Resources/CLExporter").chmod(0o644)
        with self.assertRaisesRegex(ValueError, "CLExporter"):
            self.run_export()
        self.assertFalse(self.log.exists())

    def test_cli_reports_json_and_exit_codes(self) -> None:
        regular = self.root / "fonts" / "regular face"
        bold = self.root / "fonts" / "bold face"
        regular.mkdir(parents=True)
        bold.mkdir()
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = export.main(
                [
                    str(self.project),
                    "--output",
                    str(self.output),
                    "--app",
                    str(self.app),
                    "--start",
                    "1/2",
                    "--font-folder",
                    str(regular),
                    "--font-folder",
                    str(bold),
                ]
            )
        self.assertEqual(code, 0)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["settings"]["rangeStartTicks"], 352800000)
        self.assertEqual(report["fontFolders"], [str(regular), str(bold)])
        args = self.stub()["args"]
        self.assertEqual(
            [
                value
                for flag, value in zip(args[::2], args[1::2], strict=True)
                if flag == "--fontSearchFolder"
            ],
            [str(self.app.resolve() / "Contents/Resources/fonts"), str(regular), str(bold)],
        )
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
            self.assertEqual(export.main([str(self.project), "--output", str(self.output)]), 1)
        self.assertFalse(json.loads(stderr.getvalue().splitlines()[-1])["ok"])
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            export.main([str(self.project)])
        self.assertEqual(caught.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
