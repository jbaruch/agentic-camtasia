from __future__ import annotations

import copy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from test_animation_freezes import owner_document, RATE
from test_animations import visual
from test_behaviors import native, fixture as linked_fixture
from test_caption_stitches import parent, stitched
import behaviors
import effects
import project

KINDS = ("ScreenVMFile", "ScreenIMFile", "StitchedMedia")


def donor(kind):
    doc = owner_document(kind)
    owner = visual(doc)
    duration = (8 if kind == "StitchedMedia" else 4) * RATE
    owner.update(
        start=4 * RATE if kind == "ScreenIMFile" else 0,
        duration=duration,
        mediaStart=3504480000 if kind == "ScreenIMFile" else RATE,
        mediaDuration=1 if kind == "ScreenIMFile" else duration,
        scalar=1,
    )
    behavior = native("fade")
    behavior["metadata"].pop("effectIndex")
    behavior.update(start=0 if kind == "ScreenIMFile" else RATE, duration=duration)
    for phase in ("in", "out"):
        behavior[phase]["attributes"].update(
            suggestedDurationPerCharacter=RATE, offsetBetweenCharacters=35280000
        )
    owner["effects"] = [behavior]
    owner.setdefault("metadata", {})["effectApplied"] = "fade"
    return doc


def recipient(kind):
    doc = donor(kind)
    visual(doc)["effects"] = [dict(effectName="CursorHilight", opaque=["retain"])]
    visual(doc)["metadata"]["effectApplied"] = "CursorHilight"
    doc["sourceBin"][0]["opaqueProcessing"] = ["retain source processing"]
    project.scene_tracks(doc)[0].append(
        dict(
            trackIndex=1,
            medias=[
                dict(
                    id=90,
                    _type="AMFile",
                    start=0,
                    duration=1000,
                    mediaStart=0,
                    mediaDuration=1000,
                    scalar=1,
                    effects=[dict(effectName="Denoise", opaque=["retain audio"])],
                    parameters=dict(volume=0.7),
                )
            ],
        )
    )
    return doc


def linked_stitch_fixture(*, group=False):
    doc = stitched(skip=True, group=group)
    owner = parent(doc)
    owner.update(duration=5 * RATE, mediaDuration=5 * RATE)
    owner["parameters"]["smoothCursorAcrossEditDuration"] = 0
    owner["parameters"].pop("captions")
    for child, start, inpoint, duration in zip(owner["medias"], (0, 2), (0, 3), (2, 3)):
        for stream in (child, child["video"], child["audio"]):
            stream.update(
                start=start * RATE,
                duration=duration * RATE,
                mediaStart=inpoint * RATE,
                mediaDuration=duration * RATE,
            )
    behavior = native()
    behavior.pop("metadata")
    behavior["duration"] = owner["duration"]
    for phase in ("in", "out"):
        behavior[phase]["attributes"]["suggestedDurationPerCharacter"] = RATE
    owner["effects"] = [behavior]
    return doc


def frame_extension_fixture():
    doc = linked_stitch_fixture()
    owner = parent(doc)
    moving = owner["medias"][0]
    for stream in (moving, moving["video"], moving["audio"]):
        stream.update(start=0, duration=3 * RATE, mediaStart=0, mediaDuration=3 * RATE)
    moving["video"]["_type"] = "ScreenVMFile"
    owner["medias"] = [
        moving,
        dict(
            id=8,
            _type="ScreenIMFile",
            src=moving["video"]["src"],
            trackNumber=0,
            start=3 * RATE,
            duration=100 * RATE,
            mediaStart=3 * RATE - 23520000,
            mediaDuration=1,
            scalar=1,
            effects=[],
            animationTracks={},
        ),
    ]
    return doc


