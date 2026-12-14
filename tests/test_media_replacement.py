from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
from typing import Any
import unittest

from test_captions import fixture, R
import media_replacement as media
import project


def placeholder_fixture():
    doc = fixture()
    lane = project.scene_tracks(doc)[0][0]
    clip = lane["medias"][0]["video"]
    clip.update(
        start=R,
        attributes={"ident": "video"},
        parameters={
            "scale0": {"type": "double", "defaultValue": 0.75, "keyframes": []},
            "scale1": 0.75,
            "translation0": -12,
            "rotation2": 10,
            "geometryCrop0": 2,
        },
    )
    donor = dict(
        clip,
        id=20,
        _type="IMFile",
        src=2,
        start=10 * R,
        duration=R,
        mediaDuration=1,
        trimStartSum=1,
        parameters={},
    )
    lane["medias"] = [clip, donor]
    doc["sourceBin"][0]["src"] = "video.mp4"
    doc["sourceBin"].append(
        dict(id=2, src="image.png", sourceTracks=[dict(type=1, editRate=1, range=[0, 1])])
    )
    return doc, lane, clip, donor


class PlaceholderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.original = self.root / "project.tscproj"
        self.output = self.root / "candidate.tscproj"
        for name in ("video.mp4", "image.png"):
            (self.root / name).touch()

    def run_command(self, mode, source=None, output=None, *flags):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = media.main(
                [
                    mode,
                    str(source or self.original),
                    "--clip-id",
                    "4",
                    "--output",
                    str(output or self.output),
                    *flags,
                ]
            )
        return status, json.loads(stdout.getvalue() if status == 0 else stderr.getvalue())

    def test_convert_and_refill_from_start(self):
        doc, _, clip, donor = placeholder_fixture()
        original = project.encode_document(doc)
        self.original.write_bytes(original)
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 0, report)
        self.assertTrue(report["written"])
        self.assertFalse(report["nativeVerified"])
        self.assertEqual(report["clipId"], 4)
        self.assertEqual(self.original.read_bytes(), original)
        self.assertTrue((self.root / "video.mp4").is_file())
        saved, raw = project.load(self.output)
        self.assertEqual(project.digest(raw), report["candidateSha256"])
        placeholder, saved_donor = project.scene_tracks(saved)[0][0]["medias"]
        self.assertEqual(
            placeholder,
            dict(
                id=4,
                _type="PlaceholderMedia",
                attributes=dict(ident="", width=doc["width"], height=doc["height"]),
                start=R,
                duration=8 * R,
                mediaStart=0,
                mediaDuration=8 * R,
                scalar=1,
                parameters=clip["parameters"],
                effects=[],
                animationTracks={},
                metadata={},
            ),
        )
        self.assertEqual(saved_donor, donor)
        self.assertEqual(saved["sourceBin"], [doc["sourceBin"][1]])
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 0, report)
        self.assertFalse(report["written"])

        refilled = self.root / "refilled.tscproj"
        status, report = self.run_command(
            "replace", self.output, refilled, "--source-clip-id", "20"
        )
        self.assertEqual(status, 0, report)
        filled, _ = project.load(refilled)
        self.assertEqual(
            project.scene_tracks(filled)[0][0]["medias"],
            [dict(donor, id=4, start=R, duration=8 * R, parameters=clip["parameters"]), donor],
        )
        self.assertEqual(filled["sourceBin"], saved["sourceBin"])

    def test_image_conversion_keeps_source_used_in_nested_group(self):
        doc, lane, _, donor = placeholder_fixture()
        group = dict(
            id=40,
            _type="Group",
            start=10 * R,
            duration=R,
            mediaStart=0,
            mediaDuration=R,
            scalar=1,
            tracks=[dict(medias=[dict(donor, start=0)])],
        )
        lane["medias"] = [dict(donor, id=4, start=0), group]
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 0, report)
        saved, _ = project.load(self.output)
        self.assertEqual(saved["sourceBin"], doc["sourceBin"])
        placeholder, saved_group = project.scene_tracks(saved)[0][0]["medias"]
        self.assertEqual(saved_group, group)
        self.assertEqual(placeholder["mediaDuration"], R)

    def test_refill_native_saved_placeholder(self):
        doc, lane, _, donor = placeholder_fixture()
        geometry = dict(
            geometryCrop0=0.0,
            geometryCrop1=0.0,
            geometryCrop2=0.0,
            geometryCrop3=0.0,
            translation0=-480.0,
        )
        placeholder: dict[str, Any] = dict(
            id=4,
            _type="PlaceholderMedia",
            attributes=dict(
                ident="",
                width=doc["width"],
                height=doc["height"],
                gain=1.0,
                mixToMono=False,
                loudnessNormalization=True,
                note="",
                sourceFileOffset=0,
            ),
            start=0,
            duration=2 * R,
            mediaStart=0,
            mediaDuration=2 * R,
            scalar=1,
            parameters=dict(
                geometry,
                volume=1.0,
                cursorOpacity=1.0,
                cursorScale=2.25,
                cursorTrackLevel=10000.0,
                smoothCursorAcrossEditDuration=0,
            ),
            effects=[],
            animationTracks={},
            metadata={
                "audiateLinkedSession": "",
                "clipSpeedAttribute": {"type": "bool", "value": False},
                "colorAttribute": {"type": "color", "value": [0, 0, 0, 0]},
                "effectApplied": "none",
            },
        )
        lane["medias"][0] = placeholder
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("replace", None, None, "--source-clip-id", "20")
        self.assertEqual(status, 0, report)
        filled, _ = project.load(self.output)
        self.assertEqual(
            project.scene_tracks(filled)[0][0]["medias"],
            [dict(donor, id=4, start=0, duration=2 * R, parameters=geometry), donor],
        )

        unused = self.root / "unused.tscproj"
        for field, key, value, error in (
            ("attributes", "gain", 0.5, "plain canvas-sized placeholder"),
            ("attributes", "mixToMono", 0, "plain canvas-sized placeholder"),
            ("metadata", "audiateLinkedSession", "session", "plain canvas-sized placeholder"),
            ("parameters", "volume", 0.5, "geometry"),
            ("parameters", "cursorScale", 3.0, "geometry"),
        ):
            with self.subTest(field=field, key=key):
                saved_value = placeholder[field][key]
                placeholder[field][key] = value
                original = project.encode_document(doc)
                placeholder[field][key] = saved_value
                self.original.write_bytes(original)
                status, report = self.run_command("replace", None, unused, "--source-clip-id", "20")
                self.assertEqual(status, 1, report)
                self.assertIn(error, report["error"])
                self.assertFalse(unused.exists())
                self.assertEqual(self.original.read_bytes(), original)

    def test_refill_video_starts_at_zero_and_requires_full_coverage(self):
        doc, lane, clip, donor = placeholder_fixture()
        lane["medias"] = [
            dict(donor, id=4, start=0, duration=2 * R),
            dict(clip, id=20, start=10 * R),
        ]
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 0, report)
        filled = self.root / "filled.tscproj"
        status, report = self.run_command("replace", self.output, filled, "--source-clip-id", "20")
        self.assertEqual(status, 0, report)
        saved, _ = project.load(filled)
        inserted = project.scene_tracks(saved)[0][0]["medias"][0]
        self.assertEqual(
            inserted, dict(clip, id=4, start=0, duration=2 * R, mediaDuration=2 * R, parameters={})
        )

        candidate, _ = project.load(self.output)
        placeholder = project.scene_tracks(candidate)[0][0]["medias"][0]
        placeholder.update(duration=9 * R, mediaDuration=9 * R)
        self.output.write_bytes(project.encode_document(candidate))
        unused = self.root / "unused.tscproj"
        status, report = self.run_command("replace", self.output, unused, "--source-clip-id", "20")
        self.assertEqual(status, 1, report)
        self.assertIn("covers the placeholder duration", report["error"])
        self.assertFalse(unused.exists())

    def test_refuses_unsupported_clips_without_writing(self):
        for edits, expected in (
            ({"effects": [{"effectName": "Colorize"}]}, "effects"),
            ({"animationTracks": {"motion": []}}, "animation"),
            ({"parameters": {"scale0": {"type": "double", "keyframes": [{}]}}}, "static"),
            ({"parameters": {"captions": {}}}, "geometry"),
            ({"effects": [{"effectName": "Behavior"}]}, "behaviors"),
            ({"scalar": 2}, "unity-speed"),
            ({"mediaStart": R, "duration": 7 * R, "mediaDuration": 7 * R}, "untrimmed"),
            ({"duration": 7 * R, "mediaDuration": 7 * R}, "untrimmed"),
            ({"linkedMedia": 20}, "links"),
        ):
            with self.subTest(edits=edits):
                doc, _, clip, _ = placeholder_fixture()
                clip.update(edits)
                original = project.encode_document(doc)
                self.original.write_bytes(original)
                status, report = self.run_command("to-placeholder")
                self.assertEqual(status, 1, report)
                self.assertIn(expected, report["error"])
                self.assertFalse(self.output.exists())
                self.assertEqual(self.original.read_bytes(), original)

    def test_refuses_transition_and_nested_linked_clip(self):
        doc, lane, _, _ = placeholder_fixture()
        lane["transitions"] = [dict(leftMedia=4, rightMedia=20, duration=R)]
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 1, report)
        self.assertIn("transitions", report["error"])
        self.assertFalse(self.output.exists())

        doc = fixture()
        doc["sourceBin"][0]["src"] = "video.mp4"
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 1, report)
        self.assertIn("top-level", report["error"])
        self.assertFalse(self.output.exists())

    def test_refuses_dangling_source_and_occupied_output(self):
        doc, _, clip, _ = placeholder_fixture()
        clip["src"] = 99
        self.original.write_bytes(project.encode_document(doc))
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 1, report)
        self.assertIn("Input failed project validation", report["error"])
        self.assertFalse(self.output.exists())
        clip["src"] = 1
        self.original.write_bytes(project.encode_document(doc))
        self.output.write_bytes(b"existing output")
        status, report = self.run_command("to-placeholder")
        self.assertEqual(status, 1, report)
        self.assertIn("different data", report["error"])
        self.assertEqual(self.output.read_bytes(), b"existing output")
