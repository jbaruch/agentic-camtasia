from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
from fractions import Fraction
import io
import json
from pathlib import Path
import tempfile
import unittest

from test_caption_groups import grouped
from test_caption_stitches import parent, stitched
from test_captions import R, audio, closed, dynamic, fixture, point, retime_spec, root, value
import captions
import project


class CaptionSidecarTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = folder / "project.cmproj"
        self.source.mkdir()
        self.document = self.source / "project.tscproj"
        self.output = folder / "captions.vtt"
        self.candidate = folder / "candidate.json"

    def run_import(self, *options, exit_code=0):
        raw = self.document.read_bytes()
        args = ["set-cues", str(self.source), "--clip-id", "3", "--output", str(self.candidate)]
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            if exit_code == 2:
                with self.assertRaises(SystemExit) as failure:
                    captions.main([*args, *options])
                self.assertEqual(failure.exception.code, exit_code)
            else:
                result = captions.main([*args, *options])
                self.assertEqual(result, exit_code, stderr.getvalue())
        self.assertEqual(self.document.read_bytes(), raw)
        if exit_code:
            self.assertFalse(self.candidate.exists())
        return json.loads((stderr if exit_code else stdout).getvalue())

    def run_sidecar(self, doc, *options, format_name="vtt"):
        raw = project.encode_document(doc)
        self.document.write_bytes(raw)
        self.output = self.output.with_suffix(f".{format_name}")
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = captions.main(
                [
                    "sidecar",
                    str(self.source),
                    "--format",
                    format_name,
                    "--output",
                    str(self.output),
                    *options,
                ]
            )
        self.assertEqual(self.document.read_bytes(), raw)
        return result, stdout.getvalue(), stderr.getvalue()

    def assert_vtt(self, doc, expected, *options):
        result, stdout, stderr = self.run_sidecar(doc, *options)
        self.assertEqual(result, 0, stderr)
        raw = self.output.read_bytes()
        self.assertEqual(raw, ("WEBVTT\n\n" + expected).encode())
        report = json.loads(stdout)
        self.assertEqual(report["cueCount"], expected.count(" --> "))
        self.assertEqual(report["outputSha256"], project.digest(raw))
        self.assertFalse(report["nativeVerified"])
        self.output.unlink()

    def test_imports_plain_srt_and_webvtt_with_exact_timeline_times(self):
        doc = captions.retime(fixture(), 3, retime_spec())
        self.document.write_bytes(project.encode_document(doc))
        for suffix, payload in (
            (".srt", "\ufeff1\r\n00:00:01,001 --> 00:00:02,345\r\nFirst café\r\n日本語\r\n"),
            (".vtt", "WEBVTT\n\ncue-id\n00:01.001 --> 00:00:02.345\nFirst café\n日本語"),
        ):
            with self.subTest(suffix=suffix):
                sidecar = self.output.with_suffix(suffix)
                sidecar.write_bytes(payload.encode())
                report = self.run_import("--cues", str(sidecar))
                self.assertTrue(report["written"])
                self.assertFalse(report["nativeVerified"])
                actual, _ = project.load(self.candidate)
                expected = captions.set_cues(
                    doc,
                    3,
                    dict(
                        schema_version=1,
                        clock="timeline",
                        cues=[dict(start="1001/1000", end="2345/1000", text="First café\n日本語")],
                    ),
                )
                self.assertEqual(actual, expected)
                self.assertEqual(
                    [frame["time"] for frame in closed(actual)["keyframes"]],
                    [0, 1001 * R // 500, 2345 * R // 500],
                )
                self.candidate.unlink()

    def test_import_keeps_a_literal_arrow_in_srt_text(self):
        doc = captions.retime(fixture(), 3, retime_spec())
        self.document.write_bytes(project.encode_document(doc))
        sidecar = self.output.with_suffix(".srt")
        sidecar.write_bytes(b"1\n00:00:01,000 --> 00:00:02,000\nA --> B\n")
        self.assertTrue(self.run_import("--cues", str(sidecar))["written"])
        actual, _ = project.load(self.candidate)
        self.assertIn("A --> B", [frame["value"]["text"] for frame in closed(actual)["keyframes"]])

    def test_import_creates_the_native_owner_on_uncaptioned_audio(self):
        doc = captions.retime(fixture(), 3, retime_spec())
        del audio(doc)["parameters"]["captions"]
        self.document.write_bytes(project.encode_document(doc))
        sidecar = self.output.with_suffix(".srt")
        sidecar.write_bytes(b"1\n00:00:01,000 --> 00:00:02,000\nHello\n")
        report = self.run_import("--cues", str(sidecar))
        self.assertTrue(report["written"])
        actual, _ = project.load(self.candidate)
        self.assertEqual(closed(actual)["type"], "caption")
        self.assertEqual(
            [frame["value"]["text"] for frame in closed(actual)["keyframes"]], ["", "Hello", ""]
        )
        self.assertTrue(actual["timeline"]["captionAttributes"]["enabled"])

    def test_import_round_trips_sidecar_output(self):
        doc = captions.retime(fixture(), 3, retime_spec())
        for cues in (
            [
                dict(start="1001/1000", end=2, text="Café <one> & {two}\nNext --> line &lt;"),
                dict(start=2, end=3, text="Adjacent"),
            ],
            [],
        ):
            original = captions.set_cues(
                doc, 3, dict(schema_version=1, clock="timeline", cues=cues)
            )
            for format_name in ("srt", "vtt"):
                with self.subTest(format=format_name, count=len(cues)):
                    result, _, stderr = self.run_sidecar(original, format_name=format_name)
                    self.assertEqual(result, 0, stderr)
                    self.document.write_bytes(project.encode_document(doc))
                    self.run_import("--cues", str(self.output))
                    self.assertEqual(project.load(self.candidate)[0], original)
                    self.candidate.unlink()
                    self.output.unlink()

    def test_import_refuses_unsupported_or_malformed_cues_before_staging(self):
        self.document.write_bytes(project.encode_document(fixture()))
        first = "00:00:01.000 --> 00:00:03.000"
        for block, message in (
            (f"{first}\n<b>styled</b>", "remove caption tags"),
            (f"{first}\n<00:00:02.000>timed", "remove caption tags"),
            (f"{first} line:10%\nPositioned", "without cue settings"),
            ("NOTE ignored?\nComment", "remove WebVTT"),
            ("STYLE\n::cue { color: red }", "remove WebVTT"),
            ("REGION\nid:region", "remove WebVTT"),
            (f"{first}\n   ", "nonempty plain cue text"),
            (f"{first}\nHas \x00 NUL", "without NUL"),
            ("00:00:61.000 --> 00:00:03.000\nBad seconds", "valid millisecond timestamps"),
            ("00:00:01.000 --> 00:00:01.000\nZero length", "ordered nonoverlapping"),
            (f"{first}\nFirst\n\n00:02.000 --> 00:04.000\nOverlap", "ordered nonoverlapping"),
            (f"{first}\nFirst\n\n00:00.000 --> 00:01.000\nOut of order", "ordered nonoverlapping"),
            ("00:07.000 --> 00:09.000\nOutside window", "inside the clip's visible window"),
        ):
            with self.subTest(block=block):
                self.output.write_text(f"WEBVTT\n\n{block}\n", encoding="utf-8")
                report = self.run_import("--cues", str(self.output), exit_code=1)
                self.assertFalse(report["ok"])
                self.assertIn(message, report["error"])

        for suffix, data, message in (
            (".txt", b"", "choose a .srt or .vtt"),
            (".vtt", b"\xff", "save the cue file as UTF-8"),
            (".vtt", f"{first}\nMissing header".encode(), "use a WEBVTT header"),
            (".srt", f"{first}\nMissing index".encode(), "numeric index"),
            (".srt", b"1\n00:00:01.000 --> 00:00:03.000\nBad separator", "millisecond timestamps"),
            (".srt", b"1\n00:00:01,000 --> 00:00:03,000\n{\\an8}Positioned", "styling overrides"),
        ):
            with self.subTest(suffix=suffix, message=message):
                sidecar = self.output.with_suffix(suffix)
                sidecar.write_bytes(data)
                report = self.run_import("--cues", str(sidecar), exit_code=1)
                self.assertIn(message, report["error"])

    def test_import_requires_exactly_one_input_option(self):
        self.document.write_bytes(project.encode_document(fixture()))
        self.assertIn("required", self.run_import(exit_code=2)["error"])
        report = self.run_import("--cues", str(self.output), "--spec", "spec.json", exit_code=2)
        self.assertIn("not allowed with", report["error"])
        report = self.run_import("--cues", str(self.output), exit_code=1)
        self.assertIn("No such file", report["error"])

    def test_trimmed_caption_clip_keeps_a_cue_active_at_the_in_point(self):
        doc = fixture("imported")
        root(doc).update(start=R, duration=4 * R, mediaStart=2 * R)
        self.assert_vtt(
            doc,
            "00:00:01.000 --> 00:00:03.000\nFirst café\n\n"
            "00:00:03.000 --> 00:00:05.000\nSecond → text\n\n",
        )

    def test_linked_audio_cues_use_the_owner_scalar_once(self):
        doc = captions.retime(fixture(), 3, retime_spec())
        self.assert_vtt(
            doc,
            "00:00:01.000 --> 00:00:02.000\nFirst café\n\n"
            "00:00:02.000 --> 00:00:04.000\nSecond → text\n\n",
        )

    def test_group_crops_and_places_child_cues(self):
        self.assert_vtt(
            grouped("imported"),
            "00:00:01.000 --> 00:00:01.500\nTWO\n\n"
            "00:00:01.500 --> 00:00:02.500\nTHREE\n\n"
            "00:00:02.500 --> 00:00:03.000\nFOUR\n\n",
        )

    def test_stitch_uses_parent_cues_across_a_source_skip(self):
        doc = stitched(skip=True)
        parent(doc)["parameters"]["captions"]["keyframes"] = [
            point(2, value("Across the join")),
            point(4, value("")),
        ]
        self.assert_vtt(doc, "00:00:02.000 --> 00:00:04.000\nAcross the join\n\n")

    def test_partial_range_clips_both_ends_and_rebases(self):
        self.assert_vtt(
            fixture("audio"),
            "00:00:00.000 --> 00:00:01.500\nFirst café\n\n"
            "00:00:01.500 --> 00:00:03.000\nSecond → text\n\n",
            "--start",
            "5/2",
            "--duration",
            "3",
        )
        self.assert_vtt(
            fixture("audio"),
            "00:00:00.000 --> 00:00:04.000\nSecond → text\n\n",
            "--start",
            "4",
        )
        self.assert_vtt(fixture(), "", "--start", "8")

    def test_overlapping_owners_sort_by_start_then_end_and_keep_ties(self):
        doc = fixture("audio")
        for clip_id, begin, end, text in [
            (10, 3, 5, "Later"),
            (11, 0, 2, "Shorter"),
            (12, 0, 2, "Same interval"),
        ]:
            imported = root(fixture("imported"))
            imported.update(id=clip_id, duration=end * R)
            imported["parameters"]["captionData"]["keyframes"] = [point(begin, value(text))]
            project.scene_tracks(doc)[0].append(dict(medias=[imported]))
        self.assert_vtt(
            doc,
            "00:00:00.000 --> 00:00:02.000\nShorter\n\n"
            "00:00:00.000 --> 00:00:02.000\nSame interval\n\n"
            "00:00:00.000 --> 00:00:04.000\nFirst café\n\n"
            "00:00:03.000 --> 00:00:05.000\nLater\n\n"
            "00:00:04.000 --> 00:00:08.000\nSecond → text\n\n",
        )

    def test_empty_result_excludes_transcription_and_dynamic_display(self):
        doc = dynamic()
        audio(doc)["parameters"].pop("captions")
        self.assert_vtt(doc, "")
        result, stdout, stderr = self.run_sidecar(doc, format_name="srt")
        self.assertEqual(result, 0, stderr)
        self.assertEqual(self.output.read_bytes(), b"")
        self.assertEqual(json.loads(stdout)["cueCount"], 0)

    def test_text_escaping_format_and_millisecond_rounding(self):
        doc = fixture("audio")
        closed(doc)["keyframes"] = [
            point(0, value("")),
            point(Fraction(1, 5000), value("Rounded away")),
            point(Fraction(1, 2500), value("")),
            point(Fraction(1, 2000), value("Café <b> & -->\r\n \r\nLine\rNext {\\an8}")),
            point(Fraction(2469, 2000), value(r"{\rtf1\ansi\ansicpg1252 \b Styled\b0}")),
            point(2, value("")),
        ]
        self.assert_vtt(
            doc,
            "00:00:00.001 --> 00:00:01.235\nCafé &lt;b&gt; &amp; --&gt;\nLine\nNext {\\an8}\n\n"
            "00:00:01.235 --> 00:00:02.000\nStyled\n\n",
        )
        result, stdout, stderr = self.run_sidecar(doc, format_name="srt")
        self.assertEqual(result, 0, stderr)
        self.assertEqual(json.loads(stdout)["cueCount"], 2)
        self.assertEqual(
            self.output.read_bytes(),
            (
                "1\r\n00:00:00,001 --> 00:00:01,235\r\nCafé &lt;b&gt; &amp; --&gt;"
                "\r\nLine\r\nNext &#123;\\an8&#125;\r\n\r\n"
                "2\r\n00:00:01,235 --> 00:00:02,000\r\nStyled\r\n\r\n"
            ).encode(),
        )

    def test_invalid_ranges_are_refused_without_an_output(self):
        for option, argument, detail in [
            ("--start", "-1", "nonnegative"),
            ("--start", "not-time", "invalid rational"),
            ("--start", "1/705600001", "whole"),
            ("--duration", "0", "positive"),
            ("--duration", "-1", "nonnegative"),
        ]:
            with self.subTest(option=option, argument=argument):
                result, stdout, stderr = self.run_sidecar(fixture(), option, argument)
                self.assertEqual(result, 1)
                self.assertEqual(stdout, "")
                self.assertIn(detail, json.loads(stderr)["error"])
                self.assertFalse(self.output.exists())

    def test_invalid_cues_and_unsupported_inputs_fail_without_writing(self):
        invalid_points = fixture()
        closed(invalid_points)["keyframes"][0]["duration"] = 1
        unsupported_rtf = fixture()
        closed(unsupported_rtf)["keyframes"][0]["value"] = value(
            r"{\rtf1\ansi\ansicpg1252 {\pict embedded}}"
        )
        multiscene = fixture()
        multiscene["timeline"]["sceneTrack"]["scenes"].append(dict(csml=dict(tracks=[dict()])))
        wrong_build = fixture()
        wrong_build["authoringClientName"]["version"] = "2026.2.4"
        for doc, error in [
            (invalid_points, "zero-duration"),
            (unsupported_rtf, "embedded"),
            (multiscene, "multiscene"),
            (wrong_build, "2027.0.2"),
        ]:
            with self.subTest(error=error):
                result, stdout, stderr = self.run_sidecar(doc)
                self.assertEqual(result, 1)
                self.assertEqual(stdout, "")
                self.assertIn(error, json.loads(stderr)["error"])
                self.assertFalse(self.output.exists())

    def test_missing_or_non_directory_output_parent_is_refused_before_work(self):
        blocker = self.output.parent / "not-a-directory"
        blocker.write_bytes(b"file")
        for folder in (self.output.parent / "missing", blocker):
            with self.subTest(folder=folder.name):
                self.output = folder / "captions.vtt"
                result, stdout, stderr = self.run_sidecar(fixture())
                self.assertEqual(result, 1)
                self.assertEqual(stdout, "")
                error = json.loads(stderr)["error"]
                self.assertIn(str(folder), error)
                self.assertIn("create it or choose an existing directory", error)
                self.assertNotIn("TemporaryDirectory", error)
                self.assertFalse(folder.is_dir())
        self.assertEqual(blocker.read_bytes(), b"file")

    def test_existing_output_is_preserved(self):
        self.output.write_bytes(b"existing subtitle file")
        result, stdout, stderr = self.run_sidecar(fixture())
        self.assertEqual(result, 1)
        self.assertEqual(stdout, "")
        self.assertIn("choose a new output path", json.loads(stderr)["error"])
        self.assertEqual(self.output.read_bytes(), b"existing subtitle file")