def split_moving(held, owner):
    first = owner["medias"][0]
    second = copy.deepcopy(first)
    second["id"] = 9
    for child, start in ((first, 0), (second, 3 * RATE // 2)):
        child["start"] = start
        for stream in (child, child["video"], child["audio"]):
            stream.update(mediaStart=start, duration=3 * RATE // 2, mediaDuration=3 * RATE // 2)
    owner["medias"].insert(1, second)


class LinkedStitchBehaviorTests(unittest.TestCase):
    def test_set_lengthens_fade_out_on_a_frame_extension(self):
        doc = frame_extension_fixture()
        expected = copy.deepcopy(doc)
        parent(expected)["effects"][0]["out"]["attributes"]["suggestedDurationPerCharacter"] = (
            2 * RATE
        )
        parent(expected)["metadata"]["default-Speed-fade"] = str(RATE)
        spec = dict(
            schema_version=1, phases={"out": {"attributes": {"suggestedDurationPerCharacter": 2}}}
        )
        self.assertEqual(behaviors.edit_behavior(doc, 3, "fade", spec), expected)

    def test_frame_extension_near_misses_refuse(self):
        spec = dict(
            schema_version=1, phases={"out": {"attributes": {"suggestedDurationPerCharacter": 2}}}
        )
        for name, change in {
            "held audio": lambda held, owner: held.update(audio=dict(_type="AMFile")),
            "other source": lambda held, owner: held.update(src=99),
            "parent past hold": lambda held, owner: held.update(duration=RATE),
            "wrong frame": lambda held, owner: held.update(mediaStart=3 * RATE),
            "moving type": lambda held, owner: owner["medias"][0]["video"].update(_type="VMFile"),
            "extra moving": split_moving,
        }.items():
            doc = frame_extension_fixture()
            owner = parent(doc)
            change(owner["medias"][-1], owner)
            before = copy.deepcopy(doc)
            with self.subTest(name), self.assertRaises(ValueError):
                behaviors.edit_behavior(doc, 3, "fade", spec)
            self.assertEqual(doc, before)

    def test_copy_phase_refuses_a_frame_extension(self):
        for dest, source in (
            (frame_extension_fixture(), frame_extension_fixture()),
            (linked_stitch_fixture(), frame_extension_fixture()),
        ):
            before = copy.deepcopy((dest, source))
            with self.assertRaisesRegex(ValueError, "use set"):
                behaviors.copy_phase(dest, 3, "fade", "out", source, 3)
            self.assertEqual((dest, source), before)

    def test_copy_each_phase_changes_only_the_parent_phase(self):
        for phase in ("in", "center", "out"):
            with self.subTest(phase=phase):
                dest, source = linked_stitch_fixture(), linked_stitch_fixture()
                native_phase = parent(source)["effects"][0][phase]
                native_phase["attributes"]["offsetBetweenCharacters"] = 35280000
                source_before, dest_before = copy.deepcopy((source, dest))
                expected = copy.deepcopy(dest)
                parent(expected)["effects"][0][phase] = copy.deepcopy(native_phase)
                result = behaviors.copy_phase(dest, 3, "fade", phase, source, 3)
                self.assertEqual(result, expected)
                self.assertEqual((source, dest), (source_before, dest_before))
                self.assertIsNone(effects.token_of(parent(result)["effects"][0]))

    def test_set_uses_parent_virtual_ticks_and_preserves_children(self):
        doc = linked_stitch_fixture()
        expected = copy.deepcopy(doc)
        owner = parent(expected)
        owner["effects"][0]["in"]["attributes"]["suggestedDurationPerCharacter"] = RATE // 2
        owner["metadata"]["default-Speed-fade"] = str(RATE)
        result = behaviors.edit_behavior(
            doc,
            3,
            "fade",
            dict(
                schema_version=1,
                phases={"in": {"attributes": {"suggestedDurationPerCharacter": "1/2"}}},
            ),
        )
        self.assertEqual(result, expected)

    def test_refuses_hidden_held_nested_mismatched_and_invalid_intervals(self):
        valid = linked_stitch_fixture()
        held, partial, shifted = (linked_stitch_fixture() for _ in range(3))
        parent(held)["medias"][1]["video"]["_type"] = "ScreenIMFile"
        parent(partial)["effects"][0]["duration"] -= RATE
        parent(shifted)["start"] += RATE
        for doc, clip_id, error in (
            (valid, 5, "stitched parent"),
            (held, 3, "same-source VMFile"),
            (linked_stitch_fixture(group=True), 3, "top-level"),
            (partial, 3, "virtual stitch clock"),
            (shifted, 3, "matching owner clocks"),
            (donor("StitchedMedia"), 3, "matching native phase owner"),
        ):
            before = copy.deepcopy((valid, doc))
            for src, src_id, dest, dest_id in (
                (valid, 3, doc, clip_id),
                (doc, clip_id, valid, 3),
            ):
                with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                    behaviors.copy_phase(dest, dest_id, "fade", "in", src, src_id)
            self.assertEqual((valid, doc), before)

    def test_add_and_remove_refuse_linked_stitch_parents(self):
        doc = linked_stitch_fixture()
        with self.assertRaisesRegex(ValueError, "copy-phase or set"):
            behaviors.add_behavior(doc, 3, doc, 3, "fade")
        with self.assertRaisesRegex(ValueError, "copy-phase or set"):
            behaviors.remove_behavior(doc, 3, "fade")


class RecordingBehaviorTests(unittest.TestCase):
    def test_complete_template_constructor_preserves_clock_origins_and_unrelated_payloads(self):
        for kind in KINDS:
            source, dest = donor(kind), recipient(kind)
            before = copy.deepcopy(source), copy.deepcopy(dest)
            result = behaviors.add_behavior(dest, 3, source, 3, "fade")
            expected = copy.deepcopy(dest)
            visual(expected)["effects"].append(copy.deepcopy(visual(source)["effects"][0]))
            visual(expected)["metadata"]["effectApplied"] = "fade"
            self.assertEqual(result, expected)
            behavior = visual(result)["effects"][-1]
            self.assertEqual(behavior["start"], 0 if kind == "ScreenIMFile" else 705600000)
            self.assertEqual(
                behavior["duration"], 5644800000 if kind == "StitchedMedia" else 2822400000
            )
            self.assertIsNone(effects.token_of(behavior))
            self.assertEqual((source, dest), before)

    def test_phase_tick_edit_retains_outer_origin_duration_and_native_reset_default(self):
        for kind in KINDS:
            doc = donor(kind)
            before = copy.deepcopy(doc)
            result = behaviors.edit_behavior(
                doc,
                3,
                "fade",
                dict(
                    schema_version=1,
                    phases={
                        "in": dict(attributes=dict(suggestedDurationPerCharacter=3)),
                        "out": dict(attributes=dict(offsetBetweenCharacters="1/4")),
                    },
                ),
            )
            expected = copy.deepcopy(doc)
            visual(expected)["effects"][0]["in"]["attributes"]["suggestedDurationPerCharacter"] = (
                2116800000
            )
            visual(expected)["effects"][0]["out"]["attributes"]["offsetBetweenCharacters"] = (
                176400000
            )
            visual(expected)["metadata"]["default-Speed-fade"] = "705600000"
            self.assertEqual(result, expected)
            self.assertEqual(doc, before)

    def test_bypass_removal_and_noop_preserve_cursor_children_audio_and_reset_metadata(self):
        for kind in KINDS:
            doc = donor(kind)
            visual(doc)["metadata"]["default-Speed-fade"] = "705600000"
            visual(doc)["effects"].append(dict(effectName="CursorHilight", opaque=["retain"]))
            before = copy.deepcopy(doc)
            result = behaviors.edit_behavior(doc, 3, "fade", dict(schema_version=1, bypassed=True))
            expected = copy.deepcopy(doc)
            visual(expected)["effects"][0]["bypassed"] = True
            self.assertEqual(result, expected)
            removed = behaviors.remove_behavior(result, 3, "fade")
            visual(expected)["effects"].pop(0)
            self.assertEqual(removed, expected)
            self.assertEqual(removed, behaviors.remove_behavior(removed, 3, "fade"))
            self.assertEqual(doc, before)

    def test_constructor_refuses_each_complete_clock_mismatch_without_mutation(self):
        for kind in KINDS:
            source = donor(kind)
            for field in effects.CLOCK_FIELDS:
                dest = recipient(kind)
                visual(dest)[field] = 123456
                before = copy.deepcopy(source), copy.deepcopy(dest)
                with (
                    self.subTest(kind=kind, field=field),
                    self.assertRaisesRegex(ValueError, "clocks"),
                ):
                    behaviors.add_behavior(dest, 3, source, 3, "fade")
                self.assertEqual((source, dest), before)

    def test_linked_held_and_stitched_donors_recipients_and_lifecycle_require_native_mirrors(self):
        for kind in ("ScreenIMFile", "StitchedMedia"):
            linked = linked_fixture(True)
            linked["editRate"] = RATE
            project.scene_tracks(linked)[0][0]["medias"][0]["video"]["_type"] = kind
            before = copy.deepcopy(linked)
            for clip in (3, 10):
                for call in (
                    lambda: behaviors.add_behavior(recipient(kind), 3, linked, clip, "fade"),
                    lambda: behaviors.add_behavior(linked, clip, donor(kind), 3, "fade"),
                    lambda: behaviors.edit_behavior(
                        linked, clip, "fade", dict(schema_version=1, bypassed=True)
                    ),
                    lambda: behaviors.remove_behavior(linked, clip, "fade"),
                ):
                    with self.assertRaisesRegex(ValueError, "linked recording"):
                        call()
            self.assertEqual(linked, before)

    def test_hidden_stitched_children_refuse_donors_recipients_and_lifecycle_without_mutation(self):
        for kind, child_id in (("ScreenVMFile", 4), ("ScreenIMFile", 5)):
            hidden = donor("StitchedMedia")
            children = visual(hidden)["medias"]
            index = child_id - 4
            child = copy.deepcopy(visual(donor(kind)))
            child["id"] = child_id
            children[index] = child
            source, dest = donor(kind), recipient(kind)
            before = copy.deepcopy((hidden, source, dest))
            for call in (
                lambda: behaviors.add_behavior(hidden, child_id, source, 3, "fade"),
                lambda: behaviors.add_behavior(dest, 3, hidden, child_id, "fade"),
                lambda: behaviors.edit_behavior(
                    hidden, child_id, "fade", dict(schema_version=1, bypassed=True)
                ),
                lambda: behaviors.remove_behavior(hidden, child_id, "fade"),
            ):
                with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "stitched parent"):
                    call()
                self.assertEqual((hidden, source, dest), before)
            child["effects"] = []
            before_absent = copy.deepcopy(hidden)
            with self.assertRaisesRegex(ValueError, "stitched parent"):
                behaviors.remove_behavior(hidden, child_id, "fade")
            self.assertEqual(hidden, before_absent)

    def test_other_owners_builds_and_cross_kind_templates_remain_refused(self):
        for kind in KINDS:
            doc = donor(kind)
            doc["version"] = "9.0"
            before = copy.deepcopy(doc)
            for call in (
                lambda: behaviors.edit_behavior(
                    doc, 3, "fade", dict(schema_version=1, bypassed=True)
                ),
                lambda: behaviors.remove_behavior(doc, 3, "fade"),
            ):
                with self.assertRaisesRegex(ValueError, "verified.*format-10"):
                    call()
            self.assertEqual(doc, before)
            dest = recipient(kind)
            visual(dest)["_type"] = "PlaceholderMedia"
            with self.assertRaisesRegex(ValueError, "verified"):
                behaviors.add_behavior(dest, 3, donor(kind), 3, "fade")
            other = recipient("ScreenIMFile" if kind != "ScreenIMFile" else "ScreenVMFile")
            with self.assertRaisesRegex(ValueError, "matching native visual owner"):
                behaviors.add_behavior(other, 3, donor(kind), 3, "fade")

    def test_duplicate_direct_identity_and_conflicting_reset_metadata_are_not_guessed(self):
        for kind in KINDS:
            source = donor(kind)
            with self.assertRaisesRegex(ValueError, "unique native effectIndex"):
                behaviors.add_behavior(source, 3, source, 3, "fade")
            visual(source)["metadata"]["default-Speed-fade"] = "705600000"
            dest = recipient(kind)
            visual(dest)["metadata"]["default-Speed-fade"] = "different"
            before = copy.deepcopy(source), copy.deepcopy(dest)
            with self.assertRaisesRegex(ValueError, "reset metadata"):
                behaviors.add_behavior(dest, 3, source, 3, "fade")
            self.assertEqual((source, dest), before)

    def test_cli_construction_phase_edit_bypass_and_removal_preserve_sources(self):
        for kind in KINDS:
            with tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                source, dest, added, edited, removed, spec = [
                    root / name
                    for name in (
                        "source.json",
                        "dest.json",
                        "added.json",
                        "edited.json",
                        "removed.json",
                        "spec.json",
                    )
                ]
                source.write_bytes(project.encode_document(donor(kind)))
                dest.write_bytes(project.encode_document(recipient(kind)))
                before = source.read_bytes(), dest.read_bytes()
                common = ["--clip-id", "3", "--behavior", "fade"]
                command = [
                    "add",
                    str(dest),
                    *common,
                    "--template-project",
                    str(source),
                    "--template-clip-id",
                    "3",
                    "--output",
                    str(added),
                ]
                for written in (True, False):
                    with patch("sys.stdout", new_callable=io.StringIO) as stdout:
                        self.assertEqual(behaviors.main(command), 0)
                    report = json.loads(stdout.getvalue())
                    self.assertEqual(report["written"], written)
                    self.assertFalse(report["nativeVerified"])
                spec.write_text(
                    json.dumps(
                        dict(
                            schema_version=1,
                            phases={"in": dict(attributes=dict(suggestedDurationPerCharacter=3))},
                            bypassed=True,
                        )
                    )
                )
                with patch("sys.stdout", new_callable=io.StringIO):
                    self.assertEqual(
                        behaviors.main(
                            [
                                "set",
                                str(added),
                                *common,
                                "--spec",
                                str(spec),
                                "--output",
                                str(edited),
                            ]
                        ),
                        0,
                    )
                    self.assertEqual(
                        behaviors.main(["remove", str(edited), *common, "--output", str(removed)]),
                        0,
                    )
                result = project.load(removed)[0]
                expected = recipient(kind)
                visual(expected)["metadata"].update(
                    effectApplied="fade", **{"default-Speed-fade": "705600000"}
                )
                self.assertEqual(result, expected)
                self.assertEqual((source.read_bytes(), dest.read_bytes()), before)


if __name__ == "__main__":
    unittest.main()
