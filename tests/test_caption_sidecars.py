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
