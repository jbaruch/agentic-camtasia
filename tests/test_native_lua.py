from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import annotations  # noqa: E402
import behaviors  # noqa: E402
import effects  # noqa: E402
import native_lua  # noqa: E402
import project  # noqa: E402
import transitions  # noqa: E402

TICKS = 705600000

# A stand-in for CamtasiaMCP: answers initialize, ignores notifications and
# replies to tools/call with the text in FAKE_TEXT (or exits early on FAKE_MODE).
FAKE_SERVER = """#!/usr/bin/env python3
import json, os, sys
for line in sys.stdin:
    message = json.loads(line)
    if message.get("method") == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": {}}), flush=True)
    elif message.get("method") == "tools/call":
        if os.environ.get("FAKE_MODE") == "exit":
            sys.exit(0)
        print("not json", flush=True)
        text = os.environ["FAKE_TEXT"].replace("SCRIPT", message["params"]["arguments"]["script_path"])
        reply = {"content": [{"type": "text", "text": text}], "isError": True}
        print(json.dumps({"jsonrpc": "2.0", "id": message["id"], "result": reply}), flush=True)
"""


def media(media_id: int, start: int, duration: int, **extra) -> dict:
    return {"id": media_id, "_type": "Callout", "start": start, "duration": duration, **extra}


def saved_media(media_id: int, start: int, duration: int, **extra) -> dict:
    return media(media_id, start, duration, mediaStart=0, mediaDuration=duration, scalar=1, **extra)


def document(*lanes: list[dict]) -> dict:
    return {
        "version": "10.0",
        "editRate": TICKS,
        "videoFormatFrameRate": 30,
        "width": 1920,
        "height": 1080,
        "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
        "timeline": {
            "sceneTrack": {
                "scenes": [{"csml": {"tracks": [{"medias": list(lane)} for lane in lanes]}}]
            }
        },
    }


def donor_document(kind: str) -> dict:
    # Observed in Camtasia Mac 2027.0.2, build 2027.147.
    clip = media(
        2,
        0,
        2 * TICKS,
        mediaStart=0,
        mediaDuration=2 * TICKS,
        scalar=1,
        parameters={f"geometryCrop{index}": 0.0 for index in range(4)},
        attributes={"ident": "", "autoRotateText": True},
        effects=[],
    )
    clip["def"] = {
        "kind": "remix",
        "shape": "speech-bubble2",
        "style": "basic",
        "text": "ABC",
        "width": 350.0,
        "height": 180.0,
    }
    doc = document([], [], [clip])
    doc.update(width=1920.0, height=1080.0)
    if kind == "effect":
        clip["effects"].append(
            {
                "effectName": "ColorAdjustment",
                "bypassed": False,
                "category": "categoryVisualEffects",
                "parameters": {
                    "brightness": 0.64,
                    "contrast": 3.98,
                    "saturation": 0.0,
                    "channel": 0,
                    "shadowRampStart": 0.0,
                    "shadowRampEnd": 0.0,
                    "highlightRampStart": 1.0,
                    "highlightRampEnd": 1.0,
                },
            }
        )
    elif kind == "behavior":
        fade_phase = {
            "type": 0,
            "characterOrder": 6,
            "offsetBetweenCharacters": 35280000,
            "suggestedDurationPerCharacter": TICKS,
            "overlapProportion": 0,
            "movement": 0,
            "springDamping": 5.0,
            "springStiffness": 50.0,
            "bounceBounciness": 0.45,
        }
        clip["effects"].append(
            {
                "_type": "GenericBehaviorEffect",
                "effectName": "fade",
                "bypassed": False,
                "start": 0,
                "duration": 2 * TICKS,
                "in": {"attributes": dict(fade_phase, name="fadeIn")},
                "center": {
                    "attributes": {
                        "name": "none",
                        "type": 0,
                        "characterOrder": 6,
                        "offsetBetweenCharacters": 0,
                        "secondsPerLoop": 1,
                        "numberOfLoops": -1,
                        "delayBetweenLoops": 0,
                    }
                },
                "out": {"attributes": dict(fade_phase, name="fadeOut")},
            }
        )
    elif kind == "transition":
        lane = doc["timeline"]["sceneTrack"]["scenes"][0]["csml"]["tracks"][2]
        lane["transitions"] = [
            {
                "name": "FourColorWipe",
                "duration": TICKS,
                "rightMedia": 2,
                "attributes": {
                    "Angle": 0.0,
                    "Color0-blue": 0.686274509803922,
                    "Color0-green": 0.345098039215686,
                    "Color0-red": 0.498039215686275,
                    "Color1-blue": 0.92156862745098,
                    "Color1-green": 0.772549019607843,
                    "Color1-red": 0.392156862745098,
                    "Color2-blue": 0.541176470588235,
                    "Color2-green": 0.301960784313725,
                    "Color2-red": 0.909803921568627,
                    "Color3-blue": 0.149019607843137,
                    "Color3-green": 0.701960784313725,
                    "Color3-red": 0.996078431372549,
                    "Width": 400.0,
                    "bypass": False,
                    "reverse": False,
                    "trivial": False,
                    "useAudioPreRoll": False,
                    "useVisualPreRoll": True,
                },
            }
        ]
    return doc


def observed(lane: int, position: int, start: int, duration: int, **extra) -> dict:
    row = {
        "lane": lane,
        "position": position,
        "start": start,
        "duration": duration,
        "effects": 0,
        "visualAnimations": 0,
        "geometry": {
            "xPosition": 0.0,
            "yPosition": 0.0,
            "xScale": 1.0,
            "yScale": 1.0,
            "cropLeft": 0.0,
            "cropTop": 0.0,
            "cropRight": 0.0,
            "cropBottom": 0.0,
        },
    }
    row.update(extra)
    return row


class LocateTests(unittest.TestCase):
    def test_clips_are_numbered_by_lane_and_start_like_the_lua_tracks(self) -> None:
        doc = document([media(9, TICKS, TICKS), media(4, 0, TICKS)], [media(7, 0, 2 * TICKS)])
        clips = [(c["lane"], c["position"], c["id"]) for c in native_lua.top_clips(doc)]
        self.assertEqual(clips, [(1, 1, 4), (1, 2, 9), (2, 1, 7)])
        self.assertEqual(native_lua.locate(doc, 9)["position"], 2)

    def test_mixed_numeric_timing_matches_loaded_ticks_in_lane_order(self) -> None:
        later = dict(media(9, 100, 50), start="100", duration="100/2")
        rows = native_lua.expected(document([later, media(4, 0, 100)]))
        self.assertEqual([row["id"] for row in rows], [4, 9])
        loaded = [observed(1, 1, 0, 100), observed(1, 2, 100, 50)]
        self.assertEqual(native_lua.compare(rows, loaded), [])

    def test_unknown_or_duplicate_clip_ids_refuse(self) -> None:
        doc = document([media(1, 0, TICKS), media(1, TICKS, TICKS)])
        for clip_id in (1, 5):
            with self.subTest(clip_id=clip_id), self.assertRaises(ValueError):
                native_lua.locate(doc, clip_id)

    def test_a_project_without_a_scene_timeline_refuses(self) -> None:
        with self.assertRaises(ValueError):
            native_lua.top_clips({"timeline": {}})


class ReadbackTests(unittest.TestCase):
    def test_other_effect_parameters_do_not_count_as_visual_animations(self) -> None:
        for effect_name, parameter_name in (("fade", "intensity"), ("MediaMatte", "matteMode")):
            with self.subTest(effect=effect_name, parameter=parameter_name):
                clip = media(
                    2,
                    0,
                    TICKS,
                    effects=[
                        {
                            "effectName": effect_name,
                            "parameters": {
                                parameter_name: {
                                    "keyframes": [dict(endTime=TICKS, duration=TICKS)]
                                },
                            },
                        }
                    ],
                )
                rows = native_lua.expected(document([clip]))
                self.assertEqual(
                    native_lua.compare(rows, [observed(1, 1, 0, TICKS, effects=1)]), []
                )

    def test_matte_intensity_interval_counts_as_a_visual_animation(self) -> None:
        duration = 2 * TICKS
        clip = media(
            2,
            0,
            duration,
            effects=[
                {
                    "effectName": "MediaMatte",
                    "bypassed": False,
                    "category": "categoryVisualEffects",
                    "parameters": {
                        "matteMode": 1,
                        "trackDepth": 10002,
                        "intensity": {
                            "type": "double",
                            "defaultValue": 0.0,
                            "keyframes": [
                                dict(
                                    time=0,
                                    endTime=duration,
                                    duration=duration,
                                    value=1.0,
                                    interp="linr",
                                )
                            ],
                        },
                    },
                }
            ],
        )
        rows = native_lua.expected(document([], [], [clip]))
        got = observed(3, 1, 0, duration, effects=1, visualAnimations=1)
        self.assertEqual(native_lua.compare(rows, [got]), [])
        got["visualAnimations"] = 0
        self.assertEqual(
            native_lua.compare(rows, [got]),
            ["lane 3 clip 1 (id 2): visualAnimations JSON 1 vs Camtasia 0"],
        )
        clip["animationTracks"] = {"visual": [dict(endTime=duration, duration=duration)]}
        saved_rows = native_lua.expected(document([], [], [clip]))
        self.assertEqual(saved_rows, rows)
        clip["animationTracks"]["visual"].append(dict(endTime=TICKS, duration=TICKS))
        self.assertEqual(native_lua.expected(document([], [], [clip]))[0]["visualAnimations"], 2)

    def test_matching_view_reports_no_mismatch(self) -> None:
        clip = media(
            3,
            0,
            TICKS,
            parameters={"translation1": -272.5, "scale0": 1.5, "geometryCrop3": 775.0},
            effects=[{"effectName": "fade"}],
            animationTracks={"visual": [{"endTime": TICKS, "duration": TICKS}]},
        )
        got = observed(1, 1, 0, TICKS, effects=1, visualAnimations=1)
        got["geometry"].update(yPosition=-272.5, xScale=1.5, cropBottom=775.0)
        self.assertEqual(native_lua.compare(native_lua.expected(document([clip])), [got]), [])

    def test_timing_geometry_and_counts_that_differ_are_reported(self) -> None:
        clip = media(3, 0, TICKS, parameters={"translation0": 10.0}, effects=[{}])
        got = observed(1, 1, 0, TICKS + 1)
        mismatches = native_lua.compare(native_lua.expected(document([clip])), [got])
        self.assertEqual(len(mismatches), 3)
        self.assertTrue(any("duration" in m for m in mismatches))
        self.assertTrue(any("xPosition JSON 10.0" in m for m in mismatches))
        self.assertTrue(any("effects JSON 1 vs Camtasia 0" in m for m in mismatches))

    def test_motion_path_position_is_not_compared_with_static_translation(self) -> None:
        clip = media(3, 0, TICKS, parameters={"scale0": 1.5}, effects=[{"effectName": "MediaPath"}])
        got = observed(1, 1, 0, TICKS, effects=1)
        got["geometry"].update(xPosition=-200.0, yPosition=-100.0, xScale=1.5)
        self.assertEqual(native_lua.compare(native_lua.expected(document([clip])), [got]), [])
        got["geometry"]["xScale"] = 1.0
        mismatches = native_lua.compare(native_lua.expected(document([clip])), [got])
        self.assertEqual(len(mismatches), 1)
        self.assertIn("xScale", mismatches[0])
        clip["effects"][0]["bypassed"] = True
        got["geometry"]["xScale"] = 1.5
        mismatches = native_lua.compare(native_lua.expected(document([clip])), [got])
        self.assertEqual(len(mismatches), 2)
        self.assertTrue(all("Position" in m for m in mismatches))

    def test_readback_expectations_require_object_fields(self) -> None:
        for field in ("parameters", "animationTracks"):
            with self.subTest(field=field):
                clip = media(3, 0, TICKS, **{field: [{}]})
                with self.assertRaisesRegex(
                    ValueError, rf"lane 1 clip 1 \(id 3\): correct {field} to a JSON object"
                ):
                    native_lua.expected(document([clip]))

    def test_missing_and_extra_clips_are_reported(self) -> None:
        rows = native_lua.expected(document([media(3, 0, TICKS)]))
        missing = native_lua.compare(rows, [])
        self.assertTrue(any("did not load" in m for m in missing))
        extra = native_lua.compare(rows, [observed(1, 1, 0, TICKS), observed(2, 1, 0, TICKS)])
        self.assertEqual(extra, ["lane 2 clip 1: Camtasia loaded a clip the JSON lacks"])

    def test_unreadable_geometry_on_a_visual_clip_fails(self) -> None:
        rows = native_lua.expected(document([media(3, 0, TICKS)]))
        got = observed(1, 1, 0, TICKS)
        del got["geometry"]["xPosition"]
        self.assertEqual(
            native_lua.compare(rows, [got]),
            ["lane 1 clip 1 (id 3): Camtasia could not read xPosition"],
        )

    def test_audio_clips_without_geometry_compare_timing_only(self) -> None:
        rows = native_lua.expected(document([media(3, 0, TICKS, _type="AMFile")]))
        audio = {"lane": 1, "position": 1, "start": 0, "duration": TICKS, "effects": 0}
        # The Lua encoder writes an empty table as a list; it must not break comparison.
        self.assertEqual(native_lua.compare(rows, [audio | {"geometry": []}]), [])

    def test_linked_av_clips_take_geometry_and_intervals_from_their_video(self) -> None:
        video = {
            "parameters": {"translation0": 42.0},
            "animationTracks": {"visual": [{"endTime": TICKS, "duration": TICKS}]},
        }
        clip = media(3, 0, TICKS, _type="UnifiedMedia", video=video, effects=[{}])
        row = native_lua.expected(document([clip]))[0]
        self.assertEqual((row["geometry"]["xPosition"], row["visualAnimations"]), (42.0, 1))
        self.assertEqual(row["effects"], 1)

    def test_keyframed_geometry_is_not_compared_as_a_scalar(self) -> None:
        clip = media(3, 0, TICKS, parameters={"scale0": {"type": "double", "keyframes": []}})
        rows = native_lua.expected(document([clip]))
        self.assertNotIn("xScale", rows[0]["geometry"])


