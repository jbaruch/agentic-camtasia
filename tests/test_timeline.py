from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import hotspots  # noqa: E402
import project  # noqa: E402
import timeline  # noqa: E402

RATE = 705600000
AV = {
    "streams": [
        {
            "codec_type": "video",
            "codec_name": "h264",
            "width": 1920,
            "height": 1080,
            "avg_frame_rate": "30/1",
            "duration": "7.166667",
        },
        {
            "codec_type": "audio",
            "codec_name": "aac",
            "sample_rate": "48000",
            "channels": 1,
            "duration": "7.198646",
        },
    ]
}
PNG = {
    "streams": [{"codec_type": "video", "codec_name": "png", "width": 296, "height": 296}],
    "format": {"format_name": "png_pipe"},
}
MJPEG_VIDEO = {
    "streams": [{"codec_type": "video", "codec_name": "mjpeg", "width": 640, "height": 360}],
    "format": {"format_name": "avi"},
}
WAV = {"streams": [AV["streams"][1]]}


def empty() -> dict:
    return {
        "version": "10.0",
        "editRate": RATE,
        "width": 1920.0,
        "height": 1080.0,
        "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
        "sourceBin": [],
        "timeline": {
            "id": 1,
            "sceneTrack": {"scenes": [{"csml": {"tracks": []}}]},
            "trackAttributes": [],
        },
    }


class TimelineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        for name in ("talk.mp4", "qr.png", "voice.wav"):
            (self.root / name).write_bytes(b"media")
        self.destination = self.root / "short.tscproj"

    def tearDown(self) -> None:
        self.directory.cleanup()

    def add(self, doc: dict, name: str, info: dict) -> tuple[dict, int]:
        with patch.object(timeline, "probe", return_value=info):
            return timeline.add_source(doc, self.root / name, self.destination)

    def authored(self) -> dict:
        doc, _ = self.add(empty(), "talk.mp4", AV)
        doc, _ = self.add(doc, "qr.png", PNG)
        return doc

    def test_av_source_uses_native_shared_audio_edit_rate(self) -> None:
        doc, source_id = self.add(empty(), "talk.mp4", AV)
        self.assertEqual(source_id, 2)
        source = doc["sourceBin"][0]
        self.assertEqual(source["src"], "./talk.mp4")
        self.assertEqual(source["rect"], [0, 0, 1920, 1080])
        video, audio = source["sourceTracks"]
        self.assertEqual(
            (video["type"], video["editRate"], video["range"]), (0, 48000, [0, 344000])
        )
        self.assertEqual(video["sampleRate"], 30)
        self.assertEqual(
            (audio["type"], audio["editRate"], audio["range"]), (2, 48000, [0, 345535])
        )
        self.assertEqual((audio["numChannels"], audio["metaData"]), (1, "talk.mp4;"))
        self.assertTrue(source["loudnessNormalization"])

    def test_image_and_audio_sources_and_outside_paths(self) -> None:
        doc, _ = self.add(empty(), "qr.png", PNG)
        image = doc["sourceBin"][0]
        self.assertEqual(image["sourceTracks"][0]["range"], [0, 1])
        self.assertEqual(image["sourceTracks"][0]["editRate"], timeline.IMAGE_EDIT_RATE)
        self.assertFalse(image["loudnessNormalization"])
        self.destination = self.root / "elsewhere" / "short.tscproj"
        doc, _ = self.add(empty(), "voice.wav", WAV)
        self.assertEqual(doc["sourceBin"][0]["src"], str((self.root / "voice.wav").resolve()))
        self.assertEqual([t["type"] for t in doc["sourceBin"][0]["sourceTracks"]], [2])

    def test_unsupported_media_and_builds_refuse(self) -> None:
        with self.assertRaisesRegex(ValueError, "AV file"):
            self.add(empty(), "talk.mp4", MJPEG_VIDEO)
        video_only = {"streams": [AV["streams"][0]]}
        with self.assertRaisesRegex(ValueError, "AV file"):
            self.add(empty(), "talk.mp4", video_only)
        old = empty()
        old["authoringClientName"]["version"] = "2027.0.3"
        with self.assertRaisesRegex(ValueError, "verified Mac format-10"):
            self.add(old, "talk.mp4", AV)
        with patch.object(timeline.subprocess, "run", side_effect=FileNotFoundError):
            with self.assertRaisesRegex(ValueError, "install ffprobe"):
                timeline.add_source(empty(), self.root / "talk.mp4", self.destination)

    def test_place_builds_native_clips_lanes_and_canvas(self) -> None:
        doc = self.authored()
        before = copy.deepcopy(doc)
        spec = {
            "schema_version": 1,
            "canvas": {"width": 1080, "height": 1920},
            "targetLoudness": -14,
            "clips": [
                {
                    "track": 0,
                    "source": 2,
                    "stream": "video",
                    "duration": 5,
                    "mediaStart": "1/2",
                    "translation": [0, -475],
                    "crop": [420, 95, 420, 95],
                },
                {"track": 1, "source": 2, "stream": "audio", "duration": 5, "mediaStart": "1/2"},
                {
                    "track": 2,
                    "source": 3,
                    "stream": "image",
                    "duration": 5,
                    "translation": [380, 690],
                    "scale": 0.75,
                },
            ],
        }
        result, ids = timeline.place(doc, spec)
        self.assertEqual(doc, before)
        self.assertEqual(ids, [4, 5, 6])
        self.assertEqual(
            (result["width"], result["height"], result["targetLoudness"]), (1080.0, 1920.0, -14.0)
        )
        video, audio, image = (t["medias"][0] for t in project.scene_tracks(result)[0])
        self.assertEqual(video["_type"], "VMFile")
        self.assertEqual(
            (video["trackNumber"], video["mediaStart"], video["duration"]), (0, RATE // 2, 5 * RATE)
        )
        self.assertEqual(video["parameters"]["translation1"], -475.0)
        self.assertNotIn("translation0", video["parameters"])
        self.assertEqual(video["parameters"]["geometryCrop2"], 420.0)
        self.assertEqual(video["metadata"], timeline.CLIP_METADATA)
        self.assertEqual(
            (audio["_type"], audio["trackNumber"], audio["channelNumber"]), ("AMFile", 1, "0")
        )
        self.assertEqual(audio["parameters"], {})
        self.assertEqual(image["mediaDuration"], 1)
        self.assertEqual(image["trimStartSum"], 1)
        self.assertEqual(image["parameters"]["scale0"], 0.75)
        self.assertEqual(len(result["timeline"]["trackAttributes"]), 3)
        self.assertTrue(project.validate(result, self.root)["ok"])

    def test_stereo_audio_and_projects_without_a_source_bin(self) -> None:
        stereo = copy.deepcopy(AV)
        stereo["streams"][1]["channels"] = 2
        bare = empty()
        del bare["sourceBin"]
        doc, source_id = self.add(bare, "talk.mp4", stereo)
        clip = {"track": 0, "source": source_id, "stream": "audio", "duration": 1}
        result, _ = timeline.place(doc, {"schema_version": 1, "clips": [clip]})
        self.assertEqual(project.scene_tracks(result)[0][0]["medias"][0]["channelNumber"], "0,1")
        del bare["timeline"]["id"]
        canvas = {"schema_version": 1, "canvas": {"width": 1080, "height": 1920}}
        self.assertEqual(timeline.place(bare, canvas)[0]["width"], 1080.0)

    def test_place_refuses_overlaps_out_of_range_and_bad_specs(self) -> None:
        doc = self.authored()
        clip = {"track": 0, "source": 2, "stream": "video", "duration": 2}
        first, _ = timeline.place(doc, {"schema_version": 1, "clips": [clip]})
        cases = [
            (first, [dict(clip, start=1)], "overlaps"),
            (doc, [dict(clip, duration=8)], "exceeds"),
            (doc, [dict(clip, track=3)], "next new lane"),
            (doc, [dict(clip, source=99)], "no source"),
            (doc, [dict(clip, stream="audio", crop=[0, 0, 0, 0])], "no geometry"),
            (doc, [dict(clip, crop=[-1, 0, 0, 0])], "crop"),
            (doc, [dict(clip, start=1 / 3)], "whole at the project editRate"),
            (doc, [dict(clip, stream="image")], "single stream"),
            (doc, [dict(clip, extra=1)], "each clip needs"),
        ]
        for base, clips, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                timeline.place(base, {"schema_version": 1, "clips": clips})
        adjacent, _ = timeline.place(first, {"schema_version": 1, "clips": [dict(clip, start=2)]})
        self.assertEqual(len(project.scene_tracks(adjacent)[0][0]["medias"]), 2)
        for spec in (
            {"clips": []},
            {"schema_version": 1, "bogus": 1},
            {"schema_version": 1, "targetLoudness": 3},
        ):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                timeline.place(doc, spec)

    def test_stream_durations_come_from_stream_timing_or_refuse(self) -> None:
        timed = copy.deepcopy(AV)
        for stream in timed["streams"]:
            del stream["duration"]
        timed["streams"][0].update(duration_ts=110080, time_base="1/15360")
        timed["streams"][1].update(duration_ts=345535, time_base="1/48000")
        doc, _ = self.add(empty(), "talk.mp4", timed)
        self.assertEqual(
            [t["range"] for t in doc["sourceBin"][0]["sourceTracks"]], [[0, 344000], [0, 345535]]
        )
        del timed["streams"][1]["duration_ts"]
        with self.assertRaisesRegex(ValueError, "no audio stream duration"):
            self.add(empty(), "talk.mp4", timed)

    def test_rational_existing_clip_times_are_respected(self) -> None:
        doc = self.authored()
        clip = {"track": 0, "source": 2, "stream": "video", "duration": 1}
        first, _ = timeline.place(doc, {"schema_version": 1, "clips": [clip]})
        existing = project.scene_tracks(first)[0][0]["medias"][0]
        existing.update(start=f"{RATE * 3}/2", duration=f"{RATE}/3")
        with self.assertRaisesRegex(ValueError, "overlaps"):
            timeline.place(first, {"schema_version": 1, "clips": [dict(clip, start="7/4")]})
        result, _ = timeline.place(first, {"schema_version": 1, "clips": [dict(clip, start=0)]})
        self.assertEqual(len(project.scene_tracks(result)[0][0]["medias"]), 2)

    def test_new_lanes_index_global_track_attributes(self) -> None:
        doc = self.authored()
        clip = {"track": 0, "source": 2, "stream": "video", "duration": 1}
        doc, _ = timeline.place(doc, {"schema_version": 1, "clips": [clip, dict(clip, track=1)]})
        tracks = project.scene_tracks(doc)[0]
        tracks[1]["trackIndex"] = 2
        doc["timeline"]["trackAttributes"].append(copy.deepcopy(timeline.TRACK_ATTRIBUTES))
        result, _ = timeline.place(doc, {"schema_version": 1, "clips": [dict(clip, track=2)]})
        self.assertEqual([t["trackIndex"] for t in project.scene_tracks(result)[0]], [0, 2, 3])
        self.assertEqual(len(result["timeline"]["trackAttributes"]), 4)

    def container(self, kind: str) -> tuple[dict, dict]:
        doc, _ = timeline.place(
            self.authored(),
            {
                "schema_version": 1,
                "clips": [
                    {"source": 2, "stream": "video", "track": 0, "start": 1, "duration": 2},
                    {
                        "source": 2,
                        "stream": "video",
                        "track": 0,
                        "start": 3,
                        "duration": 2,
                        "mediaStart": 2,
                    },
                    {"source": 2, "stream": "video", "track": 1, "start": 1, "duration": 4},
                ],
            },
        )
        track = project.scene_tracks(doc)[0][0]
        first, second = track["medias"]
        first["start"] = 0
        second["start"] = 2 * RATE if kind == "StitchedMedia" else 0
        parent = dict(
            id=10,
            _type=kind,
            start=RATE,
            duration=4 * RATE,
            scalar=1,
            mediaStart=0,
            mediaDuration=4 * RATE,
            effects=[],
            animationTracks={},
            parameters={"geometryCrop0": 0.0},
        )
        if kind == "StitchedMedia":
            first.update(scalar=2, mediaDuration=4 * RATE)
            audio = timeline.new_clip(
                11,
                {"stream": "audio", "duration": 2},
                doc["sourceBin"][0],
                RATE,
            )
            audio.update(scalar=2, mediaDuration=4 * RATE)
            linked = {
                key: first[key]
                for key in ("start", "duration", "mediaStart", "mediaDuration", "scalar")
            }
            parent.update(
                minMediaStart=0,
                medias=[
                    dict(linked, id=12, _type="UnifiedMedia", video=first, audio=audio),
                    second,
                ],
            )
        else:
            second.update(duration=4 * RATE, mediaDuration=4 * RATE)
            first["animationTracks"] = {"opacity": {"keyframes": [{"time": 0, "value": 1}]}}
            parent["tracks"] = [dict(medias=[first]), dict(medias=[second])]
        track["medias"] = [parent]
        return doc, parent

    def fit_fixture(self) -> tuple[dict, dict, dict, dict]:
        doc = empty()
        doc["sourceBin"] = [
            {
                "id": 2,
                "src": "./qr.png",
                "rect": [0, 0, 100, 60],
                "sourceTracks": [{"type": 1, "trackRect": [0, 0, 100, 60]}],
            },
            {
                "id": 7,
                "src": "./badge.png",
                "rect": [0, 0, 41, 20],
                "sourceTracks": [{"type": 1, "trackRect": [0, 0, 41, 20]}],
            },
        ]
        image = timeline.new_clip(
            3,
            dict(stream="image", duration=1, scale=[1.5, 0.5], crop=[10, 6, 20, 8]),
            doc["sourceBin"][0],
            RATE,
        )
        image["parameters"].update(
            translation0={"type": "double", "defaultValue": "121/4", "interp": "eioe"},
            translation1=-5.5,
        )
        # A second image with a 20.5x10 footprint; callouts are refused for visible fitting.
        callout = timeline.new_clip(
            4, dict(stream="image", duration=1, scale=[0.5, 0.5]), doc["sourceBin"][1], RATE
        )
        callout["parameters"].update(translation0=-40, translation1=30)
        audio = dict(_type="AMFile", id=6, start=0, duration=RATE, parameters={"volume": 0.5})
        group = dict(
            _type="Group",
            id=5,
            start=0,
            duration=RATE,
            attributes=dict(widthAttr=0, heightAttr=0, ident="fit"),
            parameters=dict(translation0=9, translation1=4, scale0=2, scale1=0.5),
            tracks=[dict(medias=[image]), dict(medias=[callout]), dict(medias=[audio])],
        )
        project.scene_tracks(doc)[0].append(dict(medias=[group]))
        return doc, group, image, callout

    def test_fit_group_visible_sizes_and_preserves_positions(self) -> None:
        doc, original, _, _ = self.fit_fixture()
        previous = copy.deepcopy(doc)
        result = timeline.fit_group(doc, 5, visible=True)
        group = project.scene_tracks(result)[0][0]["medias"][0]
        image, callout, audio = (track["medias"][0] for track in group["tracks"])
        self.assertEqual(group["attributes"], dict(widthAttr=125.5, heightAttr=51.5, ident="fit"))
        parent = group["parameters"]
        self.assertEqual((parent["translation0"], parent["translation1"]), (34, 8.625))
        image_x = image["parameters"]["translation0"]
        self.assertEqual(image_x, {"type": "double", "defaultValue": 17.75, "interp": "eioe"})
        self.assertEqual(parent["translation0"] + 2 * image_x["defaultValue"], 69.5)
        self.assertEqual(parent["translation1"] + 0.5 * image["parameters"]["translation1"], 1.25)
        self.assertEqual(parent["translation0"] + 2 * callout["parameters"]["translation0"], -71)
        self.assertEqual(parent["translation1"] + 0.5 * callout["parameters"]["translation1"], 19)
        self.assertEqual(audio, original["tracks"][2]["medias"][0])
        self.assertEqual(doc, previous)
        self.assertEqual(timeline.fit_group(result, 5, visible=True), result)

    def test_fit_group_canvas_stages_only_group_dimensions(self) -> None:
        doc, group, image, _ = self.fit_fixture()
        image["parameters"]["rotation2"] = 30
        self.destination.write_bytes(project.encode_document(doc))
        before = self.destination.read_bytes()
        output = self.root / "candidate.tscproj"
        with contextlib.redirect_stdout(io.StringIO()) as stdout:
            code = timeline.main(
                [
                    "fit-group",
                    str(self.destination),
                    "--clip-id",
                    "5",
                    "--canvas",
                    "--output",
                    str(output),
                ]
            )
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["clipIds"], [5])
        self.assertEqual(self.destination.read_bytes(), before)
        group["attributes"].update(widthAttr=1920, heightAttr=1080)
        self.assertEqual(project.load(output)[0], doc)

    def test_fit_group_visible_refuses_unknown_or_dynamic_bounds(self) -> None:
        output = self.root / "candidate.tscproj"
        for case, message in (
            ("rotation", "reset rotation"),
            ("keyframes", "remove effects, behaviors and animation"),
            ("animationTracks", "remove effects, behaviors and animation"),
            ("kind", "unsupported child kind"),
            ("callout", "unsupported child kind Callout"),
            ("trimmed", "untrimmed, unity-speed Group"),
            ("outside", "children inside its bounds"),
            ("source", "source ID"),
            ("crop", "valid crops"),
            ("precision", "cannot be written exactly"),
            ("empty", "visible visual children"),
        ):
            with self.subTest(case=case):
                doc, group, image, callout = self.fit_fixture()
                if case == "rotation":
                    image["parameters"]["rotation2"] = 30
                elif case == "keyframes":
                    image["parameters"]["translation0"]["keyframes"] = [{"time": 0, "value": 10}]
                elif case == "animationTracks":
                    group["animationTracks"] = {"visual": [{"start": 0}]}
                elif case == "kind":
                    callout["_type"] = "Group"
                    callout["parameters"]["opacity"] = 0
                elif case == "callout":
                    callout["_type"] = "Callout"
                elif case == "trimmed":
                    group.update(mediaStart=RATE // 2, mediaDuration=RATE)
                elif case == "outside":
                    # Starts at the Group's end, so it never plays.
                    callout["start"] = group["duration"]
                elif case == "source":
                    doc["sourceBin"].clear()
                elif case == "crop":
                    image["parameters"]["geometryCrop2"] = 100
                elif case == "precision":
                    callout["parameters"]["translation0"] = "-119/3"
                elif case == "empty":
                    group["tracks"] = group["tracks"][2:]
                self.destination.write_bytes(project.encode_document(doc))
                with contextlib.redirect_stderr(io.StringIO()) as stderr:
                    code = timeline.main(
                        [
                            "fit-group",
                            str(self.destination),
                            "--clip-id",
                            "5",
                            "--visible",
                            "--output",
                            str(output),
                        ]
                    )
                self.assertEqual(code, 1)
                self.assertIn(message, json.loads(stderr.getvalue())["error"])
                self.assertFalse(output.exists())

    def test_ungroup_keeps_absolute_clocks_and_layer_order(self) -> None:
        doc, parent = self.container("Group")
        parent["attributes"] = {"ident": "Group 1", "widthAttr": 0.0, "heightAttr": 0.0}
        parent["tracks"][0]["metadata"] = {"IsLocked": "False", "trackHeight": "78"}
        before = copy.deepcopy(doc)
        result, ids = timeline.lift(doc, 10, "Group")
        self.assertEqual(doc, before)
        self.assertEqual(ids, [4, 5])
        tracks = project.scene_tracks(result)[0]
        self.assertEqual([track["trackIndex"] for track in tracks], [0, 2, 1])
        self.assertEqual(tracks[2], project.scene_tracks(doc)[0][1])
        for track, original_track in zip(tracks[:2], parent["tracks"], strict=True):
            original = original_track["medias"][0]
            self.assertEqual(track["medias"], [dict(original, start=parent["start"])])
        self.assertEqual(project.native_lane_collisions(result), [])
        self.assertTrue(project.validate(result, self.root)["ok"])

    def test_ungroup_single_lane_preserves_root_lane_state(self) -> None:
        doc, parent = self.container("Group")
        parent["tracks"][0]["medias"] = []
        child = parent["tracks"][1]["medias"][0]
        tracks = project.scene_tracks(doc)[0]
        tracks[0]["metadata"] = {"IsLocked": "True"}
        tracks[0]["opaque"] = {"keep": True}
        attributes = doc["timeline"]["trackAttributes"]
        attributes[0].update(ident="Dialogue", audioMuted=True, videoHidden=True)

        result, ids = timeline.lift(doc, 10, "Group")

        self.assertEqual(ids, [child["id"]])
        self.assertEqual(
            project.scene_tracks(result)[0],
            [dict(tracks[0], medias=[dict(child, start=parent["start"])]), tracks[1]],
        )
        self.assertEqual(result["timeline"]["trackAttributes"], attributes)

    def test_ungroup_refuses_bounds_that_crop_a_child(self) -> None:
        doc, parent = self.container("Group")
        # The source video is 1920 by 1080 with default geometry.
        for key, value in (("widthAttr", 640.0), ("heightAttr", 360.0)):
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, f"Group attribute {key}"),
            ):
                parent["attributes"] = {key: value}
                timeline.lift(doc, 10, "Group")

    def test_ungroup_refuses_unknown_group_attributes(self) -> None:
        doc, parent = self.container("Group")
        parent["attributes"] = {"opaque": {}}
        with self.assertRaisesRegex(ValueError, "unmapped attributes: opaque"):
            timeline.lift(doc, 10, "Group")

    def test_ungroup_refuses_unmapped_lane_state_without_writing(self) -> None:
        output = self.root / "candidate.tscproj"
        for location in ("child", "root track", "root attributes"):
            for fields in (
                {"metadata": {"IsLocked": "True"}},
                {"metadata": {"trackHeight": "96"}},
                {"metadata": {"opaque": ["keep"]}},
                {"opaque": {}},
            ):
                with self.subTest(location=location, fields=fields):
                    doc, parent = self.container("Group")
                    root = project.scene_tracks(doc)[0][0]
                    lane = {
                        "child": parent["tracks"][1],
                        "root track": root,
                        "root attributes": doc["timeline"]["trackAttributes"][root["trackIndex"]],
                    }[location]
                    lane.update(fields)
                    raw = project.encode_document(doc)
                    self.destination.write_bytes(raw)
                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr):
                        self.assertEqual(
                            timeline.main(
                                [
                                    "ungroup",
                                    str(self.destination),
                                    "--clip-id",
                                    "10",
                                    "--output",
                                    str(output),
                                ]
                            ),
                            1,
                        )
                    self.assertIn(
                        f"Group {location.split()[0]} lane has non-default or unmapped metadata",
                        json.loads(stderr.getvalue())["error"],
                    )
                    self.assertFalse(output.exists())
                    self.assertEqual(self.destination.read_bytes(), raw)

    def test_unstitch_stages_linked_clips_with_mirrored_absolute_starts(self) -> None:
        doc, parent = self.container("StitchedMedia")
        raw = project.encode_document(doc)
        self.destination.write_bytes(raw)
        output = self.root / "candidate.tscproj"
        argv = ["unstitch", str(self.destination), "--clip-id", "10", "--output", str(output)]
        for written in (True, False):
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(timeline.main(argv), 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual((report["written"], report["clipIds"]), (written, [12, 5]))
        self.assertEqual(self.destination.read_bytes(), raw)
        result, _ = project.load(output)
        original, second = parent["medias"]
        expected = dict(
            original,
            start=RATE,
            video=dict(original["video"], start=RATE),
            audio=dict(original["audio"], start=RATE),
        )
        tracks = project.scene_tracks(result)[0]
        self.assertEqual(tracks[0]["medias"], [expected, dict(second, start=3 * RATE)])
        self.assertEqual(tracks[1], project.scene_tracks(doc)[0][1])
        self.assertEqual(project.native_lane_collisions(result), [])
        self.assertTrue(project.validate(result, self.root)["ok"])

    def test_unstitch_refuses_stitched_hotspot_without_writing(self) -> None:
        doc, _ = self.container("StitchedMedia")
        doc = hotspots.edit_hotspot(doc, 10, "continue")
        raw = project.encode_document(doc)
        self.destination.write_bytes(raw)
        output = self.root / "candidate.tscproj"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertEqual(
                timeline.main(
                    ["unstitch", str(self.destination), "--clip-id", "10", "--output", str(output)]
                ),
                1,
            )
        self.assertIn(
            "StitchedMedia without unmapped attributes: hotspot",
            json.loads(stderr.getvalue())["error"],
        )
        self.assertFalse(output.exists())
        self.assertEqual(self.destination.read_bytes(), raw)

    def test_lift_refusals_leave_existing_project_and_candidate_untouched(self) -> None:
        output = self.root / "candidate.tscproj"
        for command, kind in (("ungroup", "Group"), ("unstitch", "StitchedMedia")):
            for patch_fields, error in (
                ({"scalar": 2}, "untrimmed, unity-speed"),
                ({"mediaStart": 1}, "untrimmed, unity-speed"),
                ({"mediaDuration": 5 * RATE}, "untrimmed, unity-speed"),
                ({"effects": [{"_type": "GenericBehaviorEffect"}]}, "effects, behaviors"),
                ({"animationTracks": {"opacity": {}}}, "animations"),
                ({"parameters": {"opacity": 0.5}}, "reset"),
                ({"parameters": []}, "parameters, attributes and metadata must be objects"),
                ({"attributes": None}, "parameters, attributes and metadata must be objects"),
                ({"metadata": "x"}, "parameters, attributes and metadata must be objects"),
                ({"metadata": {"AppliedThemeId": "t"}}, "unmapped metadata: AppliedThemeId"),
                ({"metadata": {"effectApplied": "fade"}}, "unmapped metadata: effectApplied"),
                ({"opaqueParentState": {"value": 1}}, "unmapped parent keys: opaqueParentState"),
            ):
                with self.subTest(command=command, fields=patch_fields):
                    doc, parent = self.container(kind)
                    parent.update(patch_fields)
                    raw = project.encode_document(doc)
                    self.destination.write_bytes(raw)
                    stderr = io.StringIO()
                    with contextlib.redirect_stderr(stderr):
                        self.assertEqual(
                            timeline.main(
                                [
                                    command,
                                    str(self.destination),
                                    "--clip-id",
                                    "10",
                                    "--output",
                                    str(output),
                                ]
                            ),
                            1,
                        )
                    self.assertIn(error, json.loads(stderr.getvalue())["error"])
                    self.assertFalse(output.exists())
                    self.assertEqual(self.destination.read_bytes(), raw)

    def test_lift_refuses_unsafe_child_layouts(self) -> None:
        doc, parent = self.container("StitchedMedia")
        parent["medias"][1]["duration"] = 4 * RATE
        with self.assertRaisesRegex(ValueError, "inside its untrimmed bounds"):
            timeline.lift(doc, 10, "StitchedMedia")
        parent["medias"][1].update(start=RATE, duration=2 * RATE)
        with self.assertRaisesRegex(ValueError, "contiguous"):
            timeline.lift(doc, 10, "StitchedMedia")
        doc, parent = self.container("Group")
        first, second = (lane["medias"][0] for lane in parent["tracks"])
        with self.assertRaisesRegex(ValueError, "top-level"):
            timeline.lift(doc, first["id"], "Group")
        first["_type"] = "Group"
        with self.assertRaisesRegex(ValueError, "leaf clips"):
            timeline.lift(doc, 10, "Group")
        first["_type"] = "VMFile"
        parent["tracks"] = [{"medias": [first, second]}]
        with self.assertRaisesRegex(ValueError, "overlaps"):
            timeline.lift(doc, 10, "Group")

    def test_fractional_frame_rate_is_an_exact_rational_string(self) -> None:
        ntsc = json.loads(json.dumps(AV))
        ntsc["streams"][0]["avg_frame_rate"] = "30000/1001"
        doc, _ = self.add(empty(), "talk.mp4", ntsc)
        self.assertEqual(doc["sourceBin"][0]["sourceTracks"][0]["sampleRate"], "30000/1001")

    def test_unusable_frame_rates_refuse_cleanly(self) -> None:
        for rate in ("0/0", "0/1"):
            broken = copy.deepcopy(AV)
            broken["streams"][0]["avg_frame_rate"] = rate
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                self.add(empty(), "talk.mp4", broken)

    def test_copy_source_keeps_transcription_and_rebases_paths(self) -> None:
        donor = self.authored()
        donor["sourceBin"][0]["sourceTracks"][1].update(
            transcriptionSet=True,
            parameters={
                "transcription": {"type": "string", "keyframes": [{"time": 0, "value": "Hi"}]}
            },
        )
        donor_path = self.root / "master" / "talk.tscproj"
        donor_path.parent.mkdir()
        donor["sourceBin"][0]["src"] = "../talk.mp4"
        target = self.authored()
        result, new_id = timeline.copy_source(target, self.destination, donor, donor_path, 2)
        self.assertEqual(new_id, 4)
        copied = result["sourceBin"][-1]
        self.assertEqual(copied["src"], "./talk.mp4")
        self.assertEqual(
            copied["sourceTracks"][1]["parameters"],
            donor["sourceBin"][0]["sourceTracks"][1]["parameters"],
        )
        with self.assertRaisesRegex(ValueError, "no single file source"):
            timeline.copy_source(target, self.destination, donor, donor_path, 99)
        other = copy.deepcopy(donor)
        other["authoringClientName"]["version"] = "2026.2.5"
        with self.assertRaisesRegex(ValueError, "same authoring build"):
            timeline.copy_source(target, self.destination, other, donor_path, 2)

    def test_cli_writes_new_candidates_and_refuses_different_existing_ones(self) -> None:
        source = self.root / "empty.tscproj"
        source.write_bytes(project.encode_document(empty()))
        output = self.root / "candidate.tscproj"
        argv = [
            "add-source",
            str(source),
            "--media",
            str(self.root / "qr.png"),
            "--output",
            str(output),
        ]
        for written in (True, False):
            stdout = io.StringIO()
            with (
                patch.object(timeline, "probe", return_value=PNG),
                contextlib.redirect_stdout(stdout),
            ):
                self.assertEqual(timeline.main(argv), 0)
            report = json.loads(stdout.getvalue())
            self.assertEqual((report["written"], report["sourceId"]), (written, 2))
        elsewhere = self.root / "staging" / "candidate.tscproj"
        elsewhere.parent.mkdir()
        (elsewhere.parent / "qr.png").write_bytes(b"other media")
        moved = [
            "add-source",
            str(source),
            "--media",
            str(self.root / "qr.png"),
            "--output",
            str(elsewhere),
        ]
        with (
            patch.object(timeline, "probe", return_value=PNG),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(timeline.main(moved), 0)
        self.assertEqual(project.load(elsewhere)[0]["sourceBin"][0]["src"], "./qr.png")
        self.assertEqual(
            project.load(elsewhere)[0]["sourceBin"][0]["metadata"],
            project.load(output)[0]["sourceBin"][0]["metadata"],
        )
        output.write_text("{}")
        stderr = io.StringIO()
        with patch.object(timeline, "probe", return_value=PNG), contextlib.redirect_stderr(stderr):
            self.assertEqual(timeline.main(argv), 1)
        self.assertIn("different data", json.loads(stderr.getvalue())["error"])
        with (
            patch.object(timeline, "probe", return_value=PNG),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(timeline.main(argv[:-1] + [str(source)]), 1)
        self.assertEqual(source.read_bytes(), project.encode_document(empty()))


if __name__ == "__main__":
    unittest.main()
