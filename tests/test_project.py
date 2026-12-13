from __future__ import annotations

import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import project  # noqa: E402


def clip(cid: int = 10, kind: str = "VMFile", **changes: object) -> dict:
    result = {
        "id": cid,
        "_type": kind,
        "src": 1,
        "trackNumber": 0,
        "start": 0,
        "duration": 100,
        "mediaStart": 0,
        "mediaDuration": 100,
        "scalar": 1,
        "parameters": {},
        "effects": [],
    }
    result.update(changes)
    return result


def document() -> dict:
    return {
        "version": "10.0",
        "editRate": 100,
        "width": 1920,
        "height": 1080,
        "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
        "sourceBin": [{"id": 1, "src": "./media/source.mp4", "sourceTracks": []}],
        "timeline": {
            "trackAttributes": [{"ident": "Narration", "audioMuted": False}],
            "sceneTrack": {
                "scenes": [{"csml": {"tracks": [{"trackIndex": 0, "medias": [clip()]}]}}]
            },
        },
        "opaque": {"futureFeature": [1, "keep me"]},
    }


def lsof_file(path: Path, *, name: Path | None = None) -> str:
    info = path.stat()
    return f"f10\nD{info.st_dev:#x}\ni{info.st_ino}\nn{name or path}\n"


class ProjectTests(unittest.TestCase):
    def test_duplicate_native_sibling_track_indices_are_refused(self) -> None:
        doc = document()
        tracks = project.scene_tracks(doc)[0]
        tracks.extend([{"trackIndex": 1, "medias": []}, {"trackIndex": 1, "medias": []}])
        report = project.validate(doc, self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(any("duplicate sibling track index 1" in e for e in report["errors"]))
        tracks[2]["trackIndex"] = 7
        self.assertEqual(project.native_duplicate_track_indices(doc), [])

    def test_group_track_indices_are_scoped_to_their_own_siblings(self) -> None:
        doc = document()
        group = {
            "id": 20,
            "_type": "Group",
            "tracks": [{"trackIndex": 0, "medias": []}, {"trackIndex": 1, "medias": []}],
        }
        project.scene_tracks(doc)[0][0]["medias"].append(group)
        self.assertEqual(project.native_duplicate_track_indices(doc), [])
        group["tracks"][1]["trackIndex"] = 0
        self.assertEqual(len(project.native_duplicate_track_indices(doc)), 1)
        doc["authoringClientName"]["version"] = "2027.0.0"
        self.assertEqual(project.native_duplicate_track_indices(doc), [])

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "media").mkdir()
        (self.root / "media/source.mp4").write_bytes(b"media existence fixture")
        self.doc = document()
        self.target = self.root / "project.tscproj"
        self.raw = (json.dumps(self.doc, indent=2) + "\n").encode()
        self.target.write_bytes(self.raw)
        self.candidate = self.root / "candidate.json"

    def lane(self, doc: dict | None = None) -> dict:
        return project.selected_track(self.doc if doc is None else doc, "0:0")

    def stage(self) -> dict:
        candidate = copy.deepcopy(self.doc)
        candidate["title"] = "Changed"
        self.candidate.write_bytes(project.encode_document(candidate))
        return candidate

    def apply(self, expected: str | None = None, preserve: list[str] | None = None) -> dict:
        with patch.object(project, "ensure_closed"):
            return project.apply_candidate(
                self.target,
                self.candidate,
                expected or project.digest(self.raw),
                preserve or [],
                [],
            )

    def test_inspection_does_not_mutate_bytes(self) -> None:
        report = project.inventory(self.doc, self.raw, self.root)
        self.assertTrue(report["validation"]["ok"])
        self.assertEqual(report["clipTypes"], {"VMFile": 1})
        self.assertEqual(self.target.read_bytes(), self.raw)

    def test_inspection_exposes_logical_assets_without_requiring_fake_bundle_files(self) -> None:
        frame = {
            "effectName": "DeviceFrameEffect",
            "parameters": {"deviceFrameSource": "Desktop_1.mp4"},
        }
        cursor = {
            "effectName": "CursorPath",
            "parameters": {"cursorImagePath": "Mac/pointer"},
        }
        self.lane()["medias"][0]["effects"] = [frame, cursor]
        self.doc["sourceBin"][0]["sourceEffects"] = [copy.deepcopy(frame)]
        before = copy.deepcopy(self.doc)
        report = project.inventory(self.doc, self.raw, self.root)
        self.assertTrue(report["validation"]["ok"])
        refs = report["assetReferences"]
        self.assertEqual(len(refs), 3)
        self.assertEqual({r["reference"] for r in refs}, {"Desktop_1.mp4", "Mac/pointer"})
        self.assertEqual(len({r["path"] for r in refs}), 3)
        self.assertTrue(any(r["path"].startswith("/sourceBin/") for r in refs))
        self.assertEqual(self.doc, before)

    def test_asset_inspection_does_not_guess_from_unrelated_path_like_text(self) -> None:
        self.lane()["medias"][0]["effects"] = [
            {"effectName": "FutureEffect", "parameters": {"cursorImagePath": "opaque"}},
            {"effectName": "CursorPath", "parameters": None},
            {"effectName": [], "parameters": {"cursorImagePath": "opaque"}},
        ]
        self.doc["opaque"] = {"text": "Desktop_1.mp4", "cursorImagePath": "Mac/pointer"}
        self.assertEqual(project.inventory(self.doc, self.raw, self.root)["assetReferences"], [])

    def test_nested_containers_and_multiple_scenes_are_seen(self) -> None:
        group = clip(20, "Group", tracks=[{"medias": [clip(21, start=-50)]}])
        group.pop("src")
        self.lane()["medias"].append(group)
        self.doc["timeline"]["sceneTrack"]["scenes"].append(
            {"csml": {"tracks": [{"medias": [clip(30, "AMFile")]}]}}
        )
        report = project.inventory(self.doc, self.raw, self.root)
        self.assertFalse(report["validation"]["ok"], report)
        self.assertTrue(
            any("drops later scenes" in error for error in report["validation"]["errors"])
        )
        self.assertEqual(report["clipTypes"], {"VMFile": 2, "Group": 1, "AMFile": 1})

    def test_current_trimmed_two_times_group_drift_is_refused_without_mutating_payload(
        self,
    ) -> None:
        group = clip(
            20,
            "Group",
            duration=200,
            mediaStart=100,
            mediaDuration=400,
            scalar="1/2",
            tracks=[
                {"medias": [clip(21, start=100, duration=400, mediaStart=200, mediaDuration=400)]}
            ],
        )
        group.pop("src")
        self.lane()["medias"] = [group]
        before = copy.deepcopy(self.doc)
        report = project.validate(self.doc, self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(any("grows on native reopen" in error for error in report["errors"]))
        self.assertEqual(self.doc, before)
        group["mediaStart"] = 0
        group["tracks"][0]["medias"][0]["start"] = 0
        self.assertTrue(project.validate(self.doc, self.root)["ok"])

    def test_group_drift_guard_stays_with_its_observed_build_and_speed(self) -> None:
        group = clip(20, "Group", duration=200, mediaStart=100, mediaDuration=400, scalar="1/2")
        group.pop("src")
        self.lane()["medias"] = [group]
        unsupported = copy.deepcopy(self.doc)
        unsupported["authoringClientName"]["version"] = "2026.2.6"
        self.assertEqual(project.native_group_reopen_hazards(unsupported), [])
        for scalar, media_start in ((1, 100), ("1/2", 0), (2, 0), ("1/4", 100), (3, 100)):
            group.update(scalar=scalar, mediaStart=media_start)
            self.assertEqual(project.native_group_reopen_hazards(self.doc), [])

    def test_trimmed_half_speed_animated_text_group_shrink_is_refused_without_repair(self) -> None:
        child = clip(
            21, "Callout", start=50, duration=200, mediaStart=100, mediaDuration=400, scalar="1/2"
        )
        child.pop("src")
        child["def"] = {"kind": "remix", "text": "A café"}
        group = clip(
            20,
            "Group",
            start=50,
            duration=400,
            mediaStart=50,
            mediaDuration=200,
            scalar=2,
            tracks=[{"medias": [child]}],
        )
        group.pop("src")
        self.lane()["medias"] = [group]
        before = copy.deepcopy(self.doc)
        report = project.validate(self.doc, self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(
            any(
                "0.5x Group with a positive in-point shrinks" in error for error in report["errors"]
            )
        )
        self.assertEqual(self.doc, before)
        for version in ["2025.0.3", "2026.2.6"]:
            self.doc["authoringClientName"]["version"] = version
            self.assertEqual(project.native_group_reopen_hazards(self.doc), [])

    def test_behavior_is_not_misclassified_as_a_clip(self) -> None:
        self.lane()["medias"][0]["effects"] = [
            {"_type": "GenericBehaviorEffect", "start": 0, "duration": 10, "effectName": "Fade"}
        ]
        report = project.inventory(self.doc, self.raw, self.root)
        self.assertTrue(report["validation"]["ok"], report)
        self.assertEqual(report["clipTypes"], {"VMFile": 1})
        self.assertEqual(report["effects"], {"Fade": 1})

    def test_unknown_clip_is_preserved_with_warning(self) -> None:
        self.lane()["medias"][0]["_type"] = "FutureMedia"
        before = copy.deepcopy(self.doc)
        report = project.validate(self.doc, self.root)
        self.assertTrue(report["ok"])
        self.assertTrue(any("FutureMedia" in w for w in report["warnings"]))
        self.assertEqual(before, self.doc)

    def test_native_caption_clip_needs_no_source_bin_reference(self) -> None:
        caption = clip(12, "Caption", start=100)
        del caption["src"]
        self.lane()["medias"].append(caption)
        report = project.inventory(self.doc, self.raw, self.root)
        self.assertTrue(report["validation"]["ok"], report)
        self.assertEqual(report["clipTypes"], {"VMFile": 1, "Caption": 1})
        self.assertFalse(
            any("unrecognized clip type" in w for w in report["validation"]["warnings"])
        )

    def test_rational_source_duration_and_still_hold(self) -> None:
        self.lane()["medias"][0].update(_type="IMFile", mediaDuration=1, duration=100000)
        self.lane()["medias"].append(clip(11, start=100000, mediaDuration="100/3", scalar="1/3"))
        self.assertTrue(project.validate(self.doc, self.root)["ok"])

    def test_duplicate_clip_and_source_ids_are_errors(self) -> None:
        self.lane()["medias"].append(clip())
        self.doc["sourceBin"].append(copy.deepcopy(self.doc["sourceBin"][0]))
        report = project.validate(self.doc, self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(any("duplicate source" in e for e in report["errors"]))
        self.assertTrue(any("duplicate clip" in e for e in report["errors"]))

    def test_missing_media_and_dangling_source_are_errors(self) -> None:
        (self.root / "media/source.mp4").unlink()
        self.lane()["medias"][0]["src"] = 99
        report = project.validate(self.doc, self.root)
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["errors"]), 2)

    def test_foreign_windows_source_is_unchecked_not_misresolved(self) -> None:
        self.doc["sourceBin"][0]["src"] = r"C:\Assets\take.trec"
        with patch.object(project.os, "name", "posix"):
            report = project.validate(self.doc, self.root)
        self.assertTrue(report["ok"])
        self.assertTrue(any("not checked" in w for w in report["warnings"]))

    def test_transition_ids_are_track_local_not_source_ids(self) -> None:
        self.lane()["transitions"] = [{"name": "Fade", "duration": 10, "rightMedia": 10}]
        self.assertTrue(project.validate(self.doc, self.root)["ok"])
        self.lane()["transitions"][0]["rightMedia"] = 1
        self.assertFalse(project.validate(self.doc, self.root)["ok"])

    def test_continuity_is_opt_in(self) -> None:
        self.lane()["medias"].append(clip(11, start=200))
        self.assertTrue(project.validate(self.doc, self.root)["ok"])
        self.assertFalse(project.validate(self.doc, self.root, ["0:0"])["ok"])
        self.lane()["medias"][1]["start"] = 100
        self.assertTrue(project.validate(self.doc, self.root, ["0:0"])["ok"])

    def test_nonfinite_and_boolean_timing_are_rejected(self) -> None:
        for value in (True, float("inf"), "1/0"):
            with self.subTest(value=value):
                self.lane()["medias"][0]["duration"] = value
                self.assertFalse(project.validate(self.doc, self.root)["ok"])

    def test_duplicate_keys_and_nan_are_not_silently_loaded(self) -> None:
        for text in ('{"x": 1, "x": 2}', '{"x": NaN}'):
            self.candidate.write_text(text)
            with self.assertRaises(ValueError):
                project.load(self.candidate)

    def silent_current_text(self) -> str:
        doc = copy.deepcopy(self.doc)
        doc["sourceBin"][0]["sourceTracks"] = [{"type": 2, "integratedLUFS": "native-lufs"}]
        return json.dumps(doc).replace('"native-lufs"', "-1.79769313486232e+308")

    def test_native_silent_loudness_is_preserved_during_inspection_and_apply(self) -> None:
        self.raw = self.silent_current_text().encode()
        self.target.write_bytes(self.raw)
        self.doc, original = project.load(self.target)
        report = project.inventory(self.doc, original, self.root)
        self.assertTrue(report["validation"]["ok"], report)
        json.dumps(report, allow_nan=False)
        self.assertEqual(self.target.read_bytes(), original)
        candidate = self.stage()
        candidate_raw = self.candidate.read_bytes()
        result = self.apply(preserve=["0:0"])
        self.assertTrue(result["changed"], result)
        self.assertEqual(Path(result["backup"]).read_bytes(), original)
        self.assertEqual(self.target.read_bytes(), candidate_raw)
        self.assertEqual(project.load(self.target)[0], candidate)
        self.assertIn(b'"integratedLUFS":-1.79769313486232e+308', candidate_raw)
        self.assertNotIn(b"Infinity", candidate_raw)

    def test_native_loudness_value_is_limited_to_audio_field_and_editor(self) -> None:
        text = self.silent_current_text()
        for old, new in (
            ('"type": 2', '"type": 0'),
            ('"type": 2', '"type": "2"'),
            ('"integratedLUFS"', '"peakLevel"'),
            ('"2027.0.2"', '"2025.0.3"'),
            ('"10.0"', '"9.0"'),
        ):
            self.candidate.write_text(text.replace(old, new))
            with (
                self.subTest(change=new),
                self.assertRaisesRegex(ValueError, "native loudness sentinel"),
            ):
                project.load(self.candidate)

    def test_nonfinite_tokens_and_other_overflow_are_rejected_in_loudness_field(self) -> None:
        text = self.silent_current_text()
        for token in ("NaN", "Infinity", "-Infinity", "-1e999", "1e999"):
            self.candidate.write_text(text.replace("-1.79769313486232e+308", token))
            with self.subTest(token=token), self.assertRaisesRegex(ValueError, "non-finite"):
                project.load(self.candidate)
        self.candidate.write_text(text.replace('"duration": 100', '"duration": -Infinity'))
        with self.assertRaisesRegex(ValueError, "non-finite"):
            project.load(self.candidate)

    def test_native_numeric_encoding_keeps_types_and_lookalike_strings(self) -> None:
        self.candidate.write_text(self.silent_current_text())
        loaded, _ = project.load(self.candidate)
        loaded["opaque"] = {
            "text": "-1.79769313486232e+308",
            "quoted/é": 'café\n"quoted"',
            "values": [None, False, True, 2, 1.25, [], {}],
        }
        self.candidate.write_bytes(project.encode_document(loaded))
        reloaded, _ = project.load(self.candidate)
        self.assertEqual(reloaded, loaded)
        self.assertEqual(reloaded["opaque"]["text"], "-1.79769313486232e+308")
        self.assertFalse(project.nonfinite_errors(copy.deepcopy(reloaded)))
        loaded["opaque"]["invalid"] = float("inf")
        with self.assertRaisesRegex(ValueError, "non-finite"):
            project.encode_document(loaded)

    def test_diff_escapes_json_pointers_and_bounds_previews(self) -> None:
        changes = list(project.differences({"a/b~c": "old"}, {"a/b~c": "x" * 1000}))
        self.assertEqual(changes[0]["path"], "/a~1b~0c")
        self.assertLess(len(changes[0]["after"]), 200)

    def compare_clips(self, before: dict, after: dict, *args: str) -> subprocess.CompletedProcess:
        self.target.write_bytes(project.encode_document(before))
        self.candidate.write_bytes(project.encode_document(after))
        return subprocess.run(
            [
                sys.executable,
                "-B",
                project.__file__,
                "diff",
                str(self.target),
                str(self.candidate),
                "--ignore-ids",
                *args,
            ],
            check=False,
            capture_output=True,
            text=True,
        )

    def test_clip_diff_ignores_renumbering_and_normalized_fields(self) -> None:
        media = self.lane()["medias"][0]
        media["parameters"] = {"geometryCrop0": {"type": "double", "defaultValue": 12.0}}
        media["effects"] = [{"_type": "GlowEffect", "id": 29}]
        self.lane()["medias"].append(clip(20, start=100))
        candidate = copy.deepcopy(self.doc)
        first, second = self.lane(candidate)["medias"]
        first.update(id=1, src=99, duration="200/2", parameters={"geometryCrop0": 12, "scale0": 1})
        first["effects"][0]["id"] = 100
        second.update(id=2, src=99)
        candidate["sourceBin"][0].update(id=99, sourceTracks=[{"type": 2}])
        (self.root / "media/source.mp4").unlink()
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"count": 0, "changes": [], "truncated": False})

    def native_relocation_projects(self) -> tuple[dict, dict]:
        # Minimized from the Camtasia Mac 2027.0.2 native save/reopen pair.
        def native_document(src: str, crop: dict | float) -> dict:
            media = {
                "_type": "UnifiedMedia",
                "start": 0,
                "duration": 2822400000,
                "video": {
                    "_type": "VMFile",
                    "src": 1,
                    "parameters": {"geometryCrop0": crop},
                },
                "audio": {"_type": "AMFile", "src": 1},
            }
            tracks = [{"medias": [media]}, {"medias": []}]
            return {
                "editRate": 705600000,
                "sourceBin": [
                    {
                        "id": 1,
                        "src": src,
                        "rect": [0, 0, 1280, 720],
                        "sourceTracks": [
                            {"type": kind, "range": [0, 176400], "editRate": 44100}
                            for kind in (0, 2)
                        ],
                    }
                ],
                "timeline": {"sceneTrack": {"scenes": [{"csml": {"tracks": tracks}}]}},
            }

        return (
            native_document(
                "../clip.mp4", {"type": "double", "defaultValue": 0.0, "interp": "eioe"}
            ),
            native_document("./media/1797119235.330913/clip.mp4", 0.0),
        )

    def test_clip_diff_ignores_native_bundle_relocation(self) -> None:
        before, after = self.native_relocation_projects()
        result = self.compare_clips(before, after)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"count": 0, "changes": [], "truncated": False})

    def test_clip_diff_normalizes_stream_ticks_and_reports_stored_paths(self) -> None:
        before, after = self.native_relocation_projects()
        source = after["sourceBin"][0]
        source["sourceTracks"][0].update(editRate=48000, range=[48000, 240000])
        self.lane(after)["medias"][0]["video"]["parameters"]["scale0"] = 2
        result = self.compare_clips(before, after)
        self.assertEqual(result.returncode, 0, result.stderr)
        (change,) = json.loads(result.stdout)["changes"]
        self.assertEqual(change["change"], "changed")
        self.assertEqual(change["before"]["identity"]["sources"]["video"], "../clip.mp4")
        self.assertEqual(change["after"]["identity"]["sources"]["video"], source["src"])

    def test_clip_diff_distinguishes_same_name_sources(self) -> None:
        before, after = self.native_relocation_projects()
        for field in ("dimensions", "duration"):
            with self.subTest(field=field):
                candidate = copy.deepcopy(after)
                source = candidate["sourceBin"][0]
                if field == "dimensions":
                    source["rect"][2] = 1920
                else:
                    source["sourceTracks"][1]["range"][1] += 44100
                result = self.compare_clips(before, candidate)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [c["change"] for c in json.loads(result.stdout)["changes"]],
                    ["removed", "added"],
                )

    def test_clip_diff_reports_path_changes_outside_native_relocation(self) -> None:
        for old_path, new_path in (
            ("../take1/clip.mp4", "../take2/clip.mp4"),
            ("./extras/clip.mp4", "./media/1/clip.mp4"),
            ("./media/1/clip.mp4", "./media/2/clip.mp4"),
            ("../clip.mp4", "./media/../../take2/clip.mp4"),
        ):
            with self.subTest(old_path=old_path, new_path=new_path):
                before, after = self.native_relocation_projects()
                before["sourceBin"][0]["src"] = old_path
                after["sourceBin"][0]["src"] = new_path
                result = self.compare_clips(before, after)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    [c["change"] for c in json.loads(result.stdout)["changes"]],
                    ["removed", "added"],
                )

    def test_clip_diff_reports_swapped_video_and_audio_durations(self) -> None:
        before, after = self.native_relocation_projects()
        before["sourceBin"][0]["sourceTracks"][0]["range"][1] += 44100
        after["sourceBin"][0]["sourceTracks"][1]["range"][1] += 44100
        result = self.compare_clips(before, after)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            [c["change"] for c in json.loads(result.stdout)["changes"]],
            ["removed", "added"],
        )

    def test_clip_diff_refuses_ambiguous_source_relocation(self) -> None:
        before, after = self.native_relocation_projects()
        for duplicate_in in ("before", "after"):
            with self.subTest(duplicate_in=duplicate_in):
                old, new = copy.deepcopy(before), copy.deepcopy(after)
                sources = (old if duplicate_in == "before" else new)["sourceBin"]
                sources.append(dict(sources[0], id=2, src="../other/clip.mp4"))
                result = self.compare_clips(old, new)
                self.assertEqual(result.returncode, 1)
                error = json.loads(result.stdout)
                self.assertFalse(error["ok"])
                self.assertIn("ambiguous source relocation", error["error"])

    def test_clip_diff_compares_keyframed_geometry_defaults(self) -> None:
        before, after = self.native_relocation_projects()
        self.lane(after)["medias"][0]["video"]["parameters"]["scale0"] = {
            "type": "double",
            "defaultValue": 1.0,
            "keyframes": [{"time": 0, "endTime": 100, "duration": 100, "value": 2.0}],
        }
        result = self.compare_clips(before, after)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["count"], 0)

    def test_clip_diff_refuses_malformed_geometry_descriptors(self) -> None:
        before, after = self.native_relocation_projects()
        params = self.lane(after)["medias"][0]["video"]["parameters"]
        for bad in (
            {},
            {"defaultValu": 2},
            {"defaultValue": None},
            {"defaultValue": 1, "keyframes": {}},
        ):
            with self.subTest(descriptor=bad):
                params["scale0"] = bad
                result = self.compare_clips(before, after)
                self.assertEqual(result.returncode, 1)
                error = json.loads(result.stdout)
                self.assertFalse(error["ok"])
                self.assertIn("/medias/0/video/parameters/scale0", error["error"])

    def test_clip_diff_refuses_malformed_linked_video_and_audio(self) -> None:
        before, after = self.native_relocation_projects()
        for child, bad, field in (
            ("video", {}, "src"),
            ("audio", {}, "src"),
            ("audio", {"_type": "AMFile", "src": 99}, "src"),
            ("video", {"src": 1}, "_type"),
        ):
            with self.subTest(child=child, value=bad):
                candidate = copy.deepcopy(after)
                self.lane(candidate)["medias"][0][child] = bad
                result = self.compare_clips(before, candidate)
                self.assertEqual(result.returncode, 1)
                error = json.loads(result.stdout)
                self.assertFalse(error["ok"])
                self.assertIn(f"/medias/0/{child}/{field}", error["error"])

    def test_clip_diff_reports_move_trim_and_source_swap_as_removed_and_added(self) -> None:
        for field, value in (("start", 2), ("duration", 80), ("src", 2)):
            with self.subTest(field=field):
                candidate = copy.deepcopy(self.doc)
                candidate["sourceBin"].append({"id": 2, "src": "other.mp4"})
                self.lane(candidate)["medias"][0][field] = value
                result = self.compare_clips(self.doc, candidate)
                self.assertEqual(result.returncode, 0, result.stderr)
                report = json.loads(result.stdout)
                self.assertEqual(report["count"], 2)
                self.assertEqual([c["change"] for c in report["changes"]], ["removed", "added"])
                old, new = report["changes"]
                self.assertIn("before", old)
                self.assertIn("after", new)
                self.assertEqual(
                    old["path"], "/timeline/sceneTrack/scenes/0/csml/tracks/0/medias/0"
                )
                self.assertNotEqual(old["before"]["identity"], new["after"]["identity"])
        capped = json.loads(self.compare_clips(self.doc, candidate, "--limit", "1").stdout)
        self.assertEqual(
            (capped["count"], len(capped["changes"]), capped["truncated"]), (2, 1, True)
        )

    def test_clip_diff_matches_by_lane_and_stored_clip_order(self) -> None:
        tracks = project.scene_tracks(self.doc)[0]
        tracks.append({"medias": [clip(20, start=100), clip(30, start=200)]})
        candidate = copy.deepcopy(self.doc)
        project.scene_tracks(candidate)[0][1]["medias"].reverse()
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        changes = json.loads(result.stdout)["changes"]
        paths = [f"/timeline/sceneTrack/scenes/0/csml/tracks/1/medias/{i}" for i in (0, 1)]
        self.assertEqual([c["path"] for c in changes], [paths[0], paths[0], paths[1], paths[1]])

    def test_clip_diff_counts_effects_behaviors_and_linked_visual_animations(self) -> None:
        video = clip(31)
        self.lane()["medias"] = [clip(30, "UnifiedMedia", video=video, audio=clip(32, "AMFile"))]
        candidate = copy.deepcopy(self.doc)
        media = self.lane(candidate)["medias"][0]
        media["effects"] = [{"_type": "GlowEffect"}, {"_type": "GenericBehaviorEffect"}]
        media["video"]["parameters"] = {"translation0": {"defaultValue": 3}}
        media["video"]["animationTracks"] = {"visual": [{"duration": 5}]}
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["count"], 1)
        change = report["changes"][0]
        self.assertEqual(change["change"], "changed")
        for key in ("effects", "behaviors", "visualAnimations"):
            self.assertEqual((change["before"][key], change["after"][key]), (0, 1))
        self.assertEqual(change["after"]["geometry"]["translation0"], 3)

    def test_clip_diff_checks_group_wrapper_and_ignores_nested_clips(self) -> None:
        inner = clip(30, "Group", tracks=[{"medias": [clip(31)]}])
        outer = clip(20, "Group", tracks=[{"medias": [inner]}])
        del inner["src"], outer["src"]
        self.lane()["medias"] = [outer]
        candidate = copy.deepcopy(self.doc)
        group = self.lane(candidate)["medias"][0]
        group["tracks"][0]["medias"][0]["tracks"][0]["medias"][0].update(id=1, duration=42)
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["count"], 0)
        group["parameters"] = {"scale1": 2}
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([c["change"] for c in json.loads(result.stdout)["changes"]], ["changed"])

    def test_clip_diff_refuses_bad_inputs(self) -> None:
        for field, value in (
            ("src", 99),
            ("duration", "1/0"),
            ("effects", {}),
            ("parameters", {"scale0": True}),
            ("animationTracks", {"visual": "bad"}),
        ):
            with self.subTest(field=field):
                candidate = copy.deepcopy(self.doc)
                self.lane(candidate)["medias"][0][field] = value
                result = self.compare_clips(self.doc, candidate)
                self.assertEqual(result.returncode, 1)
                self.assertFalse(json.loads(result.stdout)["ok"])
                self.assertIn(f"/medias/0/{field}", result.stderr)
        candidate = copy.deepcopy(self.doc)
        candidate["sourceBin"].append(copy.deepcopy(candidate["sourceBin"][0]))
        result = self.compare_clips(self.doc, candidate)
        self.assertEqual(result.returncode, 1)
        self.assertIn("/sourceBin/1/id", result.stderr)
        result = self.compare_clips(self.doc, dict(self.doc, editRate=200))
        self.assertEqual(result.returncode, 1)
        self.assertIn("/editRate", result.stderr)
        result = self.compare_clips(self.doc, self.doc, "--limit", "0")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--limit must be positive", result.stderr)

    def test_clip_diff_identifies_the_project_with_invalid_edit_rate(self) -> None:
        for label, value in (("before", "bad"), ("after", 0)):
            with self.subTest(label=label):
                invalid = dict(self.doc, editRate=value)
                before, after = (invalid, self.doc) if label == "before" else (self.doc, invalid)
                result = self.compare_clips(before, after)
                self.assertEqual(result.returncode, 1)
                error = json.loads(result.stdout)
                self.assertFalse(error["ok"])
                self.assertIn(f"{label} project /editRate", error["error"])
                self.assertIn("repair the edit rate", result.stderr)

    def test_apply_keeps_exact_backup_and_opaque_state(self) -> None:
        candidate = self.stage()
        report = self.apply(preserve=["0:0"])
        self.assertTrue(report["changed"])
        self.assertEqual(Path(report["backup"]).read_bytes(), self.raw)
        self.assertEqual(project.load(self.target)[0], candidate)
        self.assertEqual(project.load(self.target)[0]["opaque"], self.doc["opaque"])
        self.assertEqual(list(self.root.glob("*.writing")), [])

    def test_identical_rerun_is_a_noop(self) -> None:
        self.stage()
        self.apply()
        report = self.apply()
        self.assertFalse(report["changed"])
        self.assertEqual(len(list(self.root.glob("*.before-*.tscproj"))), 1)

    def test_stale_baseline_refuses_without_backup(self) -> None:
        self.stage()
        with self.assertRaisesRegex(ValueError, "changed since inspection"):
            self.apply(expected="0" * 64)
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.assertEqual(list(self.root.glob("*.before-*")), [])

    def test_preserved_track_source_and_audio_settings_are_protected(self) -> None:
        for mutation in ("effect", "source", "settings", "timeline-gain", "mute"):
            with self.subTest(mutation=mutation):
                candidate = self.stage()
                if mutation == "effect":
                    self.lane(candidate)["medias"][0]["effects"] = [{"effectName": "changed"}]
                elif mutation == "source":
                    candidate["sourceBin"][0]["parameters"] = {"transcription": "changed"}
                elif mutation == "settings":
                    candidate["targetLoudness"] = -12
                elif mutation == "timeline-gain":
                    candidate["timeline"]["gain"] = 0.5
                else:
                    candidate["timeline"]["trackAttributes"][0]["audioMuted"] = True
                self.candidate.write_text(json.dumps(candidate))
                with self.assertRaisesRegex(ValueError, "preserved track"):
                    self.apply(preserve=["0:0"])
                self.assertEqual(self.target.read_bytes(), self.raw)

    def test_unsupported_original_and_candidate_cannot_be_applied(self) -> None:
        for version, platform, format_version in (
            ("2025.0.3", "Mac", "9.0"),
            ("2026.2.4", "Mac", "10.0"),
            ("2026.2.5", "Mac", "10.0"),
            ("2027.0.3", "Mac", "10.0"),
            ("2027.0.2", "Windows", "10.0"),
            ("2027.0.2", "Mac", "9.0"),
        ):
            foreign = copy.deepcopy(self.doc)
            foreign["authoringClientName"].update(version=version, platform=platform)
            foreign["version"] = format_version
            foreign_raw = project.encode_document(foreign)
            for original, candidate in (
                (self.raw, foreign_raw),
                (foreign_raw, self.raw),
                (foreign_raw, foreign_raw),
            ):
                with self.subTest(identity=(version, platform, format_version), original=original):
                    self.target.write_bytes(original)
                    self.candidate.write_bytes(candidate)
                    with self.assertRaisesRegex(ValueError, "older projects"):
                        self.apply(expected=project.digest(original))
                    self.assertEqual(self.target.read_bytes(), original)
                    self.assertFalse(list(self.root.glob("*.before-*.tscproj")))

    def test_client_name_change_is_still_refused(self) -> None:
        candidate = self.stage()
        candidate["clientName"] = "Changed"
        self.candidate.write_bytes(project.encode_document(candidate))
        with self.assertRaisesRegex(ValueError, "/clientName changed"):
            self.apply()

    def test_cli_reads_legacy_audio_projects_but_refuses_to_apply_them(self) -> None:
        for client_version, format_version in (
            ("2025.0.3", "9.0"),
            ("2026.2.4", "10.0"),
            ("2026.2.5", "10.0"),
        ):
            self.doc["version"] = format_version
            self.doc["authoringClientName"]["version"] = client_version
            raw = self.silent_current_text().encode()
            self.target.write_bytes(raw)
            self.candidate.write_bytes(raw)
            for command, arguments in (
                ("inspect", []),
                ("validate", []),
                ("diff", [str(self.candidate)]),
                ("apply", [str(self.candidate), "--expected-sha256", project.digest(raw)]),
            ):
                with self.subTest(client_version=client_version, command=command):
                    output, error = io.StringIO(), io.StringIO()
                    with patch("sys.stdout", output), patch("sys.stderr", error):
                        status = project.main([command, str(self.target), *arguments])
                    payload = json.loads(output.getvalue())
                    if command == "apply":
                        self.assertEqual(status, 1)
                        self.assertFalse(payload["ok"])
                        self.assertIn("unsupported for writes", payload["error"])
                        self.assertIn("unsupported for writes", error.getvalue())
                    else:
                        self.assertEqual(status, 0, payload)
                        if command == "validate":
                            self.assertTrue(payload["ok"])
                            self.assertIn(
                                "Partial structural checks; no complete official schema is asserted.",
                                payload["limits"],
                            )
            self.assertEqual(self.target.read_bytes(), raw)
            self.assertFalse(list(self.root.glob("*.before-*.tscproj")))

    def test_invalid_candidate_is_not_applied(self) -> None:
        candidate = self.stage()
        candidate["sourceBin"][0]["src"] = "absent.mp4"
        self.candidate.write_text(json.dumps(candidate))
        self.assertFalse(self.apply()["validation"]["ok"])
        self.assertEqual(self.target.read_bytes(), self.raw)

    def test_file_clip_requires_source_reference(self) -> None:
        self.lane()["medias"][0].pop("src")
        report = project.validate(self.doc, self.root)
        self.assertFalse(report["ok"])
        self.assertTrue(any("source-bin reference" in e for e in report["errors"]))

    def test_native_empty_project_can_omit_source_bin(self) -> None:
        self.doc.pop("sourceBin")
        self.lane()["medias"] = []
        self.assertTrue(project.validate(self.doc, self.root)["ok"])
        self.lane()["medias"] = [clip()]
        self.assertFalse(project.validate(self.doc, self.root)["ok"])

    def test_existing_backup_collision_refuses_without_overwrite(self) -> None:
        self.stage()
        backup = self.target.with_name(f"project.before-{project.digest(self.raw)}.tscproj")
        backup.write_bytes(b"preserve this separate file")
        with self.assertRaisesRegex(ValueError, "backup collision"):
            self.apply()
        self.assertEqual(backup.read_bytes(), b"preserve this separate file")
        self.assertEqual(self.target.read_bytes(), self.raw)

    def test_change_during_ownership_probe_refuses_replacement(self) -> None:
        self.stage()
        modified = self.raw + b" "
        with patch.object(
            project, "ensure_closed", side_effect=lambda _: self.target.write_bytes(modified)
        ):
            with self.assertRaisesRegex(ValueError, "changed during validation"):
                project.apply_candidate(
                    self.target, self.candidate, project.digest(self.raw), [], []
                )
        self.assertEqual(self.target.read_bytes(), modified)

    def test_replace_failure_retains_original_and_backup(self) -> None:
        self.stage()
        with patch.object(project.os, "replace", side_effect=PermissionError("refused")):
            with self.assertRaises(PermissionError):
                self.apply()
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.assertEqual(len(list(self.root.glob("*.before-*"))), 1)
        self.assertEqual(list(self.root.glob("*.writing")), [])

    def test_live_marker_refuses_even_without_process_check(self) -> None:
        marker = self.target.with_name("~project.tscproj")
        marker.write_text("recovery")
        with self.assertRaisesRegex(ValueError, "recovery/live"):
            project.ensure_closed(self.target)
        self.assertEqual(marker.read_text(), "recovery")

    def test_empty_marker_does_not_bypass_live_process_probe(self) -> None:
        self.target.with_name("~project.tscproj").touch()
        running = subprocess.CompletedProcess([], 0, "123\n", "")
        handles = subprocess.CompletedProcess([], 0, f"p123\n{lsof_file(self.target)}", "")
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
        ):
            with self.assertRaisesRegex(ValueError, "holds the project JSON"):
                project.ensure_closed(self.target)

    def test_bundle_media_handle_allows_closed_project(self) -> None:
        bundle = self.root / "cand.cmproj"
        target = bundle / "project.tscproj"
        media = bundle / "media/1/clip.mp4"
        media.parent.mkdir(parents=True)
        media.touch()
        target.write_bytes(self.raw)
        unrelated = Path("/private/var/db/analyticsd/events.allowlist")
        path_stat = Path.stat

        def deny_unrelated(path: Path, *, follow_symlinks: bool = True) -> object:
            if path == unrelated:
                raise PermissionError(13, "Permission denied", str(path))
            return path_stat(path, follow_symlinks=follow_symlinks)

        running = subprocess.CompletedProcess([], 0, "123\n", "")
        target_info = target.stat()
        handles = subprocess.CompletedProcess(
            [],
            0,
            f"p123\nf8\nD{target_info.st_dev:#x}\nn{unrelated}\n"
            f"f9\ni{target_info.st_ino}\nn{self.root}/vanished.mp4\n{lsof_file(media)}",
            "",
        )
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
            patch.object(Path, "stat", deny_unrelated),
        ):
            project.ensure_closed(target)

    def test_bundle_media_without_identity_refuses(self) -> None:
        bundle = self.root / "cand.cmproj"
        target = bundle / "project.tscproj"
        media = bundle / "media/clip.mp4"
        media.parent.mkdir(parents=True)
        media.touch()
        target.write_bytes(self.raw)
        running = subprocess.CompletedProcess([], 0, "123\n", "")
        handles = subprocess.CompletedProcess([], 0, f"p123\nf9\nn{media}\n", "")
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
        ):
            with self.assertRaisesRegex(ValueError, "inside the project bundle"):
                project.ensure_closed(target)

    def test_bundle_unreadable_media_handle_refuses(self) -> None:
        bundle = self.root.resolve() / "cand.cmproj"
        target = bundle / "project.tscproj"
        media = bundle / "media/clip.mp4"
        media.parent.mkdir(parents=True)
        media.touch()
        target.write_bytes(self.raw)
        path_stat = Path.stat

        def deny_media(path: Path, *, follow_symlinks: bool = True) -> object:
            if path == media:
                raise PermissionError(13, "Permission denied", str(path))
            return path_stat(path, follow_symlinks=follow_symlinks)

        running = subprocess.CompletedProcess([], 0, "123\n", "")
        handles = subprocess.CompletedProcess([], 0, f"p123\n{lsof_file(media)}", "")
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
            patch.object(Path, "stat", deny_media),
        ):
            with self.assertRaisesRegex(
                ValueError, "Cannot inspect Camtasia handle.*ownership residual"
            ):
                project.ensure_closed(target)

    def test_bundle_project_json_handle_refuses(self) -> None:
        bundle = self.root / "cand.cmproj"
        target = bundle / "project.tscproj"
        media = bundle / "media/1/clip.mp4"
        media.parent.mkdir(parents=True)
        media.touch()
        target.write_bytes(self.raw)
        running = subprocess.CompletedProcess([], 0, "123\n456\n", "")
        handles = subprocess.CompletedProcess(
            [], 0, f"p123\n{lsof_file(media)}p456\n{lsof_file(target)}", ""
        )
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
        ):
            with self.assertRaisesRegex(ValueError, "holds the project JSON"):
                project.ensure_closed(target)

    def test_project_json_handle_with_different_case_refuses(self) -> None:
        reported = self.target.with_name("PROJECT.TSCPROJ")
        running = subprocess.CompletedProcess([], 0, "123\n", "")
        handles = subprocess.CompletedProcess(
            [], 0, f"p123\n{lsof_file(self.target, name=reported)}", ""
        )
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
        ):
            with self.assertRaisesRegex(ValueError, "holds the project JSON"):
                project.ensure_closed(self.target)

    def test_apply_refuses_project_json_handle_through_external_hard_link(self) -> None:
        alias = self.root / "other/editor-copy.tscproj"
        alias.parent.mkdir()
        alias.hardlink_to(self.target)
        self.stage()
        running = subprocess.CompletedProcess([], 0, "123\n", "")
        handles = subprocess.CompletedProcess([], 0, f"p123\n{lsof_file(alias)}", "")
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", side_effect=[running, handles]),
        ):
            with self.assertRaisesRegex(ValueError, "holds the project JSON"):
                project.apply_candidate(
                    self.target, self.candidate, project.digest(self.raw), [], []
                )
        self.assertEqual(self.target.read_bytes(), self.raw)
        self.assertEqual(list(self.root.glob("*.before-*")), [])

    def test_bundle_other_handles_refuse(self) -> None:
        bundle = self.root / "cand.cmproj"
        bundle.mkdir()
        target = bundle / "project.tscproj"
        target.write_bytes(self.raw)
        bundle_handles = (
            "settings.json",
            "~project.tscproj",
            "audiate/transcript.json",
            "bookmarks.plist",
            "secondary.tscproj",
            "media-old/clip.mp4",
        )
        (bundle / "media/1").mkdir(parents=True)
        for name in bundle_handles:
            opened = bundle / name
            opened.parent.mkdir(parents=True, exist_ok=True)
            opened.touch()
        running = subprocess.CompletedProcess([], 0, "123\n", "")
        for name in (*bundle_handles, "media/1", "vanished.json"):
            opened = bundle / name
            fields = lsof_file(opened if opened.exists() else bundle / "settings.json", name=opened)
            handles = subprocess.CompletedProcess([], 0, f"p123\n{fields}", "")
            with (
                self.subTest(name=name),
                patch.object(project.sys, "platform", "darwin"),
                patch.object(project.shutil, "which", return_value="/bin/tool"),
                patch.object(project.subprocess, "run", side_effect=[running, handles]),
            ):
                with self.assertRaisesRegex(ValueError, "inside the project bundle"):
                    project.ensure_closed(target)

    def test_probe_failure_is_not_treated_as_closed(self) -> None:
        running = subprocess.CompletedProcess([], 2, "", "probe failed")
        with (
            patch.object(project.sys, "platform", "darwin"),
            patch.object(project.shutil, "which", return_value="/bin/tool"),
            patch.object(project.subprocess, "run", return_value=running),
        ):
            with self.assertRaisesRegex(ValueError, "cannot check"):
                project.ensure_closed(self.target)

    def test_cli_validation_failure_is_structured(self) -> None:
        output = io.StringIO()
        error = io.StringIO()
        with patch("sys.stdout", output), patch("sys.stderr", error):
            status = project.main(["validate", str(self.root / "missing.json")])
        self.assertEqual(status, 1)
        self.assertFalse(json.loads(output.getvalue())["ok"])
        self.assertIn("Camtasia project", error.getvalue())


if __name__ == "__main__":
    unittest.main()