class LuaTextTests(unittest.TestCase):
    def test_strings_become_decimal_escaped_lua_literals(self) -> None:
        self.assertEqual(native_lua.lua_string('a"\n'), '"\\97\\34\\10"')
        self.assertEqual(native_lua.lua_string("é"), '"\\195\\169"')

    def body(self, op: str, doc: dict, **values) -> str:
        return native_lua.EDIT_OPS[op](doc, argparse.Namespace(clip_id=4, **values))

    def test_construct_targets_the_clip_and_checks_the_native_name(self) -> None:
        doc = document([media(2, 0, TICKS)], [media(4, TICKS, 2 * TICKS)])
        body = self.body("behavior", doc, behavior="fade")
        self.assertIn(f"clip(2, 1, {TICKS}, {2 * TICKS})", body)
        self.assertIn("Camtasia.behaviorLibrary.behaviorNames", body)
        self.assertIn("addBehaviorEffect(P:createBehaviorEffect(", body)
        effect = self.body("effect", doc, effect="Glow")
        self.assertIn("m:addEffect(P:createEffect(", effect)

    def test_transitions_need_a_side_and_whole_positive_ticks(self) -> None:
        doc = document([media(4, 0, TICKS)])
        body = self.body("transition", doc, transition="Fade", side="right", duration="1/2")
        self.assertIn("P:createTransition(", body)
        self.assertIn(f", {TICKS // 2}))", body)
        self.assertIn("m.hasRightTransition", body)
        for values in ({"side": None, "duration": "1"}, {"side": "left", "duration": "0"}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                self.body("transition", doc, transition="Fade", **values)

    def test_captions_pass_the_style_only_when_given(self) -> None:
        doc = document([media(4, 0, TICKS, _type="AMFile")])
        self.assertIn("addDynamicCaptions(m)", self.body("captions", doc, style=None))
        styled = self.body("captions", doc, style="block")
        self.assertIn("addDynamicCaptions(m, ", styled)

    def test_times_must_land_on_whole_ticks(self) -> None:
        self.assertEqual(native_lua.whole_ticks(native_lua.rational("2.5"), TICKS, "t"), 1764000000)
        with self.assertRaises(ValueError):
            native_lua.whole_ticks(native_lua.rational("1/3"), 100, "t")
        with self.assertRaises(ValueError):
            native_lua.rational("soon")

    def test_split_uses_absolute_timeline_ticks_and_reads_both_pieces(self) -> None:
        doc = document([media(2, 0, TICKS)], [media(4, TICKS, 2 * TICKS)])
        doc["videoFormatFrameRate"] = "30000/1001"
        body = self.body("split", doc, at="1001/500")
        ticks = 1001 * TICKS // 500
        self.assertIn(f"clip(2, 1, {TICKS}, {2 * TICKS})", body)
        self.assertIn(f"track:splitAtTime({ticks})", body)
        self.assertIn(f"clip(2, 2, {ticks}, {3 * TICKS - ticks})", body)
        self.assertIn("after = {timing(left), timing(right)}", body)

    def test_split_refuses_edges_outside_subticks_and_subframes(self) -> None:
        doc = document([media(4, TICKS, 2 * TICKS)])
        for at, error in (
            ("0", "strictly inside"),
            ("1", "strictly inside"),
            ("3", "strictly inside"),
            ("4", "strictly inside"),
            ("1.0000000001", "whole number of project ticks"),
            ("1.01", "whole project frame"),
        ):
            with self.subTest(at=at), self.assertRaisesRegex(ValueError, error):
                self.body("split", doc, at=at)

    def test_audio_cuts_allow_subframes_but_require_whole_ticks(self) -> None:
        doc = document([media(4, TICKS, 2 * TICKS, _type="AMFile")])
        self.assertIn(
            f"track:splitAtTime({101 * TICKS // 100})", self.body("split", doc, at="1.01")
        )
        self.assertIn(
            f"m:trimStart({TICKS // 100})\nm:trimEnd({TICKS // 100})",
            self.body("trim", doc, start="0.01", end="0.01"),
        )
        for op, values in (
            ("split", {"at": "1.0000000001"}),
            ("trim", {"start": "0", "end": "1e-10"}),
        ):
            with (
                self.subTest(op=op),
                self.assertRaisesRegex(ValueError, "whole number of project ticks"),
            ):
                self.body(op, doc, **values)

    def test_video_cuts_refuse_subframes_on_each_new_edge(self) -> None:
        audio_stitch = media(
            4,
            TICKS,
            2 * TICKS,
            _type="StitchedMedia",
            medias=[media(5, 0, TICKS, _type="AMFile"), media(6, TICKS, TICKS, _type="AMFile")],
        )
        clips = [
            media(4, TICKS, 2 * TICKS, _type=kind)
            for kind in ("VMFile", "ScreenVMFile", "UnifiedMedia", "IMFile", "Callout")
        ]
        for clip in [*clips, audio_stitch]:
            doc = document([clip])
            for op, values in (
                ("split", {"at": "1.01"}),
                ("trim", {"start": "0.01", "end": "0"}),
                ("trim", {"start": "0", "end": "0.01"}),
            ):
                with (
                    self.subTest(kind=clip["_type"], op=op, values=values),
                    self.assertRaisesRegex(ValueError, "whole project frame"),
                ):
                    self.body(op, doc, **values)

    def test_video_trim_checks_resulting_timeline_edges_at_rational_fps(self) -> None:
        doc = document([media(4, TICKS, 2 * TICKS)])
        doc["videoFormatFrameRate"] = "30000/1001"
        body = self.body("trim", doc, start="1/1000", end="911/30000")
        self.assertIn(f"m:trimStart({TICKS // 1000})", body)
        self.assertIn(f"m:trimEnd({911 * TICKS // 30000})", body)

    def test_ripple_uses_native_scope_and_stitch_and_reports_timing(self) -> None:
        doc = document([media(2, 0, TICKS)], [media(4, TICKS, 2 * TICKS)])
        for lane, target in ((None, "P"), (2, "track")):
            for stitch, method in ((False, "rippleDelete"), (True, "rippleDeleteAndStitch")):
                with self.subTest(lane=lane, stitch=stitch):
                    body = self.body(
                        "ripple", doc, start="3/2", duration="1.5", track=lane, stitch=stitch
                    )
                    ticks = 3 * TICKS // 2
                    if lane is not None:
                        self.assertIn(f"local track = P.tracks[{lane}]", body)
                    self.assertIn(f"{target}:{method}({ticks}, {ticks})", body)
                    self.assertIn("local before = timings()", body)
                    self.assertIn("finish({before = before, after = timings()})", body)

    def test_ripple_accepts_subframe_ticks_in_audio_only_scope(self) -> None:
        audio = media(4, 0, 3 * TICKS, _type="AMFile")
        video = media(5, 0, 3 * TICKS, _type="VMFile")
        for doc, lane, target in (
            (document([audio]), None, "P"),
            (document([audio], [video]), 1, "track"),
        ):
            with self.subTest(lane=lane):
                body = self.body(
                    "ripple", doc, start="0.01", duration="0.01", track=lane, stitch=False
                )
                self.assertIn(f"{target}:rippleDelete({TICKS // 100}, {TICKS // 100})", body)

    def test_ripple_refuses_subframe_edges_in_mixed_scope(self) -> None:
        audio = media(4, 0, TICKS, _type="AMFile")
        video = media(5, TICKS, 2 * TICKS, _type="VMFile")
        for doc, lane in ((document([audio], [video]), None), (document([audio, video]), 1)):
            for start, duration, error in (
                ("0.01", "1", "--start.*whole project frame"),
                ("0", "1.01", "range end.*whole project frame"),
            ):
                with (
                    self.subTest(lane=lane, start=start, duration=duration),
                    self.assertRaisesRegex(ValueError, error),
                ):
                    self.body(
                        "ripple", doc, start=start, duration=duration, track=lane, stitch=False
                    )

    def test_ripple_accepts_container_boundaries_and_ignores_other_lanes(self) -> None:
        group = media(4, TICKS, 2 * TICKS, _type="Group")
        audio = media(5, 0, 3 * TICKS, _type="AMFile")
        doc = document([audio], [group])
        at_boundaries = self.body("ripple", doc, start="1", duration="2", track=None, stitch=False)
        other_lane = self.body("ripple", doc, start="1.5", duration="1", track=1, stitch=False)
        self.assertIn(f"P:rippleDelete({TICKS}, {2 * TICKS})", at_boundaries)
        self.assertIn(f"track:rippleDelete({3 * TICKS // 2}, {TICKS})", other_lane)

    def test_ripple_refuses_invalid_ranges_and_lanes(self) -> None:
        doc = document([media(4, 0, 3 * TICKS, _type="AMFile")])
        for start, duration, lane, error in (
            ("invalid", "1", None, "rational number"),
            ("0", "1/0", None, "rational number"),
            ("-1", "1", None, "--start.*nonnegative whole"),
            ("0", "-1", None, "--duration.*nonnegative whole"),
            ("0", "0", None, "positive --duration"),
            ("1e-10", "1", None, "--start.*whole number of project ticks"),
            ("0", "1e-10", None, "--duration.*whole number of project ticks"),
            ("2", "2", None, "exceeds the timeline"),
            ("3", "1", None, "exceeds the timeline"),
            ("0", "1", 0, "existing scene-0 lane"),
            ("0", "1", 2, "existing scene-0 lane"),
        ):
            with (
                self.subTest(start=start, duration=duration, lane=lane),
                self.assertRaisesRegex(ValueError, error),
            ):
                self.body("ripple", doc, start=start, duration=duration, track=lane, stitch=False)
        with self.assertRaisesRegex(ValueError, "exceeds the timeline"):
            self.body("ripple", document([]), start="0", duration="1", track=None, stitch=False)

    def test_trim_passes_only_positive_removed_amounts_in_ticks(self) -> None:
        doc = document([media(4, TICKS, 2 * TICKS)])
        body = self.body("trim", doc, start="1/2", end="0.2")
        self.assertIn(f"m:trimStart({TICKS // 2})\nm:trimEnd({TICKS // 5})", body)
        self.assertIn("after = timing(m)", body)
        self.assertNotIn("trimEnd", self.body("trim", doc, start="1", end="0"))

    def test_trim_refuses_negative_subticks_noop_and_empty_clip(self) -> None:
        doc = document([media(4, TICKS, TICKS)])
        for start, end, error in (
            ("-0.5", "0", "whole number of project ticks"),
            ("0", "0.0000000001", "whole number of project ticks"),
            ("0", "0", "remove some time"),
            ("1", "0", "positive clip duration"),
            ("1/2", "3/4", "positive clip duration"),
        ):
            with self.subTest(start=start, end=end), self.assertRaisesRegex(ValueError, error):
                self.body("trim", doc, start=start, end=end)

    def test_stretch_passes_rational_operands_and_reads_timing(self) -> None:
        doc = document([media(4, TICKS, TICKS)])
        body = self.body("stretch", doc, factor="3/2")
        self.assertIn("m:stretch(3 / 2)", body)
        self.assertIn("after = timing(m)", body)
        self.assertIn("m:stretch(1 / 3)", self.body("stretch", doc, factor="1/3"))
        self.assertIn("m:stretch(100 / 1)", self.body("stretch", doc, factor="100"))
        for factor in ("0", "-1/2", "101", "1e999"):
            with (
                self.subTest(factor=factor),
                self.assertRaisesRegex(ValueError, "greater than 0 and at most 100"),
            ):
                self.body("stretch", doc, factor=factor)
        for factor in ("1e-300", "1e-999"):
            with (
                self.subTest(factor=factor),
                self.assertRaisesRegex(ValueError, "one project tick"),
            ):
                self.body("stretch", doc, factor=factor)
        with self.assertRaisesRegex(ValueError, "invalid rational"):
            self.body("stretch", doc, factor="1/0")
        with self.assertRaisesRegex(ValueError, "Lua's numeric range"):
            self.body("stretch", doc, factor=f"{10**310 + 1}/{10**310}")
        stitched = document([media(4, TICKS, TICKS, _type="StitchedMedia")])
        with self.assertRaisesRegex(ValueError, "cannot stretch StitchedMedia"):
            self.body("stretch", stitched, factor="3/2")

    def test_stretch_can_extend_into_a_gap_and_ignores_other_lanes(self) -> None:
        doc = document(
            [media(4, TICKS, TICKS), media(5, 3 * TICKS, TICKS)], [media(6, 2 * TICKS, TICKS)]
        )
        self.assertIn("m:stretch(3 / 2)", self.body("stretch", doc, factor="3/2"))

    def test_audio_range_generates_each_native_call_at_subframe_ticks(self) -> None:
        doc = document(
            [],
            [
                media(4, 0, TICKS, _type="AMFile"),
                media(5, TICKS, TICKS, _type="UnifiedMedia", audio={"_type": "AMFile"}),
            ],
        )
        interval = f"Camtasia.TimeRange({TICKS // 2 + 1}, {TICKS - 1})"
        for mode, volume, call in (
            ("silence", None, f"silenceRange({interval}, {TICKS // 2})"),
            ("volume", "2/5", f"setVolumeInRange({interval}, 2 / 5, {TICKS // 2})"),
            ("restore", None, f"restoreAudioRange({interval}, {TICKS // 2})"),
        ):
            with self.subTest(mode=mode, volume=volume):
                body = self.body(
                    "audio-range",
                    doc,
                    track=2,
                    start=f"{TICKS // 2 + 1}/{TICKS}",
                    duration=f"{TICKS - 1}/{TICKS}",
                    ramp="1/2",
                    mode=mode,
                    volume=volume,
                )
                self.assertIn(f"timing(clip(2, 1, 0, {TICKS}))", body)
                self.assertIn(f"timing(clip(2, 2, {TICKS}, {TICKS}))", body)
                self.assertIn(f"track:{call}", body)
                self.assertIn("before = before, after = timings()", body)

    def test_audio_range_accepts_container_boundaries_and_ignores_other_lanes(self) -> None:
        doc = document(
            [
                media(4, 0, TICKS, _type="Group"),
                media(5, TICKS, TICKS, _type="AMFile"),
                media(6, 2 * TICKS, TICKS, _type="StitchedMedia"),
            ],
            [media(7, TICKS // 2, TICKS, _type="Group")],
        )
        body = self.body(
            "audio-range",
            doc,
            track=1,
            start="5/4",
            duration="1/2",
            ramp="1/4",
            mode="silence",
            volume=None,
        )
        interval = f"Camtasia.TimeRange({5 * TICKS // 4}, {TICKS // 2})"
        self.assertIn(f"track:silenceRange({interval}, {TICKS // 4})", body)

    def test_timing_lookup_refuses_nested_and_later_scene_targets(self) -> None:
        child = media(4, 0, TICKS)
        later_scene = document([media(3, 0, TICKS)])
        later_scene["timeline"]["sceneTrack"]["scenes"].extend(
            document([child])["timeline"]["sceneTrack"]["scenes"]
        )
        for doc in (
            document([media(3, 0, TICKS, _type="Group", tracks=[{"medias": [child]}])]),
            document([media(3, 0, TICKS, _type="StitchedMedia", medias=[child])]),
            document([media(3, 0, TICKS, _type="UnifiedMedia", video=child)]),
            later_scene,
        ):
            for op, values in (
                ("split", {"at": "1/2"}),
                ("trim", {"start": "0", "end": "1/2"}),
                ("stretch", {"factor": "3/2"}),
            ):
                with (
                    self.subTest(doc=doc, op=op),
                    self.assertRaisesRegex(ValueError, "clip 4 is outside the scene-0 top level"),
                ):
                    self.body(op, doc, **values)

    def test_timing_lookup_refuses_missing_or_ambiguous_ids(self) -> None:
        group = media(3, 0, TICKS, _type="Group", tracks=[{"medias": [media(4, 0, TICKS)]}])
        for doc in (document([media(3, 0, TICKS)]), document([group, media(4, TICKS, TICKS)])):
            with self.subTest(doc=doc), self.assertRaisesRegex(ValueError, "exactly one clip"):
                self.body("stretch", doc, factor="3/2")


class ReplyTests(unittest.TestCase):
    def test_the_sentinel_line_is_decoded_and_stderr_ignored(self) -> None:
        text = native_lua.SENTINEL + '{"a":[1,2]}\n\n--- stderr ---\nnoise\nexit 255'
        self.assertEqual(native_lua.parse_reply(text), {"a": [1, 2]})

    def test_a_lua_error_is_reported_with_its_message(self) -> None:
        with self.assertRaisesRegex(ValueError, "script.lua:3: boom"):
            native_lua.parse_reply("script.lua:3: boom\n\n--- stderr ---\nx")

    def test_a_timeout_reports_a_modal_as_a_residual(self) -> None:
        with self.assertRaisesRegex(
            ValueError, "Script Execution Request.*report it as a residual"
        ):
            native_lua.parse_reply("Timed out. Ensure Camtasia has an open project and retry.")

    def test_disabled_workflows_name_the_defaults_fix(self) -> None:
        def read(argv, **_):
            enabled = argv[-1] == "EnableAgenticWorkflows"
            return subprocess.CompletedProcess(argv, 0 if enabled else 1, "1" if enabled else "")

        with self.assertRaisesRegex(ValueError, "CMACFSAgenticWorkflows"):
            native_lua.workflows_enabled(read)
        native_lua.workflows_enabled(lambda argv, **_: subprocess.CompletedProcess(argv, 0, "1"))


class McpTests(unittest.TestCase):
    def setUp(self) -> None:
        self.server = Path(self.enterContext(tempfile.TemporaryDirectory())) / "CamtasiaMCP"
        self.server.write_text(FAKE_SERVER)
        self.server.chmod(0o755)

    def call(self, **env: str) -> str:
        with patch.dict(os.environ, env):
            return native_lua.call_mcp(self.server, self.server.with_name("x.lua"), 10)

    def test_the_tool_text_comes_back_for_the_script_path(self) -> None:
        text = self.call(FAKE_TEXT=native_lua.SENTINEL + "[SCRIPT]")
        self.assertTrue(text.endswith("x.lua]"))

    def test_a_server_that_exits_without_answering_refuses(self) -> None:
        with self.assertRaisesRegex(
            ValueError, "exited without an answer; repeat the native health check"
        ):
            self.call(FAKE_MODE="exit", FAKE_TEXT="")


@unittest.skipUnless(sys.platform == "darwin", "AppleScript needs macOS")
class AdoptionPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.candidate = root / "Staged template's copy.cmproj"
        self.candidate.mkdir()
        self.project = self.candidate / "project.tscproj"
        raw = project.encode_document(document())
        self.project.write_bytes(raw)
        self.marker = self.candidate / ".agentic-template.json"
        self.marker.write_text(
            json.dumps(
                dict(schema_version=1, Id="ID", Name="Starter", projectSha256=project.digest(raw))
            ),
            encoding="utf-8",
        )
        self.editor = root / "Fixture Camtasia.app"
        self.info = self.editor / "Contents" / "Info.plist"
        self.info.parent.mkdir(parents=True)
        self.write_editor("2027.0.2", "2027.147")

    def write_editor(self, release: str, build: str) -> None:
        self.info.write_bytes(
            plistlib.dumps(
                {
                    "CFBundleIdentifier": "com.techsmith.camtasia",
                    "CFBundleExecutable": "Camtasia",
                    "CFBundleShortVersionString": release,
                    "CFBundleVersion": build,
                }
            )
        )

    def preflight(self, output: Path | None = None) -> subprocess.CompletedProcess[str]:
        # Run the shipped preflight without compiling Camtasia's application terms.
        source = Path(native_lua.__file__).with_suffix(".applescript").read_text(encoding="utf-8")
        start = source.index("on preflightAdoption(")
        end = source.index("\nend preflightAdoption", start) + len("\nend preflightAdoption")
        output_start = source.index("on requireNewOutput(")
        output_end = source.index("\nend requireNewOutput", output_start) + len(
            "\nend requireNewOutput"
        )
        script = (
            'use framework "Foundation"\n'
            "use scripting additions\n"
            "on run argv\n"
            "  if (count argv) is 3 then return my requireNewOutput(item 3 of argv, item 1 of argv)\n"
            "  my preflightAdoption(item 1 of argv, item 2 of argv)\n"
            '  return "ready"\n'
            "end run\n" + source[start:end] + "\n" + source[output_start:output_end]
        )
        args = ["/usr/bin/osascript", "-", str(self.candidate), str(self.editor)]
        if output is not None:
            args.append(str(output))
        return subprocess.run(
            args,
            cwd=self.candidate.parent,
            input=script,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )

    def assert_refused(self, reason: str, output: Path | None = None) -> None:
        result = self.preflight(output)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")
        self.assertIn(reason, result.stderr)

    def test_intact_stage_and_matching_build_pass(self) -> None:
        result = self.preflight()
        self.assertEqual(
            (result.returncode, result.stdout.strip(), result.stderr), (0, "ready", "")
        )

    def test_output_is_canonicalized(self) -> None:
        directory = self.candidate.parent / "-"
        directory.mkdir()
        alias = self.candidate.parent / "Alias"
        alias.symlink_to(directory, target_is_directory=True)
        for output in (alias / "New.cmproj", Path("-/New.cmproj")):
            with self.subTest(output=output):
                result = self.preflight(output)
                self.assertEqual(
                    (result.returncode, result.stdout.strip(), result.stderr),
                    (0, str(directory / "New.cmproj"), ""),
                )

    def test_unsafe_outputs_are_refused(self) -> None:
        media = self.candidate / "media"
        media.mkdir()
        existing = self.candidate.parent / "Existing.CMPROJ"
        existing.mkdir()
        alias = self.candidate.parent / "Alias"
        alias.symlink_to(existing, target_is_directory=True)
        occupied = self.candidate.parent / "Occupied.cmproj"
        occupied.symlink_to(self.candidate.parent / "missing")
        for output, reason in (
            (self.candidate.parent / "New", "requires a new .cmproj output path"),
            (media / "New.cmproj", "outside the staged project"),
            (existing / "New.cmproj", "outside existing .cmproj bundles"),
            (alias / "New.cmproj", "outside existing .cmproj bundles"),
            (occupied, "output already exists"),
        ):
            with self.subTest(output=output):
                self.assert_refused(reason, output)

    def test_missing_or_invalid_marker_refuses_adoption(self) -> None:
        self.marker.unlink()
        self.assert_refused("Run bundles.py template")
        self.marker.write_text("{}", encoding="utf-8")
        self.assert_refused("Run bundles.py template")

    def test_changed_document_refuses_adoption(self) -> None:
        with self.project.open("ab") as stream:
            stream.write(b"\n")
        self.assert_refused("Staged project.tscproj SHA-256 changed")

    def test_wrong_release_or_build_refuses_adoption(self) -> None:
        for release, build in (("2027.0.3", "2027.147"), ("2027.0.2", "2027.148")):
            with self.subTest(release=release, build=build):
                self.write_editor(release, build)
                self.assert_refused("Adopt requires Camtasia Mac 2027.0.2 (build 2027.147)")


class DocumentActionTests(unittest.TestCase):
    editor = {"app": "/Camtasia.app", "pid": 7}
    candidate = Path("/disposable.tscproj")

    def test_document_refusals_report_the_reason(self) -> None:
        for action, refusal in (
            (
                "empty",
                "Other Camtasia documents are open; stop and record the open-documents state as a residual before running a native Lua command",
            ),
            ("check", "Expected only the requested project to be open"),
            ("discard", "Camtasia's open document is not the requested project; nothing was saved"),
            (
                "discard-path",
                "No open Camtasia document matches /disposable.tscproj. "
                "Verify the project path and open documents",
            ),
        ):
            result = subprocess.CompletedProcess([], 1, "", f"execution error: {refusal} (-2700)")
            with (
                self.subTest(action=action),
                patch.object(native_lua.subprocess, "run", return_value=result),
                self.assertRaisesRegex(ValueError, "Do not retry or write again") as raised,
            ):
                native_lua.applescript(action, self.candidate, self.editor)
            self.assertIn(refusal, str(raised.exception))
            if action == "empty":
                self.assertIn(
                    "record the open-documents state as a residual",
                    str(raised.exception),
                )
            self.assertNotIn("kill ", str(raised.exception))

    def test_preflight_timeout_points_to_failure_procedure(self) -> None:
        with (
            patch.object(
                native_lua.subprocess, "run", side_effect=subprocess.TimeoutExpired("osascript", 90)
            ),
            self.assertRaisesRegex(
                ValueError, r"Camtasia empty did not complete.*Do not retry or write again"
            ) as raised,
        ):
            native_lua.applescript("empty", self.candidate, self.editor)
        self.assertNotIn("kill ", str(raised.exception))

    def test_apple_event_timeout_points_to_failure_procedure(self) -> None:
        result = subprocess.CompletedProcess(
            [], 1, "", "execution error: AppleEvent timed out. (-1712)"
        )
        with (
            patch.object(native_lua.subprocess, "run", return_value=result),
            self.assertRaisesRegex(
                ValueError,
                r"Camtasia save failed.*AppleEvent timed out.*Do not retry or write again.*"
                r"Observe the operation.*preserve project state and diagnostics.*"
                r"Run native_health\.py.*Serialized native work and stability.*"
                r"references/native-verification\.md",
            ) as raised,
        ):
            native_lua.applescript("save", self.candidate, self.editor)
        for instruction in ("kill ", "relaunch", "rerun", "open -a"):
            self.assertNotIn(instruction, str(raised.exception))

    def test_open_stall_points_to_failure_procedure(self) -> None:
        opened = subprocess.CompletedProcess([], 0, "", "")
        loading = subprocess.CompletedProcess([], 1, "", "execution error: still loading (3)")
        with (
            patch.object(native_lua.subprocess, "run", side_effect=[opened, loading]),
            patch.object(native_lua.time, "monotonic", side_effect=[0, 1]),
            self.assertRaisesRegex(
                ValueError, r"did not finish opening.*Do not retry or write again"
            ),
        ):
            native_lua.open_document(self.candidate, self.editor, wait=0)


class SessionTests(unittest.TestCase):
    def setUp(self) -> None:
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = root / "talk.tscproj"
        self.project.write_text(json.dumps(document([media(4, 0, TICKS)])))
        app = root / "Camtasia.app"
        server = app / "Contents/Resources/CamtasiaMCP"
        server.parent.mkdir(parents=True)
        server.write_text("#!/bin/sh\n")
        server.chmod(0o755)
        self.actions: list[str] = []
        self.run_document_action = native_lua.applescript
        health = {"privacyService": {"pid": 1}, "editorPids": [7]}
        self.validate = self.enterContext(
            patch.object(native_lua.project, "validate", return_value={"ok": True})
        )
        for target, name, value in (
            (native_lua.project, "ensure_closed", None),
            (native_lua, "workflows_enabled", None),
            (native_lua.native_health, "require_healthy", health),
            (native_lua.native_roundtrip, "select_editor", {"app": str(app), "pid": 7}),
        ):
            self.enterContext(patch.object(target, name, return_value=value))
        self.enterContext(patch.object(native_lua, "applescript", side_effect=self.record))

    def record(self, action: str, *_: object) -> bool | str:
        self.actions.append(action)
        return "42 73" if action == "new" else True

    def test_an_invalid_project_refuses_before_camtasia_is_touched(self) -> None:
        self.validate.return_value = {"ok": False, "errors": ["duplicate sibling track index 1"]}
        with self.assertRaisesRegex(ValueError, "duplicate sibling track index"):
            native_lua.session(self.project, "", True, None, 5)
        self.assertEqual(self.actions, [])

    def test_a_failed_open_leaves_the_document_alone(self) -> None:
        with patch.object(native_lua, "open_document", side_effect=ValueError("stalled")):
            with self.assertRaisesRegex(ValueError, "stalled"):
                native_lua.session(self.project, "", True, None, 5)
        self.assertEqual(self.actions, ["empty"])

    def test_edit_removes_only_a_preflight_failure(self) -> None:
        output = self.project.with_name("invalid.tscproj")
        args = argparse.Namespace(output=output, editor_app=None, timeout=5)
        self.validate.return_value = {"ok": False, "errors": ["broken"]}
        with self.assertRaisesRegex(ValueError, "broken"):
            native_lua.edit(self.project, "", args)
        self.assertFalse(output.exists())
        self.assertEqual(self.actions, [])

    def test_confirmed_edit_failure_discards_only_the_open_candidate(self) -> None:
        original = self.project.read_bytes()
        reply = "Camtasia's Library asset duration differs from its staged timeline\n--- stderr ---"
        for matches in (True, False):
            output = self.project.with_name(f"candidate-{matches}.tscproj").resolve()
            args = argparse.Namespace(output=output, editor_app=None, timeout=5)
            opened = None
            self.actions.clear()

            def run(command, **_):
                nonlocal opened
                if command[0] == "open":
                    opened = Path(command[-1])
                    return subprocess.CompletedProcess(command, 0)
                action, path = command[2], Path(command[3])
                self.record(action)
                if action == "empty":
                    self.assertIsNone(opened)
                elif action == "check":
                    self.assertEqual(path, opened)
                elif action == "discard":
                    if path != opened:
                        return subprocess.CompletedProcess(
                            command, 1, "", "Camtasia's open document is not the requested project"
                        )
                    opened = None
                return subprocess.CompletedProcess(command, 0, "", "")

            def fail(*_):
                nonlocal opened
                self.assertEqual(opened, output)
                if not matches:
                    opened = self.project
                return reply

            with (
                self.subTest(matches=matches),
                patch.object(native_lua, "applescript", self.run_document_action),
                patch.object(native_lua.subprocess, "run", side_effect=run),
                patch.object(native_lua, "call_mcp", side_effect=fail) as mcp,
            ):
                with self.assertRaisesRegex(ValueError, "duration differs") as error:
                    native_lua.edit(self.project, "", args)
                self.assertEqual(self.actions, ["empty", "check", "discard"])
                self.assertEqual(output.read_bytes(), original)
                self.assertEqual(self.project.read_bytes(), original)
                if matches:
                    self.assertIn("Candidate document closed", str(error.exception))
                    mcp.side_effect = None
                    mcp.return_value = native_lua.SENTINEL + "{}"
                    native_lua.session(output, "", False, None, 5)
                    self.assertIsNone(opened)
                else:
                    self.assertIn("not the requested project", str(error.exception))
                    self.assertIn("native-verification.md", str(error.exception))
                    self.assertEqual(opened, self.project)

    def test_timeouts_preserve_the_candidate_and_stop_document_commands(self) -> None:
        original = self.project.read_bytes()
        for stage in ("script", "save"):
            output = self.project.with_name(stage + ".tscproj")
            args = argparse.Namespace(output=output, editor_app=None, timeout=5)
            self.actions.clear()

            def command(action, path, editor):
                self.record(action)
                if action == "save":
                    path.write_bytes(b"save in progress")
                    raise ValueError(
                        f"AppleEvent timed out. {native_lua.native_roundtrip.editor_recovery()}"
                    )
                return True

            reply = "Timed out" if stage == "script" else native_lua.SENTINEL + "{}"
            with (
                self.subTest(stage=stage),
                patch.object(native_lua, "open_document"),
                patch.object(native_lua, "applescript", side_effect=command),
                patch.object(native_lua, "call_mcp", return_value=reply),
                self.assertRaisesRegex(ValueError, "native-verification.md") as error,
            ):
                native_lua.edit(self.project, "", args)
            self.assertIn(str(output.resolve()), str(error.exception))
            self.assertEqual(str(error.exception).count("native-verification.md"), 1)
            self.assertEqual(self.actions, ["empty"] if stage == "script" else ["empty", "save"])
            self.assertEqual(
                output.read_bytes(), original if stage == "script" else b"save in progress"
            )
            self.assertEqual(self.project.read_bytes(), original)

    def test_read_only_close_timeout_does_not_retry_discard(self) -> None:
        with (
            patch.object(native_lua, "open_document"),
            patch.object(native_lua, "call_mcp", return_value=native_lua.SENTINEL + "{}"),
            patch.object(
                native_lua,
                "applescript",
                side_effect=[True, subprocess.TimeoutExpired("osascript", 90)],
            ) as commands,
            self.assertRaisesRegex(ValueError, "native-verification.md"),
        ):
            native_lua.session(self.project, "", False, None, 5)
        self.assertEqual([call.args[0] for call in commands.call_args_list], ["empty", "discard"])

    def test_each_cut_keeps_the_candidate_after_save_timeout_or_validation_failure(self) -> None:
        original = self.project.read_bytes()
        saved = original + b"\n"
        for op, inputs in (
            ("split", {"at": "1/2"}),
            ("trim", {"start": "0", "end": "1/2"}),
            ("stretch", {"factor": "3/2"}),
        ):
            for error_text in ("AppleEvent timed out", "fails validation: broken save"):
                output = self.project.with_name(f"{op}-{error_text.split()[0]}.tscproj")
                args = argparse.Namespace(
                    command=op, project=self.project, clip_id=4, output=output,
                    editor_app=None, timeout=5, **inputs,
                )  # fmt: skip
                self.actions.clear()
                self.validate.side_effect = [
                    {"ok": True},
                    {"ok": True},
                    {"ok": False, "errors": ["broken save"]},
                ]

                def command(action, path, editor):
                    self.record(action)
                    if action == "save":
                        path.write_bytes(saved)
                        if error_text == "AppleEvent timed out":
                            raise subprocess.TimeoutExpired(error_text, 90)
                    return True

                with (
                    self.subTest(op=op, failure=error_text),
                    patch.object(native_lua, "open_document"),
                    patch.object(native_lua, "applescript", side_effect=command),
                    patch.object(native_lua, "call_mcp", return_value=native_lua.SENTINEL + "{}"),
                ):
                    with self.assertRaisesRegex(ValueError, error_text) as error:
                        native_lua.run(args)
                    self.assertIn(str(output), str(error.exception))
                    self.assertEqual(self.actions, ["empty", "save"])
                    self.assertEqual(output.read_bytes(), saved)
                    self.assertEqual(self.project.read_bytes(), original)

    def test_missing_mcp_names_the_supported_build_before_editor_automation(self) -> None:
        server = self.project.parent / "Camtasia.app/Contents/Resources/CamtasiaMCP"
        server.unlink()
        with (
            patch.object(native_lua, "open_document") as open_document,
            self.assertRaisesRegex(
                ValueError,
                r"no executable CamtasiaMCP; use Camtasia Mac 2027\.0\.2 "
                r"\(build 2027\.147, project format 10\.0\)",
            ),
        ):
            native_lua.session(self.project, "", True, None, 5)
        open_document.assert_not_called()
        self.assertEqual(self.actions, [])

    def test_a_successful_script_saves_and_returns_its_result(self) -> None:
        reply = native_lua.SENTINEL + '{"after": 1}'
        with (
            patch.object(native_lua, "open_document"),
            patch.object(native_lua, "call_mcp", return_value=reply),
        ):
            result, editor = native_lua.session(self.project, "", True, None, 5)
        self.assertEqual((result, editor["pid"]), ({"after": 1}, 7))
        self.assertEqual(self.actions, ["empty", "save"])

    def test_fresh_donor_saves_the_only_new_document_without_opening_a_project(self) -> None:
        output = self.project.with_suffix(".cmproj")
        body = "finish({before = 0, after = 1})"

        def reply(_server: Path, script: Path, _timeout: float) -> str:
            self.assertTrue(script.read_text().endswith(body))
            return native_lua.SENTINEL + '{"before": 0, "after": 1}'

        with (
            patch.object(native_lua, "open_document") as opener,
            patch.object(native_lua, "call_mcp", side_effect=reply),
        ):
            result, _ = native_lua.session(output, lambda _app: body, True, None, 5)
        self.assertEqual(result["after"], 1)
        self.assertEqual(self.actions, ["empty", "new", "save-new"])
        opener.assert_not_called()

    def test_fresh_donor_discards_a_confirmed_noop_and_preserves_uncertain_state(self) -> None:
        output = self.project.with_suffix(".cmproj")
        for reply, message, actions in (
            (
                native_lua.SENTINEL + '{"before": 0, "after": 0}',
                "Scratch document closed",
                ["discard-new"],
            ),
            (
                "unknown effect\n\n--- stderr ---\nLua output",
                "Scratch document closed",
                ["discard-new"],
            ),
            ("Timed out", "Preserve.*the document state", []),
            (native_lua.SENTINEL + "{", "Preserve.*the document state", []),
            ("", "Preserve.*the document state", []),
        ):
            with (
                self.subTest(reply=reply),
                patch.object(native_lua, "call_mcp", return_value=reply),
                self.assertRaisesRegex(ValueError, message),
            ):
                self.actions.clear()
                native_lua.session(output, lambda _app: "", True, None, 5)
            self.assertEqual(self.actions, ["empty", "new", *actions])

    def test_fresh_donor_refuses_to_run_lua_without_both_ids(self) -> None:
        output = self.project.with_suffix(".cmproj")
        for reply in ("42\n", "42 0\n", "42 untitled\n"):
            self.actions.clear()

            def run(command, **_):
                action = command[2]
                self.record(action)
                self.assertEqual(
                    command[3:], [str(output), str(self.project.parent / "Camtasia.app")]
                )
                return subprocess.CompletedProcess(command, 0, reply if action == "new" else "", "")

            with (
                self.subTest(reply=reply),
                patch.object(native_lua, "applescript", self.run_document_action),
                patch.object(native_lua.subprocess, "run", side_effect=run),
                patch.object(native_lua, "call_mcp") as mcp,
                self.assertRaisesRegex(ValueError, "ownership unverified"),
            ):
                native_lua.session(output, lambda _app: "", True, None, 5)
            mcp.assert_not_called()
            self.assertEqual(self.actions, ["empty", "new"])

    def test_donor_save_failure_and_late_collision_require_both_captured_ids(self) -> None:
        for failure, cleanup_failure, cleanup_attempted in (
            ("The file couldn’t be saved. (9100)", "", True),
            ("Donor output already exists; choose a new bundle (9100)", "", True),
            (
                "The file couldn’t be saved. (9100)",
                "Donor ownership unverified. Preserve the open document state",
                True,
            ),
            ("AppleEvent timed out. (-1712)", "", False),
        ):
            output = self.project.with_suffix(".cmproj")
            self.actions.clear()

            def run(command, **_):
                action = command[2]
                self.record(action)
                if action == "new":
                    return subprocess.CompletedProcess(command, 0, "42 73\n", "")
                if action == "save-new":
                    self.assertEqual(command[5:], ["42", "73"])
                    output.write_bytes(b"preserved output")
                    return subprocess.CompletedProcess(command, 1, "", failure)
                if action == "discard-new":
                    self.assertEqual(command[5:], ["42", "73"])
                    if cleanup_failure:
                        return subprocess.CompletedProcess(command, 1, "", cleanup_failure)
                return subprocess.CompletedProcess(command, 0, "", "")

            with (
                self.subTest(failure=failure, cleanup_failure=cleanup_failure),
                patch.object(native_lua, "applescript", self.run_document_action),
                patch.object(native_lua.subprocess, "run", side_effect=run),
                patch.object(
                    native_lua,
                    "call_mcp",
                    return_value=native_lua.SENTINEL + '{"before":0,"after":1}',
                ),
                self.assertRaises(ValueError) as raised,
            ):
                native_lua.session(output, lambda _app: "", True, None, 5)
            self.assertEqual(
                self.actions, ["empty", "new", "save-new"] + ["discard-new"] * cleanup_attempted
            )
            self.assertIn(failure, str(raised.exception))
            if cleanup_failure:
                self.assertIn(cleanup_failure, str(raised.exception))
            self.assertEqual(
                "Scratch document closed" in str(raised.exception),
                cleanup_attempted and not cleanup_failure,
            )
            self.assertEqual(output.read_bytes(), b"preserved output")


class CommandTests(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.project = self.root / "talk.tscproj"
        self.doc = document([saved_media(4, 0, TICKS)])
        self.doc.update(width=1920, height=1080)
        self.project.write_text(json.dumps(self.doc))
        # The commands drive the macOS editor; CI exercises them with session mocked.
        self.enterContext(patch.object(native_lua.sys, "platform", "darwin"))
        self.enterContext(patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", self.root / "AutoSave"))

    def run_main(self, *argv: str) -> tuple[int, dict]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = native_lua.main(list(argv))
        return code, json.loads(out.getvalue() or err.getvalue())

    def test_captions_preflight_checks_consent_for_every_style(self) -> None:
        cases = (
            ("granted", 0, "1\n"),
            ("absent", 1, ""),
            ("false", 0, "0\n"),
        )
        preference = ["defaults", "read", "com.techsmith.camtasia", "EnableAITranscription"]
        for style, flags in (
            ("default", ()),
            ("block", ("--style", "block")),
            ("scrolling", ("--style", "scrolling")),
        ):
            for state, returncode, stdout in cases:
                with (
                    self.subTest(style=style, consent=state),
                    patch.object(
                        native_lua.subprocess,
                        "run",
                        return_value=subprocess.CompletedProcess(preference, returncode, stdout),
                    ) as defaults,
                    patch.object(
                        native_lua, "session", return_value=({"added": 1}, {"pid": 42})
                    ) as session,
                ):
                    output = self.root / f"{style}-{state}.tscproj"
                    code, report = self.run_main(
                        "captions",
                        str(self.project),
                        "--clip-id",
                        "4",
                        "--output",
                        str(output),
                        *flags,
                    )
                    if state == "granted":
                        self.assertEqual(code, 0, report)
                        self.assertTrue(report["ok"])
                        session.assert_called_once()
                        self.assertTrue(output.exists())
                    else:
                        self.assertEqual(code, 1, report)
                        self.assertFalse(report["ok"])
                        self.assertIn(
                            "defaults write com.techsmith.camtasia EnableAITranscription -bool YES",
                            report["error"],
                        )
                        session.assert_not_called()
                        self.assertFalse(output.exists())
                    defaults.assert_called_once()
                    self.assertEqual(defaults.call_args.args[0], preference)

    def structural_source(self, name: str, ident: int, kind: int) -> dict:
        path = self.root / name
        path.write_bytes(b"fixture source")
        return {
            "id": ident,
            "src": "./" + name,
            "rect": [0, 0, 320, 180],
            "sourceTracks": [{"type": kind, "range": [0, 20], "editRate": 2}],
        }

    def structural_edit(self, before: dict, after: dict, *flags: str) -> tuple[int, dict]:
        self.project.write_text(json.dumps(before))
        output = self.root / "candidate.tscproj"
        entry = native_lua.lanes(after)[0]["medias"][0]

        def save(candidate, _body, _save, _app, _timeout):
            candidate.write_text(json.dumps(after))
            return {"after": {key: entry[key] for key in ("start", "duration")}}, {"pid": 42}

        with patch.object(native_lua, "session", side_effect=save) as session:
            code, report = self.run_main(
                flags[0], str(self.project), "--track", "1", *flags[1:], "--output", str(output)
            )
        session.assert_called_once()
        self.assertEqual(json.loads(self.project.read_text()), before)
        self.assertEqual(json.loads(output.read_text()), after)
        output.unlink()
        return code, report

    def test_stitch_reports_saved_child_source_clocks_and_effective_end(self) -> None:
        for kind in ("VMFile", "ScreenVMFile"):
            with self.subTest(kind=kind):
                self.check_stitch_clocks(kind)

    def check_stitch_clocks(self, kind: str) -> None:
        take = self.structural_source("take.mov", 1, 0)
        first = saved_media(2, 0, 2 * TICKS, _type=kind, src=1)
        second = saved_media(3, 2 * TICKS, 2 * TICKS, _type=kind, src=1) | {"mediaStart": 2 * TICKS}
        before = document([first, second]) | {"sourceBin": [take]}
        children = [
            first | {"id": 91, "src": 90},
            second | {"id": 92, "src": 90, "duration": 4 * TICKS, "mediaDuration": 4 * TICKS},
        ]
        entry = saved_media(80, 0, 4 * TICKS, _type="StitchedMedia", medias=children)
        after = document([entry]) | {"sourceBin": [take | {"id": 90}]}
        args = ("stitch", "--first-at", "2", "--second-at", "0")
        code, report = self.structural_edit(before, after, *args)
        self.assertEqual(code, 0, report)
        self.assertEqual(
            report["savedEntry"]["children"][1],
            dict(
                type=kind,
                start=2 * TICKS,
                duration=4 * TICKS,
                effectiveDuration=2 * TICKS,
                mediaStart=2 * TICKS,
            ),
        )
        children[1]["mediaStart"] = TICKS
        code, report = self.structural_edit(before, after, *args)
        self.assertEqual(code, 1, report)
        self.assertIn("saved child differs", report["error"])

    def test_group_verifies_relative_clocks_and_renumbered_sources(self) -> None:
        sources = [
            self.structural_source("take.mov", 1, 0),
            self.structural_source("art.svg", 2, 1),
            self.structural_source("audio.wav", 3, 2),
        ]
        clips = [
            saved_media(i + 4, (2 * i + 2) * TICKS, TICKS, _type=kind, src=i + 1)
            for i, kind in enumerate(("VMFile", "IMFile", "AMFile"))
        ]
        sources[0]["sourceTracks"][0].update(range=[48000, 240000], editRate=48000)
        # Native 2027.0.2 still images have a one-frame stream held for the whole clip.
        sources[1]["sourceTracks"][0].update(range=[0, 1], editRate=600)
        # Native Camtasia 2027.0.2 clips carry this neutral metadata, including effectApplied.
        clips[0]["metadata"] = {
            "audiateLinkedSession": "",
            "clipSpeedAttribute": {"type": "bool", "value": False},
            "colorAttribute": {"type": "color", "value": [0, 0, 0, 0]},
            "effectApplied": "none",
        }
        clips[1].update(mediaDuration=1, trimStartSum=1)
        clips[2]["mediaStart"] = 2 * TICKS
        outside = saved_media(7, 7 * TICKS, TICKS)
        before = document([*clips, outside]) | {"sourceBin": sources}
        children = [
            item | {"id": item["id"] + 50, "src": item["src"] + 20, "start": item["start"] - TICKS}
            for item in clips
        ]
        parent = saved_media(
            30,
            TICKS,
            6 * TICKS,
            _type="Group",
            tracks=[{"medias": children}],
            attributes={"widthAttr": 320.0, "heightAttr": 180.0},
        )
        after = document([parent, outside | {"id": 90}]) | {
            "sourceBin": [source | {"id": source["id"] + 20} for source in sources]
        }
        args = ("group", "--start", "1", "--duration", "6", "--width", "320", "--height", "180")
        code, report = self.structural_edit(before, after, *args)
        self.assertEqual(code, 0, report)
        self.assertEqual(report["savedEntry"]["width"], 320)
        self.assertEqual(
            [item["start"] for item in report["savedEntry"]["children"]],
            [TICKS, 3 * TICKS, 5 * TICKS],
        )
        children[1]["start"] += 1
        code, report = self.structural_edit(before, after, *args)
        self.assertEqual(code, 1, report)
        self.assertIn("saved child differs", report["error"])

    def test_group_refuses_non_neutral_image_trim_before_session(self) -> None:
        source = self.structural_source("art.svg", 1, 1)
        clip = saved_media(2, 0, TICKS, _type="IMFile", src=1) | {"mediaDuration": 1}
        output = self.root / "candidate.tscproj"
        for trim, offset in ((2, 0), (-1, 0), (True, 0), (1, TICKS)):
            with self.subTest(trim=trim, offset=offset):
                image = clip | {"trimStartSum": trim, "mediaStart": offset}
                self.project.write_text(json.dumps(document([image]) | {"sourceBin": [source]}))
                with patch.object(native_lua, "session") as session:
                    code, report = self.run_main(
                        "group",
                        str(self.project),
                        "--track",
                        "1",
                        "--start",
                        "0",
                        "--duration",
                        "1",
                        "--output",
                        str(output),
                    )
                self.assertEqual(code, 1, report)
                self.assertIn("recreatable file clips", report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

    def test_group_uses_a_native_float_canvas_size(self) -> None:
        doc = document([]) | {"width": 1920.0, "height": 1080.0}
        size = native_lua.group_size(doc, argparse.Namespace(width=None, height=None))
        self.assertEqual(size, (1920, 1080))
        for bad in (1920.5, float("inf"), 0.0, True):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    native_lua.group_size(
                        document([]) | {"width": bad, "height": 1080.0},
                        argparse.Namespace(width=None, height=None),
                    )

    def test_import_reports_svg_and_lottie_using_native_saved_sources(self) -> None:
        for name, kind, length, flags in (
            ("art.svg", "IMFile", 3, ("--duration", "3")),
            ("animation.json", "VMFile", 2, ()),
            ("rec.trec", "ScreenVMFile", 2, ()),
        ):
            with self.subTest(name=name):
                source = self.structural_source(name, 1, int(kind == "IMFile"))
                placed = saved_media(2, TICKS, length * TICKS, _type=kind, src=1)
                code, report = self.structural_edit(
                    document([]),
                    document([placed]) | {"sourceBin": [source]},
                    "import",
                    "--media",
                    str(self.root / name),
                    "--at",
                    "1",
                    *flags,
                )
                self.assertEqual(code, 0, report)
                self.assertEqual(
                    report["savedEntry"],
                    dict(
                        type=kind,
                        start=TICKS,
                        duration=length * TICKS,
                        source=str(self.root / name),
                    ),
                )

    def test_import_autosave_cleanup_scopes_removal_and_preserves_failed_candidates(self) -> None:
        take = self.structural_source("take.mov", 1, 0)
        art = self.structural_source("media.mp4", 2, 0)
        original = saved_media(3, 0, TICKS, _type="VMFile", src=1)
        placed = saved_media(4, TICKS, 3 * TICKS, _type="VMFile", src=2)
        before = document([original]) | {"sourceBin": [take]}
        saved = document([original, placed]) | {"sourceBin": [take, art]}
        self.project.write_text(json.dumps(before))
        uuid = "01234567-89AB-CDEF-0123-456789ABCDEF"
        old, owned, other_sources, other_pid, bad_name = (
            f"{uuid}-{suffix}.tscproj"
            for suffix in ("7-0000", "7-0001", "7-0002", "70-0003", "8-7-0004")
        )
        for case, error in (
            ("success", ""),
            ("document-relative", ""),
            ("mismatch", ""),
            ("symlink-parent", ""),
            ("close", "did not confirm that all documents are closed"),
            ("pid", "editor PID is unverified"),
            ("ownership", "Cannot verify ownership"),
            ("listing", "Directory unreadable"),
            ("unlink", "Unlink refused"),
            ("save", "Save failed"),
        ):
            with self.subTest(case=case):
                autosaves = self.root / case
                autosaves.mkdir()
                output = self.root / f"{case}.tscproj"
                alias = self.root / f"{case}-media-root"
                alias.symlink_to(self.root, target_is_directory=True)
                snapshot_saved = saved | {
                    "sourceBin": [
                        art | {"src": ".././media.mp4"},
                        take | {"src": f"../{alias.name}/take.mov"},
                    ]
                }
                mismatched = snapshot_saved | {
                    "sourceBin": [
                        art | {"src": "../different/media.mp4"},
                        take | {"src": "../take.mov"},
                    ]
                }
                if case == "symlink-parent":
                    # Lexically this is ../media.mp4, but '..' applies after the link: elsewhere/media.mp4.
                    deep = self.root / "elsewhere" / "deep"
                    deep.mkdir(parents=True)
                    link = self.root / f"{case}-deep"
                    link.symlink_to(deep, target_is_directory=True)
                    mismatched = snapshot_saved | {
                        "sourceBin": [
                            art | {"src": f"../{link.name}/../media.mp4"},
                            take | {"src": "../take.mov"},
                        ]
                    }
                if case == "document-relative":
                    # Observed on 2027.0.2: sources relative to the saved document, not AutoSave.
                    snapshot_saved = saved
                (autosaves / old).write_text(json.dumps(snapshot_saved))
                retained = sorted([other_sources, other_pid, bad_name])
                iterdir = Path.iterdir
                unlink = Path.unlink

                def save(candidate, _body, _save, _app, _timeout):
                    candidate.write_text(json.dumps(saved))
                    (autosaves / owned).write_text(
                        json.dumps(
                            mismatched if case in ("mismatch", "symlink-parent") else snapshot_saved
                        )
                    )
                    (autosaves / other_sources).write_text(
                        "{bad json" if case == "ownership" else json.dumps(mismatched)
                    )
                    (autosaves / other_pid).write_text(json.dumps(snapshot_saved))
                    (autosaves / bad_name).write_text(json.dumps(snapshot_saved))
                    if case == "save":
                        raise ValueError(error)
                    return {"after": {"start": TICKS, "duration": 3 * TICKS}}, {
                        "pid": None if case == "pid" else 7
                    }

                def list_directory(path):
                    if path == autosaves and output.exists() and case == "listing":
                        raise PermissionError(error)
                    return iterdir(path)

                def unlink_snapshot(path, *args, **kwargs):
                    if path == autosaves / owned and case == "unlink":
                        raise PermissionError(error)
                    return unlink(path, *args, **kwargs)

                with (
                    patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
                    patch.object(native_lua, "session", side_effect=save),
                    patch.object(native_lua, "applescript", return_value=case != "close") as state,
                    patch.object(Path, "iterdir", list_directory),
                    patch.object(Path, "unlink", unlink_snapshot),
                ):
                    code, report = self.run_main(
                        "import",
                        str(self.project),
                        "--track",
                        "1",
                        "--at",
                        "1",
                        "--duration",
                        "3",
                        "--media",
                        str(self.root / "media.mp4"),
                        "--output",
                        str(output),
                    )
                self.assertEqual(json.loads(output.read_text()), saved)
                remaining = {old, *retained}
                if case in ("success", "document-relative", "mismatch", "symlink-parent"):
                    self.assertEqual(code, 0, report)
                    state.assert_called_once_with("empty", output, {"pid": 7})
                    self.assertTrue(report["ok"])
                    removed = case in ("success", "document-relative")
                    if not removed:
                        remaining.add(owned)
                        retained = sorted([owned, *retained])
                    self.assertEqual(report["autosaveRemoved"], [owned] if removed else [])
                    self.assertEqual(report["autosaveRetained"], retained)
                else:
                    remaining.add(owned)
                    self.assertEqual(code, 1, report)
                    self.assertFalse(report["ok"])
                    self.assertIn(error, report["error"])
                    if case == "save":
                        state.assert_not_called()
                    else:
                        self.assertEqual(report["candidate"], str(output))
                        self.assertEqual(report["autosaveError"], report["error"])
                        self.assertEqual(report["autosaveRemoved"], [])
                        self.assertEqual(
                            report["autosaveRetained"],
                            [] if case == "listing" else sorted([owned, *retained]),
                        )
                self.assertEqual({path.name for path in autosaves.iterdir()}, remaining)

    def test_structural_input_refusals_leave_no_candidate_or_session(self) -> None:
        source = self.structural_source("art.svg", 1, 1)
        take = self.structural_source("take.mov", 2, 0)
        take["sourceTracks"][0].update(range=[48000, 240000], editRate=48000)
        second_take = self.structural_source("other.mov", 3, 0)
        left = saved_media(4, 0, TICKS, _type="VMFile", src=2)
        right = saved_media(5, TICKS, TICKS, _type="VMFile", src=2)
        output = self.root / "candidate.tscproj"
        stitch = ("stitch", "--first-at", "0", "--second-at", "1")
        group = ("group", "--start", "0", "--duration", "1")
        import_args = ("import", "--media", str(self.root / "art.svg"), "--at")
        cases = (
            ([left, right], stitch, "contiguous source"),
            ([left, right | {"src": 3}], stitch, "same source"),
            ([left, right | {"start": 2 * TICKS}], (*stitch[:-1], "2"), "touching timeline"),
            ([left], ("group", "--start", "1/2", "--duration", "1"), "partially overlaps"),
            ([saved_media(4, 0, TICKS)], group, "supports top-level"),
            ([left | {"parameters": {"translation0": 40}}], group, "edited parameters"),
            ([left], (*group, "--width", "320"), "both positive"),
            (
                [left | {"mediaStart": 3 * TICKS + 1}],
                group,
                "exceeds its selected source stream range",
            ),
            ([left], (*import_args, "1"), "duration for still"),
            ([left], (*import_args, "1/31", "--duration", "1"), "whole project frame"),
            ([left], (*import_args, "0", "--duration", "1"), "overlaps"),
        )
        for clips, (command, *flags), message in cases:
            with self.subTest(message=message), patch.object(native_lua, "session") as session:
                self.project.write_text(
                    json.dumps(document(clips) | {"sourceBin": [source, take, second_take]})
                )
                code, report = self.run_main(
                    command, str(self.project), "--track", "1", *flags, "--output", str(output)
                )
                self.assertEqual(code, 1, report)
                self.assertIn(message, report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

    def test_edits_report_missing_top_level_clip_start_before_session(self) -> None:
        del project.scene_tracks(self.doc)[0][0]["medias"][0]["start"]
        self.project.write_text(json.dumps(self.doc))
        output = self.root / "candidate.tscproj"
        cases = {
            "effect": ("construct", "--effect", "Blur", "--clip-id", "4"),
            "behavior": ("construct", "--behavior", "Fade", "--clip-id", "4"),
            "transition": (
                "construct",
                "--transition",
                "Fade",
                "--clip-id",
                "4",
                "--side",
                "left",
                "--duration",
                "1",
            ),
            "captions": ("captions", "--clip-id", "4"),
            "audio-range": (
                "audio-range",
                "--track",
                "1",
                "--start",
                "0",
                "--duration",
                "1",
                "--mode",
                "silence",
                "--ramp",
                "1/10",
            ),
            "audio-split": ("audio-split", "--track", "1", "--at", "0", "--mode", "separate"),
            "place": (
                "place",
                "--kind",
                "placeholder",
                "--track",
                "1",
                "--at",
                "1",
                "--duration",
                "1",
            ),
            "hold": ("hold", "--track", "1", "--hold-track", "2", "--at", "0", "--duration", "1"),
            "smartfocus": ("smartfocus", "--clip-id", "4", "--duration", "1"),
            "split": ("split", "--clip-id", "4", "--at", "1/2"),
            "trim": ("trim", "--clip-id", "4", "--end", "1/2"),
            "stretch": ("stretch", "--clip-id", "4", "--factor", "2"),
            "ripple": ("ripple", "--start", "0", "--duration", "1"),
            "stitch": ("stitch", "--track", "1", "--first-at", "0", "--second-at", "1"),
            "group": ("group", "--track", "1", "--start", "0", "--duration", "1"),
            "import": ("import", "--track", "1", "--at", "0", "--media", "test.svg"),
        }
        self.assertEqual(cases.keys(), native_lua.EDIT_OPS.keys())
        for op, (command, *flags) in cases.items():
            with self.subTest(op=op), patch.object(native_lua, "session") as session:
                out, err = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    code = native_lua.main(
                        [command, str(self.project), "--output", str(output), *flags]
                    )
                self.assertEqual(code, 1)
                self.assertEqual(out.getvalue(), "")
                report = json.loads(err.getvalue())
                self.assertEqual(report.keys(), {"ok", "error"})
                self.assertIs(report["ok"], False)
                self.assertIn("run project.py validate", report["error"])
                self.assertIn("/medias/0/start", report["error"])
                session.assert_not_called()
                self.assertFalse(output.exists())

    def test_cuts_report_string_timing_before_session(self) -> None:
        output = self.root / "candidate.tscproj"
        for command, flags, clip_id, field, value in (
            ("split", ("--at", "1/2"), 4, "start", "0"),
            ("trim", ("--end", "1/2"), 4, "duration", str(TICKS)),
            ("stretch", ("--factor", "2"), 4, "duration", str(TICKS)),
            ("stretch", ("--factor", "2"), 5, "start", str(TICKS)),
        ):
            with self.subTest(command=command, clip_id=clip_id, field=field):
                clips = [saved_media(4, 0, TICKS), saved_media(5, TICKS, TICKS)]
                clips[clip_id - 4][field] = value
                self.project.write_text(json.dumps(document(clips)))
                with patch.object(native_lua, "session") as session:
                    code, report = self.run_main(
                        command,
                        str(self.project),
                        "--output",
                        str(output),
                        "--clip-id",
                        "4",
                        *flags,
                    )
                self.assertEqual(code, 1, report)
                self.assertIs(report["ok"], False)
                self.assertIn("use JSON numbers", report["error"])
                session.assert_not_called()
                self.assertFalse(output.exists())

    def test_donor_generates_native_lua_and_reports_the_saved_bundle(self) -> None:
        app = self.root / "Camtasia.app"
        callouts = app / "Contents/Resources/AnnotationsBin/Callout"
        callouts.mkdir(parents=True)
        for stem in (native_lua.DONOR_ANCHOR, "custom"):
            (callouts / f"{stem}.json").write_text('{"text":"bubble"}')
        for kind, name, statement in (
            (
                "effect",
                "ColorAdjustment",
                f"P:createEffect({native_lua.lua_string('ColorAdjustment')})",
            ),
            ("behavior", "fade", f"P:createBehaviorEffect({native_lua.lua_string('fade')})"),
            (
                "transition",
                "FourColorWipe",
                f"P:createTransition({native_lua.lua_string('FourColorWipe')}, P.editFPS)",
            ),
            ("callout", "custom", "finish({before = 0, after = 1})"),
        ):

            def fake_save(path, body, save, _editor, _timeout):
                script = body(app)
                self.assertIn("P:createCalloutFromJsonWithDuration(", script)
                self.assertIn(statement, script)
                self.assertNotIn("createMedia", script)
                self.assertTrue(save)
                path.mkdir()
                (path / "project.tscproj").write_text(json.dumps(donor_document(kind)))
                return {"before": 0, "after": 1}, {"app": str(app)}

            output = self.root / f"{kind}.cmproj"
            with (
                self.subTest(kind=kind),
                patch.object(native_lua, "session", side_effect=fake_save),
            ):
                code, report = self.run_main("donor", "--output", str(output), f"--{kind}", name)
                self.assertEqual((code, report["kind"], report["name"]), (0, kind, name))
                self.assertEqual(report["candidate"], str(output))
                self.assertTrue(report["validation"]["ok"])
                self.assertFalse(report["renderVerified"])

    def test_json_helpers_add_from_native_saved_donors(self) -> None:
        base = self.root / "base.tscproj"
        base.write_text(json.dumps(donor_document("callout")))
        for kind, helper, args in (
            (
                "effect",
                effects,
                ["--clip-id", "2", "--effect", "ColorAdjustment", "--template-clip-id", "2"],
            ),
            (
                "behavior",
                behaviors,
                ["--clip-id", "2", "--behavior", "fade", "--template-clip-id", "2"],
            ),
            (
                "transition",
                transitions,
                ["--right-id", "2", "--duration", "1", "--template-index", "0"],
            ),
            (
                "callout",
                annotations,
                ["--track", "0:0", "--new-clip-id", "3", "--template-clip-id", "2"],
            ),
        ):
            with self.subTest(kind=kind):
                donor = self.root / f"{kind}-donor.tscproj"
                donor.write_text(json.dumps(donor_document(kind)))
                output = self.root / f"{kind}.tscproj"
                template, _ = project.load(donor)
                diagnostics = io.StringIO()
                with (
                    contextlib.redirect_stdout(io.StringIO()),
                    contextlib.redirect_stderr(diagnostics),
                ):
                    code = helper.main(
                        [
                            "add",
                            str(base),
                            "--template-project",
                            str(donor),
                            "--output",
                            str(output),
                            *args,
                        ]
                    )
                self.assertEqual(code, 0, diagnostics.getvalue())
                candidate, _ = project.load(output)
                validation = project.validate(candidate, output.parent)
                self.assertTrue(validation["ok"], validation["errors"])
                tracks = project.scene_tracks(candidate)[0]
                donor_track = project.scene_tracks(template)[0][2]
                if kind == "callout":
                    self.assertEqual(tracks[0]["medias"], [dict(donor_track["medias"][0], id=3)])
                elif kind == "transition":
                    self.assertEqual(tracks[2]["transitions"], donor_track["transitions"])
                else:
                    self.assertEqual(
                        tracks[2]["medias"][0]["effects"], donor_track["medias"][0]["effects"]
                    )

    def test_donor_refuses_bad_arguments_before_native_work(self) -> None:
        output = self.root / "existing.cmproj"
        output.mkdir()
        with patch.object(native_lua, "session") as session:
            code, report = self.run_main("donor", "--output", str(output), "--effect", "Sepia")
            self.assertEqual(code, 1)
            self.assertIn("choose a new", report["error"])
            fresh = self.root / "fresh.cmproj"
            code, report = self.run_main("donor", "--output", str(fresh), "--effect", "")
            self.assertEqual(code, 1)
            self.assertIn("supply a native name", report["error"])
            for flags in (("--effect",), ("--animation", "missing"), ()):
                with (
                    self.subTest(flags=flags),
                    self.assertRaises(SystemExit) as raised,
                    contextlib.redirect_stderr(io.StringIO()),
                ):
                    native_lua.main(["donor", "--output", str(fresh), *flags])
                self.assertEqual(raised.exception.code, 2)
            session.assert_not_called()

    def test_cleared_media_donor_builds_the_transparent_rectangle_without_a_bundle_file(
        self,
    ) -> None:
        script = native_lua.donor_body("callout", native_lua.CLEARED_MEDIA, self.root)
        definition = json.dumps(native_lua.CLEARED_MEDIA_DEFINITION)
        self.assertIn(
            f"P:createCalloutFromJsonWithDuration({native_lua.lua_string(definition)}", script
        )
        # The native clear Callout: transparent solid Bold rectangle, no stroke or stroke colour.
        self.assertEqual(
            {
                k: v
                for k, v in native_lua.CLEARED_MEDIA_DEFINITION.items()
                if k not in ("width", "height")
            },
            {
                "kind": "remix",
                "shape": "shape-rectangle",
                "style": "bold",
                "fill-color": "00000000",
                "fill-style": "solid",
                "stroke-style": "solid",
                "stroke-width": 0.0,
            },
        )

    def test_donor_refuses_an_unknown_or_path_based_callout_name(self) -> None:
        for name in ("missing", "../custom"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "bundled callout"):
                native_lua.donor_body("callout", name, self.root)

    def place_clip(self, output: Path, *, kind="placeholder", track="2", at="3", duration="2"):
        return self.run_main(
            "place", str(self.project), "--kind", kind, "--track", track, "--at", at,
            "--duration", duration, "--output", str(output),
        )  # fmt: skip

    def test_place_reports_saved_entries_and_keeps_other_lane_clips(self) -> None:
        for kind, saved_type, properties in (
            (
                "placeholder",
                "PlaceholderMedia",
                {"attributes": {"ident": "", "width": 1920.0, "height": 1080.0}},
            ),
            ("group", "Group", {"tracks": [{"medias": []}]}),
        ):
            with self.subTest(kind=kind):
                doc = document([saved_media(4, 3 * TICKS, 2 * TICKS)], [])
                doc.update(width=1920, height=1080)
                self.project.write_text(json.dumps(doc))
                original = self.project.read_bytes()
                output = self.root / f"{kind}.tscproj"
                timing = {"start": 3 * TICKS, "duration": 2 * TICKS}

                def save(path, _body, should_save, _editor, _timeout):
                    self.assertTrue(should_save)
                    self.assertEqual(path.read_bytes(), original)
                    saved, _ = project.load(path)
                    other_lane, target_lane = project.scene_tracks(saved)[0]
                    other_lane["medias"][0]["id"] = 14
                    target_lane["medias"].append(
                        saved_media(
                            15, timing["start"], timing["duration"], _type=saved_type, **properties
                        )
                    )
                    path.write_text(json.dumps(saved))
                    return {"before": 0, "after": timing}, {"app": "Camtasia"}

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.place_clip(output, kind=kind)

                self.assertEqual(code, 0, report)
                size = {"width": 1920.0, "height": 1080.0} if kind == "placeholder" else {}
                self.assertEqual(report["savedEntry"], {"type": saved_type, **timing, **size})
                self.assertEqual(report["diffIgnoreIds"]["count"], 1)
                self.assertEqual(report["diffIgnoreIds"]["changes"][0]["change"], "added")
                self.assertFalse(report["renderVerified"])
                self.assertEqual(self.project.read_bytes(), original)

    def test_place_refuses_invalid_scope_collision_and_timing_before_native_work(self) -> None:
        doc = document([], [saved_media(4, 3 * TICKS, TICKS)])
        self.project.write_text(json.dumps(doc))
        output = self.root / "candidate.tscproj"
        with patch.object(native_lua, "session") as session:
            for options, diagnostic in (
                ({"track": "3"}, "existing 1-based"),
                ({}, "overlaps a clip"),
                ({"at": "-1"}, "nonnegative"),
                ({"at": "1/60"}, "--at must land on a whole project frame"),
                ({"duration": "1/60"}, "--duration must land on a whole project frame"),
                ({"duration": "0"}, "positive"),
            ):
                with self.subTest(options=options):
                    code, report = self.place_clip(output, **options)
                    self.assertEqual(code, 1)
                    self.assertIn(diagnostic, report["error"])
                    self.assertFalse(output.exists())
            scenes = doc["timeline"]["sceneTrack"]["scenes"]
            scenes.append(scenes[0])
            self.project.write_text(json.dumps(doc))
            code, report = self.place_clip(output)
            self.assertEqual(code, 1)
            self.assertIn("drops later scenes on save", report["error"])
            self.assertFalse(output.exists())
            session.assert_not_called()

    def test_place_cleans_preflight_failure_and_preserves_mismatched_save(self) -> None:
        output = self.root / "candidate.tscproj"
        with patch.object(
            native_lua, "session", side_effect=native_lua.PreflightError("editor is busy")
        ):
            code, report = self.place_clip(output, track="1")
        self.assertEqual(code, 1)
        self.assertIn("editor is busy", report["error"])
        self.assertFalse(output.exists())

        def save(path, _body, _should_save, _editor, _timeout):
            saved, _ = project.load(path)
            project.scene_tracks(saved)[0][0]["medias"].append(
                saved_media(15, 3 * TICKS, TICKS, _type="PlaceholderMedia")
            )
            path.write_text(json.dumps(saved))
            return {"before": 1, "after": {"start": 3 * TICKS, "duration": 2 * TICKS}}, {}

        with patch.object(native_lua, "session", side_effect=save):
            code, report = self.place_clip(output, track="1")
        self.assertEqual(code, 1)
        self.assertIn("Saved placement does not match", report["error"])
        self.assertTrue(output.is_file())

    def test_place_preserves_a_saved_placeholder_without_the_native_shape(self) -> None:
        native = {"ident": "", "width": 1920.0, "height": 1080.0}
        timing = {"start": 3 * TICKS, "duration": 2 * TICKS}
        cases = (
            ("zero width", {**native, "width": 0.0}, {}),
            ("not canvas sized", {**native, "width": 1.0, "height": 1.0}, {}),
            ("named ident", {**native, "ident": "x"}, {}),
            ("source backed", native, {"src": 1}),
            ("stretched", native, {"scalar": "1/2"}),
            ("trimmed", native, {"mediaStart": TICKS}),
        )
        for label, attributes, extra in cases:
            with self.subTest(label):
                doc = document([], [])
                doc.update(width=1920.0, height=1080.0)
                self.project.write_text(json.dumps(doc))
                output = self.root / f"{label}.tscproj"

                def save(
                    path, _body, _should_save, _editor, _timeout, attributes=attributes, extra=extra
                ):
                    saved, _ = project.load(path)
                    clip = saved_media(
                        15,
                        timing["start"],
                        timing["duration"],
                        _type="PlaceholderMedia",
                        attributes=attributes,
                    )
                    clip.update(extra)
                    project.scene_tracks(saved)[0][0]["medias"].append(clip)
                    path.write_text(json.dumps(saved))
                    return {"before": 0, "after": timing}, {}

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.place_clip(output, track="1")
                self.assertEqual(code, 1)
                expected = "dangling source" if "src" in extra else "native placeholder shape"
                self.assertIn(expected, report["error"])
                self.assertTrue(output.is_file())

    def staged_library_asset(self, stored: str | None = None) -> Path:
        asset = self.root / ('Media "é".asset' if stored else 'Callout "é".asset')
        asset.mkdir()
        source = donor_document("callout")
        source.pop("authoringClientName")
        source.update(clientName="Camtasia", ident="Staged", duration=0, sourceBin=[])
        if stored is not None:
            source["sourceBin"] = [{"id": 20, "src": stored}]
            project.scene_tracks(source)[0][0]["medias"] = [
                saved_media(21, 0, 2 * TICKS, _type="IMFile", src=20)
            ]
        path = asset / "Internal name.assetproj"
        path.write_text(json.dumps(source))
        return path

    def insert_library(self, asset: Path, output: Path, *, at: str = "1", track: str = "1"):
        return self.run_main(
            "library-insert", str(self.project), "--asset", str(asset), "--track", track,
            "--at", at, "--output", str(output),
        )  # fmt: skip

    def test_library_insert_reads_by_path_and_compares_saved_group(self) -> None:
        callout = self.staged_library_asset()
        picture = self.staged_library_asset("./media/images/../picture.png")
        (picture.parent / "media/images").mkdir(parents=True)
        (picture.parent / "media/picture.png").write_bytes(b"staged image")
        for case in ("callout", "copy", "reuse"):
            with self.subTest(case=case):
                bundle = self.root / f"{case}.cmproj"
                bundle.mkdir()
                self.project = bundle / "project.tscproj"
                first = saved_media(4, 0, TICKS)
                doc = document([first, saved_media(5, 3 * TICKS, TICKS)])
                doc.update(width=1920, height=1080)
                with_media = case != "callout"
                asset = picture if with_media else callout
                asset_bytes = asset.read_bytes()
                target_media = bundle / "media/picture.png"
                if case == "reuse":
                    first.update(_type="IMFile", src=20)
                    doc["sourceBin"] = [{"id": 20, "src": "./media/picture.png"}]
                    target_media.parent.mkdir()
                    target_media.write_bytes(b"staged image")
                    existing_inode = target_media.stat().st_ino
                self.project.write_text(json.dumps(doc))
                source_bytes = self.project.read_bytes()
                output = bundle / "candidate.tscproj"
                timing = {"start": TICKS, "duration": 2 * TICKS}

                def save(path, body, should_save, _editor, _timeout):
                    self.assertEqual(path.read_bytes(), source_bytes)
                    self.assertTrue(should_save)
                    self.assertIn("local track = P.tracks[1]", body)
                    self.assertIn(
                        f"P:createGroupFromAssetProj({native_lua.lua_string(str(asset))})", body
                    )
                    self.assertIn(f"track:addMediaAtTime({TICKS}, group)", body)
                    self.assertIn(f"timing(group).duration ~= {2 * TICKS}", body)
                    self.assertIn("local after = timing(group)", body)
                    saved, _ = project.load(path)
                    clips = project.scene_tracks(saved)[0][0]["medias"]
                    clips[0]["id"], clips[1]["id"] = 7, 8
                    staged, _ = project.load(asset)
                    if with_media:
                        self.assertEqual(target_media.read_bytes(), b"staged image")
                        saved["sourceBin"] = [{"id": 20, "src": "media/picture.png"}]
                    children = project.scene_tracks(staged)[0]
                    clips.insert(1, saved_media(9, _type="Group", tracks=children, **timing))
                    path.write_text(json.dumps(saved))
                    return {"before": 2, "after": timing}, {"app": "Camtasia"}

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.insert_library(
                        asset.parent if with_media else asset, output
                    )
                self.assertEqual(code, 0, report)
                self.assertEqual(
                    report["stagedFiles"], ["media/picture.png"] if case == "copy" else []
                )
                if case == "reuse":
                    self.assertEqual(target_media.stat().st_ino, existing_inode)
                self.assertEqual(report["result"]["after"], timing)
                self.assertEqual(
                    [
                        change["after"]["identity"]["duration"]
                        for change in report["diffIgnoreIds"]["changes"]
                        if change["change"] == "added"
                        and change["after"]["identity"]["_type"] == "Group"
                    ],
                    [str(2 * TICKS)],
                )
                self.assertTrue(report["validation"]["ok"])
                self.assertFalse(report["renderVerified"])
                self.assertEqual(self.project.read_bytes(), source_bytes)
                self.assertEqual(asset.read_bytes(), asset_bytes)

    def test_library_insert_refuses_media_conflicts_before_writing(self) -> None:
        asset = self.staged_library_asset("./first.png")
        (asset.parent / "first.png").write_bytes(b"first image")
        (asset.parent / "second.png").write_bytes(b"second image")
        staged, _ = project.load(asset)
        staged["sourceBin"].append({"id": 22, "src": "second.png"})
        asset.write_text(json.dumps(staged))
        output = self.root / "candidate.tscproj"
        target = self.root / "second.png"
        target.write_bytes(b"other picture")

        with patch.object(native_lua, "session") as native:
            code, report = self.insert_library(asset, output)
        self.assertEqual(code, 1, report)
        self.assertIn(f"Library media conflicts with {target}", report["error"])
        self.assertEqual(target.read_bytes(), b"other picture")
        self.assertFalse((self.root / "first.png").exists())
        self.assertFalse(output.exists())
        native.assert_not_called()

    def test_library_insert_cannot_fill_a_missing_target_source(self) -> None:
        asset = self.staged_library_asset("./green.png")
        (asset.parent / "green.png").write_bytes(b"unrelated asset image")
        doc = dict(
            document([saved_media(4, 0, TICKS, _type="IMFile", src=10)]),
            width=1920,
            height=1080,
            sourceBin=[{"id": 10, "src": "./green.png"}],
        )
        self.project.write_text(json.dumps(doc))
        original = self.project.read_bytes()
        output = self.root / "candidate.tscproj"
        target = self.root / "green.png"
        validate = project.validate

        def remove_after_validation(doc, root):
            result = validate(doc, root)
            target.unlink()
            return result

        for disappears in (False, True):
            with self.subTest(disappears=disappears):
                check = validate
                error = (
                    "run project.py validate and fix them first: /sourceBin/0/src: missing media"
                )
                if disappears:
                    target.write_bytes(b"original image")
                    check = remove_after_validation
                    error = "restore the target project's referenced media before inserting"
                with (
                    patch.object(project, "validate", side_effect=check),
                    patch.object(native_lua, "session") as native,
                ):
                    code, report = self.insert_library(asset, output)
                self.assertEqual(code, 1, report)
                self.assertIn(error, report["error"])
                self.assertFalse(target.exists())
                self.assertFalse(output.exists())
                self.assertEqual(self.project.read_bytes(), original)
                native.assert_not_called()

    def test_library_insert_refuses_an_asset_project_symlink_outside_staging(self) -> None:
        external = self.staged_library_asset("./picture.png")
        (external.parent / "picture.png").write_bytes(b"external image")
        staged = self.root / "Staged.asset"
        staged.mkdir()
        link = staged / external.name
        link.symlink_to(external)
        output = self.root / "candidate.tscproj"

        for selection in (staged, link):
            with (
                self.subTest(selection=selection),
                patch.object(project, "load", wraps=project.load) as load,
                patch.object(native_lua, "session") as native,
            ):
                code, report = self.insert_library(selection, output)
            self.assertEqual(code, 1, report)
            self.assertIn("project file inside the staged asset directory", report["error"])
            load.assert_called_once_with(self.project)
            native.assert_not_called()
            self.assertFalse(output.exists())
            self.assertFalse((self.root / "picture.png").exists())

    def test_library_insert_refuses_media_destination_outside_bundle(self) -> None:
        bundle = self.root / "Target.cmproj"
        bundle.mkdir()
        self.project = self.project.rename(bundle / "project.tscproj")
        output = bundle / "candidate.tscproj"
        asset = self.staged_library_asset("./media/picture.png")
        source = asset.parent / "media/picture.png"
        source.parent.mkdir()
        source.write_bytes(b"staged image")
        (bundle / "media").symlink_to(self.root, target_is_directory=True)

        with patch.object(native_lua, "session") as native:
            code, report = self.insert_library(asset, output)
        self.assertEqual(code, 1, report)
        self.assertIn("media path inside the target bundle", report["error"])
        self.assertFalse((self.root / "picture.png").exists())
        self.assertFalse(output.exists())
        native.assert_not_called()

    def test_library_insert_keeps_media_with_candidate_after_session_failure(self) -> None:
        asset = self.staged_library_asset("./new/picture.png")
        media = asset.parent / "new/picture.png"
        media.parent.mkdir()
        media.write_bytes(b"staged image")
        (asset.parent / "reused.png").write_bytes(b"existing")
        reused = self.root / "reused.png"
        reused.write_bytes(b"existing")
        staged, _ = project.load(asset)
        staged["sourceBin"].append({"id": 22, "src": "reused.png"})
        asset.write_text(json.dumps(staged))
        target_media = self.root / "new/picture.png"

        for error in (native_lua.PreflightError("Editor unavailable"), ValueError("Save failed")):
            with self.subTest(error=error):
                output = self.root / f"candidate-{type(error).__name__}.tscproj"

                def fail(*_):
                    self.assertEqual(target_media.read_bytes(), b"staged image")
                    raise error

                with patch.object(native_lua, "session", side_effect=fail):
                    code, report = self.insert_library(asset, output)
                self.assertEqual(code, 1, report)
                self.assertIn(str(error), report["error"])
                if isinstance(error, native_lua.PreflightError):
                    self.assertIn("Removed staged files: new/picture.png", report["error"])
                    self.assertFalse(target_media.parent.exists())
                    self.assertFalse(output.exists())
                else:
                    self.assertEqual(target_media.read_bytes(), b"staged image")
                    self.assertTrue(output.exists())
                self.assertEqual(reused.read_bytes(), b"existing")

    def test_library_insert_removes_only_its_own_autosave_snapshots(self) -> None:
        asset = self.staged_library_asset("./picture.png")
        (asset.parent / "picture.png").write_bytes(b"staged image")
        autosaves = self.root / "AutoSave"
        autosaves.mkdir()
        timing = {"start": TICKS, "duration": 2 * TICKS}
        (self.root / "existing.png").write_bytes(b"existing image")
        sources = [{"id": 20, "src": "picture.png"}, {"id": 30, "src": "existing.png"}]
        uuid = "01234567-89AB-CDEF-0123-456789ABCDEF"
        owned = f"{uuid}-7-0001.tscproj"
        other_sources = f"{uuid}-7-0002.tscproj"
        other_pid = f"{uuid}-70-0003.tscproj"
        bad_name = f"{uuid}-8-7-0004.tscproj"
        bad_json = f"{uuid}-70-0005.tscproj"
        preexisting = f"{uuid}-7-0000.tscproj"

        def snapshot(name: str, source_bin: object) -> None:
            (autosaves / name).write_text(json.dumps(dict(document([]), sourceBin=source_bin)))

        def fake_save(path, body, should_save, _editor, _timeout):
            saved, _ = project.load(path)
            saved["sourceBin"] = sources
            staged, _ = project.load(asset)
            children = project.scene_tracks(staged)[0]
            project.scene_tracks(saved)[0][0]["medias"].append(
                saved_media(9, _type="Group", tracks=children, **timing)
            )
            path.write_text(json.dumps(saved))
            snapshot_rows = [row | {"src": "../" + str(row["src"])} for row in sources]
            snapshot(owned, snapshot_rows[::-1])
            snapshot(other_sources, [{"id": 20, "src": "../other.png"}])
            snapshot(other_pid, snapshot_rows)
            snapshot(bad_name, snapshot_rows)
            (autosaves / bad_json).write_text("{not json")
            return {"before": 1, "after": timing}, {"app": "Camtasia", "pid": 7}

        snapshot(preexisting, sources)
        expected_retained = sorted([other_sources, other_pid, bad_name, bad_json])

        output = self.root / "candidate.tscproj"
        empty_calls: list[str] = []

        def record(action: str, *_: object) -> bool:
            empty_calls.append(action)
            return True

        with (
            patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
            patch.object(native_lua, "applescript", side_effect=record),
            patch.object(native_lua, "session", side_effect=fake_save),
        ):
            code, report = self.insert_library(asset.parent, output)
        self.assertEqual(code, 0, report)
        self.assertEqual(empty_calls, ["empty"])
        self.assertEqual(report["autosaveRemoved"], [owned])
        self.assertEqual(report["autosaveRetained"], expected_retained)
        self.assertEqual(
            {entry.name for entry in autosaves.iterdir()},
            {preexisting, *expected_retained},
        )

    def test_library_insert_of_a_source_free_asset_cleans_a_media_project(self) -> None:
        asset = self.staged_library_asset()
        autosaves = self.root / "AutoSave"
        autosaves.mkdir()
        (self.root / "existing.png").write_bytes(b"existing image")
        sources = [{"id": 30, "src": "existing.png"}]
        doc = document([saved_media(4, 0, TICKS)]) | {"sourceBin": sources}
        self.project.write_text(json.dumps(doc))
        timing = {"start": TICKS, "duration": 2 * TICKS}
        owned = "01234567-89AB-CDEF-0123-456789ABCDEF-7-0001.tscproj"

        def fake_save(path, *_):
            saved, _ = project.load(path)
            staged, _ = project.load(asset)
            children = project.scene_tracks(staged)[0]
            project.scene_tracks(saved)[0][0]["medias"].append(
                saved_media(9, _type="Group", tracks=children, **timing)
            )
            path.write_text(json.dumps(saved))
            snapshot = dict(document([]), sourceBin=[{"id": 30, "src": "../existing.png"}])
            (autosaves / owned).write_text(json.dumps(snapshot))
            return {"before": 1, "after": timing}, {"app": "Camtasia", "pid": 7}

        with (
            patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
            patch.object(native_lua, "applescript", return_value=True),
            patch.object(native_lua, "session", side_effect=fake_save),
        ):
            code, report = self.insert_library(asset, self.root / "candidate.tscproj")
        self.assertEqual(code, 0, report)
        self.assertEqual(report["autosaveRemoved"], [owned])
        self.assertEqual(list(autosaves.iterdir()), [])

    def test_library_insert_reports_autosave_cleanup_failures_and_keeps_candidate(self) -> None:
        asset = self.staged_library_asset("./picture.png")
        (asset.parent / "picture.png").write_bytes(b"staged image")
        timing = {"start": TICKS, "duration": 2 * TICKS}
        iterdir = Path.iterdir
        unlink = Path.unlink
        names = [
            "01234567-89AB-CDEF-0123-456789ABCDEF-7-0001.tscproj",
            "01234567-89AB-CDEF-0123-456789ABCDEF-7-0002.tscproj",
        ]

        malformed = {
            "Expecting property name enclosed in double quotes": "{not json",
            "expected a sourceBin array": json.dumps(dict(document([]), sourceBin=None)),
            "expected a nonempty sourceBin entry src": json.dumps(
                dict(document([]), sourceBin=["invalid row"])
            ),
        }
        for failure in (
            "Other documents are open",
            "Directory unreadable",
            "Unlink refused",
            *malformed,
        ):
            with self.subTest(failure=failure):
                autosaves = self.root / failure
                autosaves.mkdir()
                output = autosaves.parent / f"{failure}.tscproj"

                def fake_save(path, body, should_save, _editor, _timeout):
                    saved, _ = project.load(path)
                    saved["sourceBin"] = [{"id": 20, "src": "picture.png"}]
                    staged, _ = project.load(asset)
                    group = saved_media(
                        9, _type="Group", tracks=project.scene_tracks(staged)[0], **timing
                    )
                    project.scene_tracks(saved)[0][0]["medias"].append(group)
                    path.write_text(json.dumps(saved))
                    snapshot = saved | {"sourceBin": [{"id": 20, "src": "../picture.png"}]}
                    for name in names:
                        (autosaves / name).write_text(json.dumps(snapshot))
                    if failure in malformed:
                        (autosaves / names[1]).write_text(malformed[failure])
                    return {"before": 1, "after": timing}, {"app": "Camtasia", "pid": 7}

                def list_directory(path):
                    if path == autosaves and output.exists() and failure == "Directory unreadable":
                        raise PermissionError(failure)
                    return iterdir(path)

                def unlink_snapshot(path, *args, **kwargs):
                    if path == autosaves / names[0] and failure == "Unlink refused":
                        raise PermissionError(failure)
                    return unlink(path, *args, **kwargs)

                with (
                    patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
                    patch.object(native_lua, "session", side_effect=fake_save),
                    patch.object(
                        native_lua,
                        "applescript",
                        return_value=True,
                        side_effect=(
                            ValueError(failure) if failure == "Other documents are open" else None
                        ),
                    ),
                    patch.object(Path, "iterdir", list_directory),
                    patch.object(Path, "unlink", unlink_snapshot),
                ):
                    code, report = self.insert_library(asset, output)
                self.assertEqual(code, 1, report)
                self.assertIs(report["ok"], False)
                self.assertEqual(report["candidate"], str(output))
                self.assertEqual(report["autosaveRemoved"], [])
                self.assertIn(failure, report["error"])
                self.assertEqual(report["autosaveError"], report["error"])
                self.assertIn(str(output), report["error"])
                self.assertTrue(output.exists())
                self.assertTrue((self.root / "picture.png").exists())
                if failure in malformed:
                    snapshot = autosaves / names[1]
                    self.assertIn(f"Cannot verify ownership of {snapshot}", report["error"])
                    self.assertEqual(snapshot.read_text(), malformed[failure])
                if failure == "Directory unreadable":
                    self.assertEqual(report["autosaveRetained"], [])
                    self.assertIn(str(autosaves), report["error"])
                else:
                    self.assertEqual(report["autosaveRetained"], names)
                    for name in names:
                        self.assertIn(str(autosaves / name), report["error"])
                self.assertEqual(sorted(entry.name for entry in autosaves.iterdir()), names)

    def test_library_insert_keeps_autosave_snapshots_after_a_failed_session(self) -> None:
        asset = self.staged_library_asset("./picture.png")
        (asset.parent / "picture.png").write_bytes(b"staged image")
        autosaves = self.root / "AutoSave"
        autosaves.mkdir()
        snapshot = autosaves / "01234567-89AB-CDEF-0123-456789ABCDEF-7-0001.tscproj"

        def fail(*_):
            snapshot.write_text(json.dumps(dict(document([]), sourceBin=[{"src": "picture.png"}])))
            raise ValueError("Save failed")

        with (
            patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
            patch.object(native_lua, "applescript") as applescript,
            patch.object(native_lua, "session", side_effect=fail),
        ):
            code, report = self.insert_library(asset.parent, self.root / "candidate.tscproj")
        self.assertEqual(code, 1, report)
        self.assertIn("Save failed", report["error"])
        applescript.assert_not_called()
        self.assertTrue(snapshot.exists())

    def test_library_insert_removes_a_partial_copy(self) -> None:
        asset = self.staged_library_asset("./picture.png")
        (asset.parent / "picture.png").write_bytes(b"staged image")
        output = self.root / "candidate.tscproj"

        def fail(_source, destination):
            destination.write(b"partial")
            raise OSError("Copy interrupted")

        with (
            patch.object(native_lua.shutil, "copyfileobj", side_effect=fail),
            patch.object(native_lua, "session") as native,
        ):
            code, report = self.insert_library(asset, output)
        self.assertEqual(code, 1, report)
        self.assertIn("Copy interrupted", report["error"])
        self.assertIn("Removed staged files: picture.png", report["error"])
        self.assertFalse((self.root / "picture.png").exists())
        self.assertFalse(output.exists())
        native.assert_not_called()

    def test_library_insert_refuses_bad_inputs_before_native_work(self) -> None:
        asset = self.staged_library_asset()
        output = self.root / "candidate.tscproj"
        old_scene = document([media(4, 0, TICKS), media(5, 3 * TICKS, TICKS)])
        staged, _ = project.load(asset)
        for case, given, at, lane, error in (
            ("missing", self.root / "missing.assetproj", "1", "1", "existing staged"),
            ("ambiguous", asset.parent, "1", "1", "one internal"),
            ("off-frame", asset, "1.01", "1", "whole project frame"),
            ("overlap left", asset, "0", "1", "overlaps"),
            ("overlap right", asset, "2", "1", "overlaps"),
            ("bad lane", asset, "1", "2", "existing 1-based"),
            ("no scene", asset, "1", "1", "no scene-0"),
            ("multi scene", asset, "1", "1", "single-scene"),
            ("no asset scene", asset, "1", "1", "with one scene"),
            ("missing source", asset, "1", "1", "inside the staged asset directory"),
            ("external source", asset, "1", "1", "inside the staged asset directory"),
        ):
            with self.subTest(case=case), patch.object(native_lua, "session") as native:
                doc = json.loads(json.dumps(old_scene))
                scenes = doc["timeline"]["sceneTrack"]["scenes"]
                specimen = json.loads(json.dumps(staged))
                if case == "ambiguous":
                    (asset.parent / "Another.assetproj").write_bytes(asset.read_bytes())
                if case == "no scene":
                    scenes.clear()
                if case == "multi scene":
                    scenes.append(scenes[0])
                if case == "no asset scene":
                    specimen["timeline"]["sceneTrack"]["scenes"].clear()
                if case == "missing source":
                    specimen["sourceBin"] = [{"id": 20, "src": "./missing.png"}]
                if case == "external source":
                    specimen["sourceBin"] = [{"id": 20, "src": "../talk.tscproj"}]
                self.project.write_text(json.dumps(doc))
                asset.write_text(json.dumps(specimen))
                code, report = self.insert_library(given, output, at=at, track=lane)
                self.assertEqual(code, 1, report)
                self.assertIn(error, report["error"])
                self.assertFalse(output.exists())
                native.assert_not_called()

    def test_library_insert_refuses_saved_group_timing_mismatch(self) -> None:
        asset = self.staged_library_asset("./picture.png")
        (asset.parent / "picture.png").write_bytes(b"staged image")
        output = self.root / "candidate.tscproj"

        def save(path, *_):
            doc = dict(
                document(
                    [
                        saved_media(4, 0, TICKS),
                        saved_media(
                            5,
                            2 * TICKS,
                            2 * TICKS,
                            _type="Group",
                            tracks=[
                                {"medias": [saved_media(21, 0, 2 * TICKS, _type="IMFile", src=20)]}
                            ],
                        ),
                    ]
                ),
                width=1920,
                height=1080,
                sourceBin=[{"id": 20, "src": "picture.png"}],
            )
            path.write_text(json.dumps(doc))
            return {"before": 1, "after": {"start": TICKS, "duration": 2 * TICKS}}, {}

        with patch.object(native_lua, "session", side_effect=save):
            code, report = self.insert_library(asset, output)
        self.assertEqual(code, 1, report)
        self.assertIn("saved Library Group timing does not match", report["error"])
        saved, _ = project.load(output)
        self.assertTrue(project.validate(saved, output.parent)["ok"])
        self.assertEqual((self.root / "picture.png").read_bytes(), b"staged image")

    def test_readback_fails_on_a_mismatch(self) -> None:
        with patch.object(native_lua, "session", return_value=([], {"app": "x"})):
            code, report = self.run_main("readback", str(self.project))
        self.assertEqual(code, 1)
        self.assertEqual(report["owner"], native_lua.OWNER)
        self.assertTrue(report["mismatches"])

    def test_construct_keeps_candidates_after_native_execution(self) -> None:
        candidate = self.root / "candidate.tscproj"

        def saved(path, *_):
            self.assertEqual(path.read_bytes(), self.project.read_bytes())
            return {"before": 0, "after": 1}, {"app": "x"}

        valid = patch.object(native_lua.project, "validate", return_value={"ok": True})
        with valid, patch.object(native_lua, "session", side_effect=saved):
            code, report = self.run_main(
                "construct", str(self.project), "--clip-id", "4", "--behavior", "fade",
                "--output", str(candidate),
            )  # fmt: skip
        self.assertEqual((code, report["result"]["after"]), (0, 1))
        self.assertFalse(report["renderVerified"])
        failing = self.root / "failing.tscproj"
        with patch.object(native_lua, "session", side_effect=ValueError("Lua failed")):
            code, report = self.run_main(
                "construct", str(self.project), "--clip-id", "4", "--effect", "Glow",
                "--output", str(failing),
            )  # fmt: skip
        self.assertEqual(code, 1)
        self.assertEqual(failing.read_bytes(), self.project.read_bytes())
        invalid = self.root / "invalid.tscproj"
        rejected = patch.object(
            native_lua.project,
            "validate",
            side_effect=[{"ok": True}, {"ok": False, "errors": ["broken"]}],
        )
        with rejected, patch.object(native_lua, "session", side_effect=saved):
            code, report = self.run_main(
                "construct", str(self.project), "--clip-id", "4", "--effect", "Glow",
                "--output", str(invalid),
            )  # fmt: skip
        self.assertEqual(code, 1)
        self.assertIn("fails validation: broken", report["error"])
        self.assertEqual(invalid.read_bytes(), self.project.read_bytes())

    def test_unreadable_native_save_retains_candidate_with_recovery(self) -> None:
        candidate = self.root / "unreadable.tscproj"

        def corrupt(path, *_):
            path.write_text("{not json")
            return {"before": 0, "after": 1}, {"app": "x"}

        with patch.object(native_lua, "session", side_effect=corrupt):
            code, report = self.run_main(
                "construct", str(self.project), "--clip-id", "4", "--effect", "Glow",
                "--output", str(candidate),
            )  # fmt: skip
        self.assertEqual(code, 1)
        self.assertTrue(candidate.exists())
        for text in (
            f"Preserve {candidate}",
            "Do not retry or write again from unknown state",
            "'Serialized native work and stability' section of references/native-verification.md",
        ):
            self.assertIn(text, report["error"])

    def test_candidates_must_be_new_files_beside_the_project(self) -> None:
        (self.root / "taken.tscproj").write_text("{}")
        elsewhere = self.root / "sub"
        elsewhere.mkdir()
        for output in (self.root / "taken.tscproj", elsewhere / "c.tscproj"):
            with self.subTest(output=output), self.assertRaises((ValueError, FileExistsError)):
                native_lua.new_candidate(self.project, output)

    def test_cut_reports_native_timing_and_the_saved_id_independent_diff(self) -> None:
        output = self.root / "split.tscproj"
        half = TICKS // 2
        result = {
            "before": {"start": 0, "duration": TICKS},
            "after": [{"start": 0, "duration": half}, {"start": half, "duration": half}],
        }

        def saved(path, _body, save, *_):
            self.assertTrue(save)
            path.write_text(json.dumps(document([media(1, 0, half), media(2, half, half)])))
            return result, {"app": "x"}

        with (
            patch.object(native_lua, "session", side_effect=saved),
            patch.object(native_lua.project, "validate", return_value={"ok": True}),
        ):
            code, report = self.run_main(
                "split", str(self.project), "--clip-id", "4", "--at", "1/2", "--output", str(output)
            )
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], result)
        summary = report["diffIgnoreIds"]
        self.assertEqual(summary["count"], 3)
        self.assertEqual([c["change"] for c in summary["changes"]], ["removed", "added", "added"])
        self.assertEqual(json.loads(self.project.read_bytes()), self.doc)

    def test_empty_trim_refuses_before_creating_or_opening_the_candidate(self) -> None:
        output = self.root / "trim.tscproj"
        with patch.object(native_lua, "session") as session:
            code, report = self.run_main(
                "trim", str(self.project), "--clip-id", "4", "--output", str(output)
            )
        self.assertEqual(code, 1)
        self.assertIn("remove some time", report["error"])
        self.assertFalse(output.exists())
        session.assert_not_called()

    def test_ripple_cli_reports_timing_and_saved_diff(self) -> None:
        self.project.write_text(json.dumps(document([media(4, TICKS, TICKS)])))
        output = self.root / "ripple.tscproj"
        result = {
            "before": [{"lane": 1, "position": 1, "start": TICKS, "duration": TICKS}],
            "after": [{"lane": 1, "position": 1, "start": 0, "duration": TICKS}],
        }

        def save(candidate, body, should_save, *_):
            self.assertTrue(should_save)
            self.assertIn(f"track:rippleDeleteAndStitch(0, {TICKS})", body)
            candidate.write_text(json.dumps(document([media(20, 0, TICKS)])))
            return result, {"app": "x"}

        with (
            patch.object(native_lua, "session", side_effect=save),
            patch.object(native_lua.project, "validate", return_value={"ok": True}),
        ):
            code, report = self.run_main(
                "ripple",
                str(self.project),
                "--start",
                "0",
                "--duration",
                "1",
                "--track",
                "1",
                "--stitch",
                "--output",
                str(output),
            )
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], result)
        self.assertEqual(report["diffIgnoreIds"]["count"], 2)
        self.assertEqual(json.loads(self.project.read_bytes()), document([media(4, TICKS, TICKS)]))

    def test_ripple_refuses_multiple_scenes_before_creating_or_opening_candidate(self) -> None:
        second_scene = document([media(5, 0, TICKS)])["timeline"]["sceneTrack"]["scenes"][0]
        self.doc["timeline"]["sceneTrack"]["scenes"].append(second_scene)
        self.project.write_text(json.dumps(self.doc))
        output = self.root / "ripple.tscproj"
        for scope in ((), ("--track", "1")):
            with self.subTest(scope=scope), patch.object(native_lua, "session") as session:
                code, report = self.run_main(
                    "ripple",
                    str(self.project),
                    "--start",
                    "0",
                    "--duration",
                    "1",
                    "--output",
                    str(output),
                    *scope,
                )
                self.assertEqual(code, 1)
                self.assertIn("drops later scenes on save", report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

    def test_ripple_refuses_edges_inside_containers_before_creating_or_opening_candidate(
        self,
    ) -> None:
        output = self.root / "ripple.tscproj"
        for kind in ("Group", "StitchedMedia"):
            self.project.write_text(
                json.dumps(document([saved_media(4, TICKS, 2 * TICKS, _type=kind, tracks=[])]))
            )
            for start, duration in (("2", "1"), ("0", "2")):
                for scope in ((), ("--track", "1")):
                    with (
                        self.subTest(kind=kind, start=start, duration=duration, scope=scope),
                        patch.object(native_lua, "session") as session,
                    ):
                        code, report = self.run_main(
                            "ripple",
                            str(self.project),
                            "--start",
                            start,
                            "--duration",
                            duration,
                            "--output",
                            str(output),
                            *scope,
                        )
                        self.assertEqual(code, 1)
                        self.assertIn(f"edge falls inside {kind} clip 4", report["error"])
                        self.assertFalse(output.exists())
                        session.assert_not_called()

    def test_audio_range_refuses_before_creating_or_opening_candidate(self) -> None:
        audio = saved_media(4, TICKS, TICKS, _type="AMFile", src=1)
        group = saved_media(7, TICKS, TICKS, _type="Group", tracks=[{"medias": [audio]}])
        stitch = saved_media(7, TICKS, TICKS, _type="StitchedMedia", medias=[audio])
        (self.root / "take.mov").touch()
        output = self.root / "audio.tscproj"
        for clips, overrides, error in (
            ([audio], {"track": "0"}, "existing scene-0 lane"),
            ([audio], {"track": "2"}, "existing scene-0 lane"),
            ([audio], {"start": "bad"}, "rational"),
            ([audio], {"start": "-1"}, "--start"),
            ([audio], {"start": f"1/{2 * TICKS}"}, "--start"),
            ([audio], {"duration": "-1"}, "--duration"),
            ([audio], {"duration": f"1/{2 * TICKS}"}, "--duration"),
            ([audio], {"duration": "0"}, "positive --duration"),
            ([audio], {"ramp": "-1"}, "--ramp"),
            ([audio], {"ramp": f"1/{2 * TICKS}"}, "--ramp"),
            ([audio], {"ramp": "0"}, "positive --ramp"),
            ([audio], {"duration": "3/4"}, "continuous top-level audio"),
            ([audio], {"start": "5/4", "duration": "3/4"}, "continuous top-level audio"),
            (
                [audio, saved_media(6, 2 * TICKS + 1, TICKS, _type="AMFile", src=1)],
                {"start": "5/4", "duration": "3/4"},
                "continuous top-level audio",
            ),
            ([audio], {"mode": "volume"}, "pass --volume"),
            ([audio], {"mode": "volume", "volume": "nan"}, "invalid rational"),
            ([audio], {"mode": "volume", "volume": "-0.1"}, "between 0 and 1"),
            ([audio], {"mode": "volume", "volume": "1.1"}, "between 0 and 1"),
            ([audio], {"mode": "volume", "volume": "1.0000000000000000001"}, "between 0 and 1"),
            (
                [audio],
                {"mode": "volume", "volume": "1e-400", "start": "5/4", "duration": "1/2"},
                "--volume operands exceed Lua's numeric range",
            ),
            ([audio], {"volume": "0.4"}, "requires --mode volume"),
            ([audio], {"start": "0.5"}, "fully covered"),
            ([audio], {"duration": "1.5"}, "fully covered"),
            (
                [audio, saved_media(6, 3 * TICKS, TICKS, _type="AMFile", src=1)],
                {"duration": "3"},
                "fully covered",
            ),
            ([audio], {"start": "2"}, "range over top-level audio"),
            ([], {}, "range over top-level audio"),
            ([saved_media(7, TICKS, TICKS)], {}, "range over top-level audio"),
            ([group], {"start": "1.5"}, "edge falls inside Group clip 7"),
            ([group], {"duration": "0.5"}, "edge falls inside Group clip 7"),
            ([stitch], {"start": "1.5"}, "edge falls inside StitchedMedia clip 7"),
            ([stitch], {"duration": "0.5"}, "edge falls inside StitchedMedia clip 7"),
            ([group], {}, "range over top-level audio"),
            ([stitch], {}, "range over top-level audio"),
        ):
            with self.subTest(clips=clips, overrides=overrides):
                doc = dict(document(clips), sourceBin=[{"id": 1, "src": "take.mov"}])
                self.project.write_text(json.dumps(doc))
                options = {
                    "track": "1", "start": "1", "duration": "1", "mode": "silence", "ramp": "1/4"
                }  # fmt: skip
                options.update(overrides)
                argv = [part for key, value in options.items() for part in (f"--{key}", value)]
                with patch.object(native_lua, "session") as session:
                    code, report = self.run_main(
                        "audio-range", str(self.project), "--output", str(output), *argv
                    )
                self.assertEqual(code, 1)
                self.assertIn(error, report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

    def test_audio_range_requires_ramp_before_creating_or_opening_candidate(self) -> None:
        output = self.root / "audio.tscproj"
        stderr = io.StringIO()
        with (
            patch.object(native_lua, "session") as session,
            contextlib.redirect_stderr(stderr),
            self.assertRaises(SystemExit) as raised,
        ):
            native_lua.main([
                "audio-range", str(self.project), "--track", "1", "--start", "1",
                "--duration", "1", "--mode", "silence", "--output", str(output),
            ])  # fmt: skip
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("required: --ramp", stderr.getvalue())
        self.assertFalse(output.exists())
        session.assert_not_called()

    def test_audio_range_refuses_multiple_scenes_before_creating_or_opening_candidate(self) -> None:
        doc = document([media(4, TICKS, TICKS, _type="AMFile")])
        later = document([media(5, 0, TICKS)])["timeline"]["sceneTrack"]["scenes"][0]
        doc["timeline"]["sceneTrack"]["scenes"].append(later)
        self.project.write_text(json.dumps(doc))
        output = self.root / "audio.tscproj"
        with patch.object(native_lua, "session") as session:
            code, report = self.run_main(
                "audio-range",
                str(self.project),
                "--track",
                "1",
                "--start",
                "1",
                "--duration",
                "1",
                "--ramp",
                "1/4",
                "--mode",
                "silence",
                "--output",
                str(output),
            )
        self.assertEqual(code, 1)
        self.assertIn("drops later scenes on save", report["error"])
        self.assertFalse(output.exists())
        session.assert_not_called()

    def test_audio_range_binds_and_reports_clips_with_ramps_only(self) -> None:
        output = self.root / "audio.tscproj"
        linked = media(
            4,
            TICKS,
            TICKS,
            _type="UnifiedMedia",
            video=media(5, 0, TICKS, _type="VMFile", src=1),
            audio=media(6, 0, TICKS, _type="AMFile", src=1),
        )
        leading = media(7, 0, TICKS, _type="AMFile", src=1)
        trailing = media(8, 2 * TICKS, TICKS, _type="AMFile", src=1)
        witness = media(9, 0, TICKS, _type="AMFile", src=1)
        doc = document([leading, linked, trailing], [witness])
        doc["sourceBin"] = [{"id": 1, "src": "take.mov"}]
        self.project.write_text(json.dumps(doc))
        frames = [
            [{"time": TICKS // 2, "value": 1, "interp": {}}],
            [{"time": 0, "value": 0}],
            [{"time": 0, "value": 0}, {"time": TICKS // 2, "value": 1}],
        ]
        timing = [{"start": start, "duration": TICKS} for start in (0, TICKS, 2 * TICKS)]
        result = {"before": timing, "after": timing}

        def with_keyframes(clip, keyframes):
            return dict(clip, parameters={"volume": {"keyframes": keyframes}})

        def saved(path, body, save, *_):
            interval = f"Camtasia.TimeRange({TICKS}, {TICKS})"
            self.assertIn(f"silenceRange({interval}, {TICKS // 2})", body)
            for position, row in enumerate(timing, start=1):
                self.assertIn(f"timing(clip(1, {position}, {row['start']}, {TICKS}))", body)
            self.assertIn("before = before, after = timings()", body)
            self.assertTrue(save)
            changed = dict(
                linked, id=1, audio=with_keyframes(dict(linked["audio"], id=3), frames[1])
            )
            candidate = document(
                [with_keyframes(leading, frames[0]), changed, with_keyframes(trailing, frames[2])],
                [witness],
            )
            candidate["sourceBin"] = doc["sourceBin"]
            path.write_text(json.dumps(candidate))
            return result, {"app": "x"}

        with (
            patch.object(native_lua, "session", side_effect=saved),
            patch.object(native_lua.project, "validate", return_value={"ok": True}),
        ):
            code, report = self.run_main(
                "audio-range",
                str(self.project),
                "--track",
                "1",
                "--start",
                "1",
                "--duration",
                "1",
                "--ramp",
                "1/2",
                "--mode",
                "silence",
                "--output",
                str(output),
            )
        self.assertEqual(code, 0)
        self.assertEqual(report["result"], result)
        self.assertEqual(report["diffIgnoreIds"], {"count": 0, "changes": [], "truncated": False})
        self.assertEqual(
            report["volumeKeyframes"],
            [
                {
                    "lane": 1,
                    "position": position,
                    "clipId": clip_id,
                    "keyframes": [
                        {"time": frame["time"], "value": frame["value"]} for frame in clip_frames
                    ],
                }
                for position, (clip_id, clip_frames) in enumerate(zip((7, 1, 8), frames), start=1)
            ],
        )
        self.assertEqual(json.loads(self.project.read_bytes()), doc)

    def test_cut_reports_diff_errors_and_keeps_the_saved_candidate(self) -> None:
        for exception in (ValueError, KeyError, TypeError):
            output = self.root / f"{exception.__name__}.tscproj"
            error = exception("invalid clip timing")
            with (
                self.subTest(exception=exception),
                patch.object(native_lua, "session", return_value=({}, {"app": "x"})),
                patch.object(native_lua.project, "validate", return_value={"ok": True}),
                patch.object(native_lua.project, "clip_differences", side_effect=error),
            ):
                code, report = self.run_main(
                    "split",
                    str(self.project),
                    "--clip-id",
                    "4",
                    "--at",
                    "1/2",
                    "--output",
                    str(output),
                )
                self.assertEqual(code, 0)
                self.assertEqual(report["candidate"], str(output))
                self.assertEqual(report["diffIgnoreIds"], {"error": str(error)})
                self.assertTrue(output.is_file())

    def test_hold_saves_an_overlay_and_preserves_the_linked_clip(self) -> None:
        doc, linked, _, _ = self.audio_split_fixture()
        # The hold touches the next clip but does not overlap it.
        witness = native_lua.top_clips(doc)[1]["media"]
        witness["start"] = 3 * TICKS
        start, duration = 3 * TICKS // 2, 3 * TICKS // 2
        hold = saved_media(40, start, duration, _type="IMFile", src=7)
        output = self.root / "hold.tscproj"

        def save(path, body, saving, *_):
            self.assertTrue(saving)
            self.assertIn(f"m:createExtendedFrame({TICKS // 2}, {duration})", body)
            self.assertIn(f"track:addMediaAtTime({start}, held)", body)
            self.assertIn(f"mediaStart = {native_lua.lua_string(source_time)}}})", body)
            candidate = dict(doc, timeline=document([linked], [hold, witness])["timeline"])
            path.write_text(json.dumps(candidate))
            return dict(start=start, duration=duration, mediaStart=source_time), {"app": "x"}

        for scalar, in_point, source_time, held_time, expected_code in (
            (1, TICKS // 2, str(TICKS), TICKS, 0),
            (1, TICKS // 2, str(TICKS), 0, 1),
            (1, "2116800001/6", "4233600001/6", "8467200002/12", 0),
            (1, "2116800001/6", "4233600001/6", 4233600001 / 6, 1),
            ("1/2", TICKS // 2, str(3 * TICKS // 2), 3 * TICKS // 2, 0),
            (2, TICKS // 2, str(3 * TICKS // 4), 3 * TICKS // 4, 0),
            (2, TICKS // 2, str(3 * TICKS // 4), TICKS, 1),
        ):
            with self.subTest(scalar=scalar, held_time=held_time):
                linked.update(scalar=scalar, mediaStart=in_point)
                self.project.write_text(json.dumps(doc))
                hold["mediaStart"] = held_time
                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.run_main(
                        "hold", str(self.project), "--track", "1", "--at", "1.5",
                        "--duration", "1.5", "--hold-track", "2", "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, expected_code, report)
                if code:
                    self.assertIn("saved hold does not match", report["error"])
                    self.assertTrue(output.is_file())
                else:
                    self.assertEqual(
                        report["savedHold"],
                        dict(type="IMFile", start=start, duration=duration, mediaStart=held_time),
                    )
                    self.assertEqual(
                        report["result"]["mediaStart"],
                        held_time if isinstance(held_time, int) else source_time,
                    )
                    self.assertEqual(
                        native_lua.lanes(json.loads(output.read_bytes())),
                        native_lua.lanes(document([linked], [hold, witness])),
                    )
                self.assertEqual(json.loads(self.project.read_bytes()), doc)
                output.unlink()

    def test_hold_freezes_a_screen_recording_as_a_screen_image(self) -> None:
        doc, _, _, _ = self.audio_split_fixture()
        recording = saved_media(10, TICKS, 2 * TICKS, _type="ScreenVMFile", src=7)
        project.scene_tracks(doc)[0][0]["medias"] = [recording]
        witness = native_lua.top_clips(doc)[1]["media"]
        witness["start"] = 3 * TICKS
        self.project.write_text(json.dumps(doc))
        start, duration = 3 * TICKS // 2, 3 * TICKS // 2
        output = self.root / "hold.tscproj"
        for kind, expected_code in (("ScreenIMFile", 0), ("ScreenVMFile", 1)):
            hold = saved_media(40, start, duration, _type=kind, src=7) | {"mediaStart": TICKS // 2}

            def save(path, body, *_, hold=hold):
                self.assertIn(f"m:createExtendedFrame({TICKS // 2}, {duration})", body)
                path.write_text(
                    json.dumps(
                        dict(doc, timeline=document([recording], [hold, witness])["timeline"])
                    )
                )
                return dict(start=start, duration=duration, mediaStart=str(TICKS // 2)), {}

            with self.subTest(kind=kind):
                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.run_main(
                        "hold", str(self.project), "--track", "1", "--at", "1.5",
                        "--duration", "1.5", "--hold-track", "2", "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, expected_code, report)
                if code:
                    self.assertIn("saved hold does not match", report["error"])
                    # Camtasia already saved: the error points to native recovery.
                    self.assertIn("references/native-verification.md", report["error"])
                    self.assertTrue(output.is_file())
                else:
                    self.assertEqual(
                        report["savedHold"],
                        dict(type=kind, start=start, duration=duration, mediaStart=TICKS // 2),
                    )
                output.unlink()
        # A linked recording keeps its wrapper and audio; the hold is a silent screen image.
        doc, linked, video, _ = self.audio_split_fixture()
        video["_type"] = "ScreenVMFile"
        witness = native_lua.top_clips(doc)[1]["media"]
        witness["start"] = 3 * TICKS
        self.project.write_text(json.dumps(doc))
        hold = saved_media(40, start, duration, _type="ScreenIMFile", src=7) | {"mediaStart": TICKS}
        saved = dict(doc, timeline=document([linked], [hold, witness])["timeline"])

        def save_linked(path, *_):
            path.write_text(json.dumps(saved))
            return dict(start=start, duration=duration, mediaStart=str(TICKS)), {}

        with patch.object(native_lua, "session", side_effect=save_linked):
            code, report = self.run_main(
                "hold", str(self.project), "--track", "1", "--at", "1.5",
                "--duration", "1.5", "--hold-track", "2", "--output", str(output),
            )  # fmt: skip
        self.assertEqual(code, 0, report)
        self.assertEqual(report["savedHold"]["type"], "ScreenIMFile")

    def test_hold_retires_its_owned_autosave_snapshot(self) -> None:
        doc, linked, _, _ = self.audio_split_fixture()
        witness = native_lua.top_clips(doc)[1]["media"]
        witness["start"] = 3 * TICKS
        self.project.write_text(json.dumps(doc))
        start, duration = 3 * TICKS // 2, 3 * TICKS // 2
        hold = saved_media(40, start, duration, _type="IMFile", src=7) | {"mediaStart": TICKS}
        saved = dict(doc, timeline=document([linked], [hold, witness])["timeline"])
        autosaves = self.root / "autosave"
        autosaves.mkdir()
        uuid = "01234567-89AB-CDEF-0123-456789ABCDEF"
        owned, foreign = f"{uuid}-7-0001.tscproj", f"{uuid}-70-0002.tscproj"
        output = self.root / "hold.tscproj"

        def save(path, *_):
            path.write_text(json.dumps(saved))
            for name in (owned, foreign):
                (autosaves / name).write_text(json.dumps(saved))
            return dict(start=start, duration=duration, mediaStart=str(TICKS)), {"pid": 7}

        with (
            patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
            patch.object(native_lua, "session", side_effect=save),
            patch.object(native_lua, "applescript", return_value=True),
        ):
            code, report = self.run_main(
                "hold", str(self.project), "--track", "1", "--at", "1.5",
                "--duration", "1.5", "--hold-track", "2", "--output", str(output),
            )  # fmt: skip
        self.assertEqual(code, 0, report)
        self.assertEqual(report["autosaveRemoved"], [owned])
        self.assertEqual(report["autosaveRetained"], [foreign])
        self.assertEqual(sorted(p.name for p in autosaves.iterdir()), [foreign])

        # A verified-PID entry that is not a regular file is doubtful: keep it and fail.
        target = self.root / "elsewhere.tscproj"
        target.write_text(json.dumps(saved))
        for name in (foreign, owned):
            (autosaves / name).unlink(missing_ok=True)

        def save_link(path, *_):
            path.write_text(json.dumps(saved))
            (autosaves / owned).symlink_to(target)
            return dict(start=start, duration=duration, mediaStart=str(TICKS)), {"pid": 7}

        output.unlink()
        with (
            patch.object(native_lua, "CAMTASIA_AUTOSAVE_DIR", autosaves),
            patch.object(native_lua, "session", side_effect=save_link),
            patch.object(native_lua, "applescript", return_value=True),
        ):
            code, report = self.run_main(
                "hold", str(self.project), "--track", "1", "--at", "1.5",
                "--duration", "1.5", "--hold-track", "2", "--output", str(output),
            )  # fmt: skip
        self.assertEqual(code, 1, report)
        self.assertIn("not a regular file", report["error"])
        self.assertEqual(report["autosaveRetained"], [owned])
        self.assertTrue((autosaves / owned).is_symlink())
        self.assertTrue(target.is_file())

    def test_smartfocus_applies_native_zoom_and_reports_the_saved_interval(self) -> None:
        old_zoom = {"time": 0, "duration": TICKS, "value": 1.25}
        zoom = {"time": TICKS, "duration": 2 * TICKS, "value": 1.5}
        output = self.root / "focus.tscproj"
        (self.root / "rec.trec").touch()
        # (existing keyframes, saved keyframes, saved ID, expected exit)
        for existing, frames, saved_id, expected_code in (
            ([], [zoom], 3, 0),
            ([], [zoom], 9, 0),  # Camtasia renumbered the recording on save
            ([], [], 3, 1),
            ([old_zoom], [old_zoom], 3, 1),  # a pre-existing zoom is not new SmartFocus
            ([old_zoom], [old_zoom, zoom], 3, 0),
        ):
            recording = saved_media(3, 0, 4 * TICKS, _type="ScreenVMFile", src=1)
            recording["parameters"] = {"scale0": {"type": "double", "keyframes": existing}}
            doc = document([recording]) | {"sourceBin": [{"id": 1, "src": "rec.trec"}]}
            self.project.write_text(json.dumps(doc))

            def save(path, body, saving, *_, recording=recording, frames=frames, saved_id=saved_id):
                self.assertTrue(saving)
                self.assertIn("Camtasia.applySmartFocus(m, 3 / 2)", body)
                focused = recording | {
                    "id": saved_id,
                    "parameters": {"scale0": {"type": "double", "keyframes": frames}},
                }
                path.write_text(json.dumps(doc | {"timeline": document([focused])["timeline"]}))
                return {"applied": True}, {"app": "x"}

            with (
                self.subTest(existing=len(existing), frames=len(frames), saved_id=saved_id),
                patch.object(native_lua, "session", side_effect=save),
            ):
                code, report = self.run_main(
                    "smartfocus", str(self.project), "--clip-id", "3", "--duration", "3/2",
                    "--output", str(output),
                )  # fmt: skip
                self.assertEqual(code, expected_code, report)
                if code:
                    self.assertIn("gained no SmartFocus zoom", report["error"])
                else:
                    self.assertEqual(report["savedFocus"], frames)
            output.unlink()

    def test_smartfocus_refuses_other_media_and_nonpositive_durations(self) -> None:
        for kind, duration, error in (
            ("VMFile", "2", "screen recording"),
            ("ScreenVMFile", "0", "must be positive"),
            ("ScreenVMFile", "-1", "must be positive"),
        ):
            doc = document([saved_media(3, 0, 4 * TICKS, _type=kind, src=1)])
            args = argparse.Namespace(clip_id=3, duration=duration)
            with (
                self.subTest(kind=kind, duration=duration),
                self.assertRaisesRegex(ValueError, error),
            ):
                native_lua.smartfocus(doc, args)
        nested = saved_media(3, 0, 4 * TICKS, _type="ScreenVMFile", src=1)
        group = saved_media(5, 0, 4 * TICKS, _type="Group", tracks=[{"medias": [nested]}])
        with self.assertRaisesRegex(ValueError, "outside the scene-0 top level"):
            native_lua.smartfocus(document([group]), argparse.Namespace(clip_id=3, duration="2"))

    def test_hold_rejects_invalid_selection_and_timing_before_session(self) -> None:
        doc, linked, _, _ = self.audio_split_fixture()
        witness = native_lua.top_clips(doc)[1]["media"]
        output = self.root / "hold.tscproj"
        for kind, scalar, at, duration, lane, destination, witness_start, error in (
            ("UnifiedMedia", 1, "1", "1", "0", "2", 3, "existing scene-0 lane"),
            ("UnifiedMedia", 1, "1", "1", "1", "1", 3, "existing higher scene-0 lane"),
            ("UnifiedMedia", 1, "1", "1", "1", "3", 3, "existing higher scene-0 lane"),
            ("UnifiedMedia", 1, "1", "0", "1", "2", 3, "must be positive"),
            ("UnifiedMedia", 1, "1", "1e-10", "1", "2", 3, "whole number of project ticks"),
            ("UnifiedMedia", 1, "1.01", "1", "1", "2", 3, "--at.*whole project frame"),
            ("UnifiedMedia", 1, "1", "0.01", "1", "2", 3, "--duration.*whole project frame"),
            ("UnifiedMedia", 1, "3", "1", "1", "2", 4, "exactly one top-level clip"),
            ("UnifiedMedia", 1, "0.5", "1", "1", "2", 3, "exactly one top-level clip"),
            ("UnifiedMedia", 1, "1", "1", "1", "2", 1, "would overlap"),
            ("UnifiedMedia", 0, "1", "1", "1", "2", 3, "/scalar: must be positive"),
            ("AMFile", 1, "1", "1", "1", "2", 3, "top-level VMFile, ScreenVMFile or UnifiedMedia"),
            ("Group", 1, "1", "1", "1", "2", 3, "Group, StitchedMedia"),
            ("StitchedMedia", 1, "1", "1", "1", "2", 3, "Group, StitchedMedia"),
        ):
            clip = linked.copy()
            clip.update(_type=kind, scalar=scalar)
            if kind == "AMFile":
                clip["src"] = 7
            if kind == "Group":
                clip["tracks"] = []
            project.scene_tracks(doc)[0][0]["medias"] = [clip]
            witness["start"] = witness_start * TICKS
            self.project.write_text(json.dumps(doc))
            with self.subTest(kind=kind, at=at, duration=duration, error=error):
                with patch.object(native_lua, "session") as session:
                    code, report = self.run_main(
                        "hold", str(self.project), "--track", lane, "--at", at,
                        "--duration", duration, "--hold-track", destination, "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, 1, report)
                self.assertRegex(report["error"], error)
                session.assert_not_called()
                self.assertFalse(output.exists())

    def test_hold_refuses_malformed_timing_and_multi_scene_before_session(self) -> None:
        doc, _, _, _ = self.audio_split_fixture()
        output = self.root / "hold.tscproj"
        witness = native_lua.top_clips(doc)[1]["media"]
        del witness["start"]
        scenes = doc["timeline"]["sceneTrack"]["scenes"]
        broken = json.loads(json.dumps(doc))
        two = json.loads(json.dumps(doc))
        two["timeline"]["sceneTrack"]["scenes"].append(json.loads(json.dumps(scenes[0])))
        for label, candidate, error in (
            ("start", broken, "/start"),
            ("scenes", two, "drops later scenes on save"),
        ):
            self.project.write_text(json.dumps(candidate))
            with self.subTest(label=label), patch.object(native_lua, "session") as session:
                code, report = self.run_main(
                    "hold", str(self.project), "--track", "1", "--at", "1.5",
                    "--duration", "1.5", "--hold-track", "2", "--output", str(output),
                )  # fmt: skip
                self.assertEqual(code, 1, report)
                self.assertRegex(report["error"], error)
                session.assert_not_called()

    def test_hold_reports_missing_media_start_before_session(self) -> None:
        doc, linked, _, _ = self.audio_split_fixture()
        native_lua.top_clips(doc)[1]["media"]["start"] = 3 * TICKS
        del linked["mediaStart"]
        self.project.write_text(json.dumps(doc))
        output = self.root / "hold.tscproj"

        with patch.object(native_lua, "session") as session:
            code, report = self.run_main(
                "hold", str(self.project), "--track", "1", "--at", "1.5",
                "--duration", "1.5", "--hold-track", "2", "--output", str(output),
            )  # fmt: skip

        self.assertEqual(code, 1, report)
        self.assertIn("mediaStart", report["error"])
        self.assertIn("run project.py validate", report["error"])
        session.assert_not_called()
        self.assertFalse(output.exists())

    def audio_split_fixture(self) -> tuple[dict, dict, dict, dict]:
        (self.root / "take.mov").touch()
        (self.root / "other.mov").touch()
        video = saved_media(11, TICKS, 2 * TICKS, _type="VMFile", src=7, trackNumber=0)
        audio = saved_media(12, TICKS, 2 * TICKS, _type="AMFile", src=7, trackNumber=1)
        linked = saved_media(10, TICKS, 2 * TICKS, _type="UnifiedMedia", video=video, audio=audio)
        linked["mediaStart"] = TICKS // 2
        doc = document([linked], [saved_media(13, TICKS, 2 * TICKS, _type="AMFile", src=8)])
        doc.update(
            width=1920,
            height=1080,
            sourceBin=[{"id": 7, "src": "take.mov"}, {"id": 8, "src": "other.mov"}],
        )
        self.project.write_text(json.dumps(doc))
        return doc, linked, video, audio

    def test_audio_split_reports_native_timing_and_saved_streams(self) -> None:
        doc, linked, video, audio = self.audio_split_fixture()
        time = {"start": TICKS, "duration": 2 * TICKS}
        picture = dict(video, id=31, src=70, mediaStart=linked["mediaStart"])
        sound = dict(audio, id=32, src=70, mediaStart=linked["mediaStart"])
        witness = native_lua.top_clips(doc)[1]["media"]
        for mode in ("separate", "remove"):
            with self.subTest(mode=mode):
                lanes = [[picture], [witness]]
                if mode == "separate":
                    lanes.insert(1, [sound])
                result = {
                    "before": dict(time, lane=1, position=1),
                    "after": [
                        dict(time, lane=lane, position=1, hasAudio=lane != 1)
                        for lane in range(1, len(lanes) + 1)
                    ],
                }
                candidate = document(*lanes)
                candidate.update(
                    width=1920,
                    height=1080,
                    sourceBin=[dict(doc["sourceBin"][0], id=70), doc["sourceBin"][1]],
                )
                output = self.root / f"{mode}.tscproj"

                def save(path, _body, saving, *_):
                    self.assertTrue(saving)
                    path.write_text(json.dumps(candidate))
                    return result, {"app": "x"}

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.run_main(
                        "audio-split", str(self.project), "--track", "1", "--at", "1001/1000",
                        "--mode", mode, "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, 0, report)
                self.assertEqual(report["result"], result)
                self.assertEqual(report["diffIgnoreIds"]["count"], 5 if mode == "separate" else 2)
                expected = dict(time, position=1, mediaStart=TICKS // 2, source="take.mov")
                streams = [dict(expected, lane=1, type="VMFile")]
                if mode == "separate":
                    streams.append(dict(expected, lane=2, type="AMFile"))
                self.assertEqual(report["savedStreams"], streams)
                self.assertEqual(json.loads(self.project.read_bytes()), doc)
                self.assertEqual(json.loads(output.read_bytes()), candidate)

    def test_audio_split_verifies_the_selected_lane_with_identical_linked_takes(self) -> None:
        doc, linked, video, audio = self.audio_split_fixture()
        duplicate = dict(linked, id=20, video=dict(video, id=21), audio=dict(audio, id=22))
        doc["timeline"] = document([linked], [duplicate])["timeline"]
        self.project.write_text(json.dumps(doc))

        picture = dict(video, id=31, mediaStart=linked["mediaStart"])
        sound = dict(audio, id=32, mediaStart=linked["mediaStart"])
        candidate = dict(doc, timeline=document([linked], [picture], [sound])["timeline"])
        time = dict(start=TICKS, duration=2 * TICKS, position=1)
        observed = [
            dict(time, lane=1, hasAudio=True),
            dict(time, lane=2, hasAudio=False),
            dict(time, lane=3, hasAudio=True),
        ]

        for selected_lane in (1, 2):
            with self.subTest(selected_lane=selected_lane):
                output = self.root / f"selected-{selected_lane}.tscproj"

                def save(path, *_):
                    path.write_text(json.dumps(candidate))
                    return {"before": dict(time, lane=selected_lane), "after": observed}, {
                        "app": "x"
                    }

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.run_main(
                        "audio-split", str(self.project), "--track", str(selected_lane), "--at", "1",
                        "--mode", "separate", "--output", str(output),
                    )  # fmt: skip
                if selected_lane == 1:
                    self.assertEqual(code, 1, report)
                    self.assertIn("selected linked A/V entry was not replaced", report["error"])
                    self.assertIn(str(output), report["error"])
                else:
                    self.assertEqual(code, 0, report)
                    self.assertEqual(
                        [(row["lane"], row["type"]) for row in report["savedStreams"]],
                        [(2, "VMFile"), (3, "AMFile")],
                    )
                self.assertEqual(json.loads(output.read_bytes()), candidate)
                self.assertEqual(json.loads(self.project.read_bytes()), doc)

    def test_audio_split_refuses_out_of_scope_targets_before_opening_candidate(self) -> None:
        doc, linked, video, audio = self.audio_split_fixture()
        witness = native_lua.top_clips(doc)[1]["media"]
        multiple = document([linked])
        multiple["timeline"]["sceneTrack"]["scenes"] += doc["timeline"]["sceneTrack"]["scenes"]
        output = self.root / "out.tscproj"
        for source, lane, at, error in (
            (multiple, "1", "1", "drops later scenes on save"),
            (doc, "0", "1", "existing scene-0 lane"),
            (doc, "3", "1", "existing scene-0 lane"),
            (doc, "1", "3", "exactly one top-level clip"),
            (doc, "1", "-1", "nonnegative whole number"),
            (doc, "1", "1/11", "nonnegative whole number"),
            (doc, "2", "1", "top-level linked A/V"),
            (document([video]), "1", "1", "top-level linked A/V"),
            (
                document([dict(linked, audio=dict(audio, _type="ScreenAMFile"))]),
                "1",
                "1",
                "top-level linked A/V",
            ),
            (
                document([dict(linked, id=30, _type="Group", tracks=[{"medias": [linked]}])]),
                "1",
                "2",
                "top-level linked A/V",
            ),
            (
                document([dict(linked, id=30, _type="StitchedMedia", medias=[linked])]),
                "1",
                "2",
                "top-level linked A/V",
            ),
            (document([linked, witness]), "1", "1", "overlaps media"),
        ):
            with self.subTest(lane=lane, at=at, error=error):
                self.project.write_text(json.dumps(dict(source, sourceBin=doc["sourceBin"])))
                with patch.object(native_lua, "session") as session:
                    code, report = self.run_main(
                        "audio-split", str(self.project), "--track", lane, "--at", at,
                        "--mode", "separate", "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, 1, report)
                self.assertIn(error, report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

    def test_audio_split_rejects_saved_mismatches_and_preserves_candidate(self) -> None:
        doc, linked, video, audio = self.audio_split_fixture()
        picture = dict(video, id=31, mediaStart=linked["mediaStart"])
        sound = dict(audio, id=32, mediaStart=linked["mediaStart"])
        time = {"start": TICKS, "duration": 2 * TICKS, "position": 1}
        live = [
            dict(time, lane=1, hasAudio=False),
            dict(time, lane=2, hasAudio=True),
        ]
        for index, (lanes, observed, mode, error) in enumerate(
            (
                ([[linked], [sound]], live, "separate", "linked A/V entry was not replaced"),
                ([[dict(picture, src=8)], [sound]], live, "separate", "Saved VMFile count"),
                ([[picture], [dict(sound, mediaStart=0)]], live, "separate", "Saved AMFile count"),
                ([[picture], [sound]], live, "remove", "Saved AMFile count"),
                ([[picture], [sound]], live[:1], "separate", "Lua readback"),
            )
        ):
            with self.subTest(error=error):
                output = self.root / f"mismatch-{index}.tscproj"
                candidate = document(*lanes)
                candidate.update(width=1920, height=1080, sourceBin=doc["sourceBin"])

                def save(path, *_):
                    path.write_text(json.dumps(candidate))
                    return {"after": observed}, {"app": "x"}

                with patch.object(native_lua, "session", side_effect=save):
                    code, report = self.run_main(
                        "audio-split", str(self.project), "--track", "1", "--at", "1",
                        "--mode", mode, "--output", str(output),
                    )  # fmt: skip
                self.assertEqual(code, 1, report)
                self.assertIn(error, report["error"])
                self.assertIn(str(output), report["error"])
                self.assertEqual(json.loads(output.read_bytes()), candidate)

    def test_stretch_allows_an_exact_abut_and_refuses_any_overlap(self) -> None:
        self.project.write_text(
            json.dumps(
                document([saved_media(5, 8 * TICKS, TICKS), saved_media(4, TICKS, 6 * TICKS)])
            )
        )
        output = self.root / "stretch.tscproj"
        command = (
            "stretch",
            str(self.project),
            "--clip-id",
            "4",
            "--output",
            str(output),
            "--factor",
        )
        for factor in ("7000000001/6000000000", "3/2"):
            with self.subTest(factor=factor), patch.object(native_lua, "session") as session:
                code, report = self.run_main(*command, factor)
                self.assertEqual(code, 1)
                self.assertIn("would overlap the next clip", report["error"])
                self.assertFalse(output.exists())
                session.assert_not_called()

        def saved(path, body, save, *_):
            self.assertTrue(save)
            self.assertIn("m:stretch(7 / 6)", body)
            path.write_text(
                json.dumps(document([media(1, TICKS, 7 * TICKS), media(2, 8 * TICKS, TICKS)]))
            )
            return {"after": {"start": TICKS, "duration": 7 * TICKS}}, {"app": "x"}

        with (
            patch.object(native_lua, "session", side_effect=saved),
            patch.object(native_lua.project, "validate", return_value={"ok": True}),
        ):
            code, report = self.run_main(*command, "7/6")
        self.assertEqual(code, 0)
        self.assertEqual(report["result"]["after"]["duration"], 7 * TICKS)

    def test_nested_timing_target_refuses_before_creating_or_opening_candidate(self) -> None:
        group = saved_media(
            3, 0, TICKS, _type="Group", tracks=[{"medias": [saved_media(4, 0, TICKS)]}]
        )
        self.project.write_text(json.dumps(document([group])))
        output = self.root / "trim.tscproj"
        with patch.object(native_lua, "session") as session:
            code, report = self.run_main(
                "trim", str(self.project), "--clip-id", "4", "--end", "1/2", "--output", str(output)
            )
        self.assertEqual(code, 1)
        self.assertIn("native Lua cannot edit nested clips", report["error"])
        self.assertFalse(output.exists())
        session.assert_not_called()

    def test_frame_links_the_written_png_into_place(self) -> None:
        # (extra CLI args, expected Lua size arguments)
        for extra, size in ((), ()), (("--width", "640", "--height", "360"), ("640", "360")):
            output = self.root / f"frame-{len(extra)}.png"

            def render(_path, body, save, *_, size=size):
                self.assertFalse(save)
                call = body.split("outputSingleFrame(")[1].split(")")[0]
                _, partial, *sizes = call.split(", ")
                self.assertEqual(tuple(sizes), size)
                written = bytes(int(b) for b in partial.strip('"').split("\\")[1:]).decode()
                Path(written).write_bytes(b"png")
                return {"written": True}, {"app": "x"}

            with self.subTest(size=size), patch.object(native_lua, "session", side_effect=render):
                code, report = self.run_main(
                    "frame", str(self.project), "--time", "1", *extra, "--output", str(output)
                )
                self.assertEqual((code, report["ticks"]), (0, TICKS))
                self.assertEqual(output.read_bytes(), b"png")

    def test_inventory_returns_session_enumeration(self) -> None:
        inventory = {"visualEffects": [{"name": "MediaPath", "parameters": []}]}
        editor = {"app": "x"}
        with patch.object(native_lua, "session", return_value=(inventory, editor)):
            code, report = self.run_main("inventory", str(self.project))
        self.assertEqual(
            (code, report["ok"], report["inventory"], report["editor"]),
            (0, True, inventory, editor),
        )

    def test_other_platforms_refuse(self) -> None:
        with patch.object(native_lua.sys, "platform", "linux"):
            code, report = self.run_main("inventory", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn("macOS", report["error"])

    def test_non_native_projects_and_bad_syntax_refuse(self) -> None:
        self.doc["version"] = "9.0"
        self.project.write_text(json.dumps(self.doc))
        code, report = self.run_main("inventory", str(self.project))
        self.assertEqual(code, 1)
        self.assertIn(
            "Camtasia Mac 2027.0.2 (build 2027.147, project format 10.0)", report["error"]
        )
        self.assertIn("owner must first open and save an older project", report["error"])
        with self.assertRaises(SystemExit) as raised:
            with contextlib.redirect_stderr(io.StringIO()):
                native_lua.main(["construct", str(self.project), "--clip-id", "4"])
        self.assertEqual(raised.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
