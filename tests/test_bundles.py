from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import copy
import io
import json
import os
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
import zipfile

from test_captions import fixture
from test_lottie_images import png
from test_native_lua import donor_document
from test_svg_images import svg, uri
import bundles
import export
import project


class TemplateTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.template = self.root / "Installed template"
        self.template.mkdir()
        self.definition = self.template / "ID.tsctemplate"
        self.output = self.root / "New.cmproj"
        self.doc = fixture("audio")
        self.doc["authoringClientName"] = {"platform": "Windows", "version": "2026.0.0"}
        self.doc["sourceBin"][0]["src"] = r".\source.wav"
        other = copy.deepcopy(self.doc["sourceBin"][0])
        other.update(id=9, src="./nested/SOURCE.wav")
        self.doc["sourceBin"].append(other)
        self.save()
        (self.template / "templateInfo.json").write_text('{"Id":"ID","Name":"Starter template"}')
        (self.template / "ID_Template_Preview.png").write_bytes(b"preview")
        (self.template / "source.wav").write_bytes(b"audio")
        (self.template / "nested").mkdir()
        (self.template / "nested/source.wav").write_bytes(b"support")
        (self.template / "extra.txt").write_bytes(b"unreferenced companion")

    def save(self):
        self.definition.write_bytes(project.encode_document(self.doc).replace(b"\n", b"\r\n"))

    def archive(self, member=None):
        path = self.root / "Package.camtemplate"
        with zipfile.ZipFile(path, "w") as archive:
            for source in sorted(self.template.rglob("*")):
                archive.write(source, source.relative_to(self.template))
            if member is not None:
                archive.writestr(member, b"unsafe")
        return path

    def command(self, source=None, output=None):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            result = bundles.main(
                ["template", str(source or self.template), "--output", str(output or self.output)]
            )
        return result, stdout.getvalue(), stderr.getvalue()

    def test_installed_and_zipped_templates_produce_independent_new_bundles(self):
        archive = self.archive()
        before = bundles.tree(self.template)
        zip_bytes = archive.read_bytes()
        expected = copy.deepcopy(self.doc)
        expected["sourceBin"][0]["src"] = "./media/source.wav"
        expected["sourceBin"][1]["src"] = "./media/nested/source.wav"
        for index, source in enumerate((self.template, archive)):
            with self.subTest(source=source):
                output = self.root / f"Project-{index}.cmproj"
                result, stdout, stderr = self.command(source, output)
                self.assertEqual((result, stderr), (0, ""))
                candidate, raw = project.load(output)
                report = json.loads(stdout)
                self.assertTrue(report["ok"])
                self.assertFalse(report["nativeVerified"])
                self.assertEqual(report["output"], str(output))
                self.assertEqual(report["candidateSha256"], project.digest(raw))
                self.assertEqual(
                    json.loads((output / ".agentic-template.json").read_text()),
                    {
                        "schema_version": 1,
                        "Id": "ID",
                        "Name": "Starter template",
                        "projectSha256": project.digest(raw),
                    },
                )
                self.assertEqual(candidate, expected)
                self.assertTrue(project.validate(candidate, output)["ok"])
                self.assertEqual(
                    {
                        file.relative_to(output / "media").as_posix(): file.read_bytes()
                        for file in (output / "media").rglob("*")
                        if file.is_file()
                    },
                    {
                        "source.wav": b"audio",
                        "nested/source.wav": b"support",
                        "extra.txt": b"unreferenced companion",
                    },
                )
                (output / "media/source.wav").write_bytes(b"changed copy")
        self.assertEqual(bundles.tree(self.template), before)
        self.assertEqual(archive.read_bytes(), zip_bytes)

    def test_nested_svg_reference_resolves_in_staged_bundle(self):
        vector = svg(b"../images/pic.png")
        image = png()
        (self.template / "nested/vector.svg").write_bytes(vector)
        (self.template / "images").mkdir()
        (self.template / "images/pic.png").write_bytes(image)
        self.doc["sourceBin"][1]["src"] = "./nested/vector.svg"
        self.save()

        result, _, stderr = self.command()
        self.assertEqual((result, stderr), (0, ""))
        candidate, _ = project.load(self.output)
        src = candidate["sourceBin"][1]["src"]
        self.assertEqual(src, "./media/nested/vector.svg")
        staged_svg = self.output / src
        self.assertEqual(staged_svg.read_bytes(), vector)
        element = ElementTree.fromstring(staged_svg.read_bytes()).find(
            ".//{http://www.w3.org/2000/svg}image"
        )
        assert element is not None
        href = element.attrib["{http://www.w3.org/1999/xlink}href"]
        self.assertEqual((staged_svg.parent / href).read_bytes(), image)

    def assert_refusal(self, message, source=None):
        result, stdout, stderr = self.command(source)
        self.assertEqual((result, stdout), (1, ""))
        self.assertIn(message, json.loads(stderr)["error"])
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob(".camtasia-template-*")), [])

    def test_zip_escaping_paths_are_refused(self):
        for name in (
            "../outside.wav",
            "nested/../outside.wav",
            r"nested\..\outside.wav",
            "/outside.wav",
            r"C:\outside.wav",
            r"\outside.wav",
        ):
            with self.subTest(name=name):
                self.assert_refusal("unsafe template path", self.archive(name))

    def test_invalid_sources_publish_nothing(self):
        for src, message in (
            ("https://example.invalid/source.wav", "unsafe template path"),
            ("file:/source.wav", "unsafe template path"),
            ("/source.wav", "unsafe template path"),
            (r"C:\source.wav", "unsafe template path"),
            (r"\\server\share\source.wav", "unsafe template path"),
            ("./missing.wav", "missing template companion"),
        ):
            with self.subTest(src=src):
                self.doc["sourceBin"][1]["src"] = src
                self.save()
                self.assert_refusal(message)

    def test_other_project_formats_are_refused(self):
        self.doc["version"] = "9.0"
        self.save()
        self.assert_refusal("select a format 10.0 template")

    def test_validation_errors_refuse_publication(self):
        self.doc["sourceBin"][1]["id"] = self.doc["sourceBin"][0]["id"]
        self.save()
        self.assert_refusal("/sourceBin/1/id: missing, noninteger, or duplicate source ID")

    def test_source_does_not_match_a_companion_in_another_directory(self):
        self.doc["sourceBin"][0]["src"] = r".\missing\source.wav"
        self.save()
        self.assert_refusal("missing template companion 'missing/source.wav'")

    def test_multiple_definitions_are_refused(self):
        (self.template / "second.tsctemplate").write_bytes(self.definition.read_bytes())
        self.assert_refusal("exactly one")

    def test_existing_output_is_preserved(self):
        self.output.mkdir()
        inode = self.output.stat().st_ino
        result, stdout, stderr = self.command()
        self.assertEqual((result, stdout), (1, ""))
        self.assertIn("output already exists", json.loads(stderr)["error"])
        self.assertEqual(self.output.stat().st_ino, inode)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_zip_output_inside_an_existing_project_bundle_is_refused(self):
        project_bundle = self.root / "Existing.CMPROJ"
        nested = project_bundle / "media"
        nested.mkdir(parents=True)
        alias = self.root / "alias"
        alias.symlink_to(nested, target_is_directory=True)
        archive = self.archive()
        before = bundles.tree(project_bundle)
        for parent in (project_bundle, nested, alias):
            with self.subTest(parent=parent):
                result, stdout, stderr = self.command(archive, parent / self.output.name)
                self.assertEqual((result, stdout), (1, ""))
                self.assertIn("outside existing .cmproj bundles", json.loads(stderr)["error"])
                self.assertEqual(bundles.tree(project_bundle), before)

    def test_output_created_during_staging_is_preserved(self):
        copy_file = bundles.copy_snapshot
        original_output = []

        def copy_and_create(source, target, expected):
            copy_file(source, target, expected)
            if not original_output:
                self.output.mkdir()
                original_output.append(self.output.stat().st_ino)

        with patch.object(bundles, "copy_snapshot", side_effect=copy_and_create):
            result, stdout, stderr = self.command()
        self.assertEqual((result, stdout), (1, ""))
        self.assertIn("output already exists", json.loads(stderr)["error"])
        self.assertEqual(self.output.stat().st_ino, original_output[0])
        self.assertEqual(list(self.output.iterdir()), [])
        self.assertEqual(list(self.root.glob(".camtasia-template-*")), [])


class BundleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.source = self.root / "Original.cmproj"
        (self.source / "media").mkdir(parents=True)
        (self.source / "empty").mkdir()
        (self.source / "media/source.wav").write_bytes(b"fixed audio source\x00" * 100)
        (self.source / "companion.bin").write_bytes(b"unknown companion\x00")
        (self.source / "companion.bin").chmod(0o640)
        self.doc = fixture("audio")
        self.doc["sourceBin"][0]["src"] = "./media/source.wav"
        self.output = self.root / "Candidate.cmproj"
        self.save()
        self.closed = patch.object(project, "ensure_closed")
        self.closed.start()
        self.addCleanup(self.closed.stop)

    def save(self):
        self.raw = project.encode_document(self.doc)
        (self.source / "project.tscproj").write_bytes(self.raw)
        self.expected = project.digest(self.raw)

    def stage(self, **changes):
        return bundles.stage_bundle(
            changes.get("source", self.source),
            changes.get("output", self.output),
            changes.get("expected", self.expected),
            changes.get("selected", [1]),
            expected_svg=changes.get("expected_svg"),
        )

    def external(self, folder="outside", content=b"external bytes"):
        parent = self.root / folder
        parent.mkdir()
        path = parent / "日本語 audio.wav"
        path.write_bytes(content)
        return path

    def run_asset(self, output, *, name="Editable", expected=None, clip_ids=()):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = bundles.main(
                [
                    "asset",
                    str(self.source),
                    "--expected-sha256",
                    self.expected if expected is None else expected,
                    "--name",
                    name,
                    "--output",
                    str(output),
                    *(arg for cid in clip_ids for arg in ("--clip-id", str(cid))),
                ]
            )
        return code, stdout.getvalue(), stderr.getvalue()

    def test_asset_copies_sources_and_retains_only_asset_fields(self):
        external = self.external(content=b"external media").with_name("SOURCE.wav")
        external.write_bytes(b"external media")
        other = copy.deepcopy(self.doc["sourceBin"][0])
        other.update(id=9, src=str(external), future={"retain": True})
        self.doc["sourceBin"].append(other)
        self.doc["sourceBin"][0]["sourceTracks"][1]["integratedLUFS"] = project.native_float(
            project.NATIVE_LUFS_LITERAL
        )
        self.save()
        output = self.root / "staged.asset"
        code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stderr), (0, ""))
        assetproj = output / "Editable.assetproj"
        asset, _ = project.load(assetproj)
        entries = copy.deepcopy(self.doc["sourceBin"])
        for entry, actual in zip(entries, asset["sourceBin"], strict=True):
            self.assertTrue(actual["src"].startswith("./"))
            self.assertEqual(Path(actual["src"]).parts, (Path(actual["src"]).name,))
            entry["src"] = actual["src"]
        self.assertEqual(
            asset,
            {
                **{
                    key: self.doc[key]
                    for key in ("width", "height", "version", "editRate", "timeline")
                },
                "ident": "Editable",
                "clientName": "Camtasia",
                "sourceBin": entries,
                "duration": 0,
            },
        )
        self.assertNotEqual(entries[0]["src"].casefold(), entries[1]["src"].casefold())
        media = [(self.source / "media/source.wav").read_bytes(), external.read_bytes()]
        self.assertEqual(
            json.loads(stdout),
            dict(
                ok=True,
                asset=str(output),
                assetproj=str(assetproj),
                sources=[
                    dict(sourceId=entry["id"], path=entry["src"], sha256=project.digest(content))
                    for entry, content in zip(entries, media, strict=True)
                ],
            ),
        )
        self.assertEqual([(output / entry["src"]).read_bytes() for entry in entries], media)
        self.assertEqual(set(output.iterdir()), {assetproj, *(output / e["src"] for e in entries)})
        self.assertEqual((self.source / "project.tscproj").read_bytes(), self.raw)

    def test_asset_allows_source_free_callout(self):
        self.doc = donor_document("callout")
        self.save()
        output = self.root / "source-free.asset"
        code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stderr), (0, ""))
        self.assertEqual(json.loads(stdout)["sources"], [])
        asset, _ = project.load(output / "Editable.assetproj")
        self.assertEqual(asset["sourceBin"], [])
        self.assertEqual(asset["timeline"], self.doc["timeline"])
        self.assertEqual(list(output.iterdir()), [output / "Editable.assetproj"])

    def test_asset_selection_preserves_lane_and_nested_clocks_and_copies_only_used_sources(self):
        self.doc = donor_document("callout")
        original = fixture("linked")
        linked = project.scene_tracks(original)[0][0]["medias"][0]
        del linked["audio"]["parameters"]["captions"]
        for member in (linked, linked["audio"], linked["video"]):
            member["start"] = 40
        audio = dict(linked["audio"], id=6, src=8, start=0, duration=15)
        stitched = dict(
            id=7,
            _type="StitchedMedia",
            start=10,
            duration=30,
            medias=[audio, dict(audio, id=11, start=15, mediaStart=15)],
        )
        group = dict(
            id=9,
            _type="Group",
            start=60,
            duration=70,
            tracks=[dict(trackIndex=0, medias=[stitched])],
        )
        tracks = project.scene_tracks(self.doc)[0]
        for index, track in enumerate(tracks):
            track["trackIndex"] = index
        tracks[0]["medias"] = [linked]
        tracks[2]["medias"].append(group)
        self.doc["sourceBin"] = [
            dict(id=1, src="./media/source.wav"),
            dict(id=8, src="./media/nested.wav"),
            dict(id=10, src="./missing-unused.wav"),
        ]
        (self.source / "media/nested.wav").write_bytes(b"nested audio")
        self.save()
        output = self.root / "selection.asset"

        code, stdout, stderr = self.run_asset(output, clip_ids=(9, 3))

        self.assertEqual((code, stderr), (0, ""))
        asset, _ = project.load(output / "Editable.assetproj")
        lanes = project.scene_tracks(asset)[0]
        self.assertEqual([lane["trackIndex"] for lane in lanes], [0, 1, 2])
        self.assertEqual(lanes[1]["medias"], [])
        rebased_linked = lanes[0]["medias"][0]
        self.assertEqual(
            rebased_linked,
            dict(
                linked,
                start=0,
                audio=dict(linked["audio"], start=0),
                video=dict(linked["video"], start=0),
            ),
        )
        self.assertEqual(lanes[2]["medias"], [dict(group, start=20)])
        self.assertEqual([entry["id"] for entry in asset["sourceBin"]], [1, 8])
        self.assertEqual([row["sourceId"] for row in json.loads(stdout)["sources"]], [1, 8])
        self.assertEqual((output / "nested.wav").read_bytes(), b"nested audio")
        self.assertEqual(
            (output / "source.wav").read_bytes(), (self.source / "media/source.wav").read_bytes()
        )
        self.assertEqual((self.source / "project.tscproj").read_bytes(), self.raw)

    def test_asset_selection_keeps_closed_transition_and_drops_unselected_transition(self):
        self.doc = donor_document("callout")
        lane = project.scene_tracks(self.doc)[0][2]
        clip = lane["medias"][0]
        duration = clip["duration"]
        lane["medias"] += [dict(clip, id=cid, start=cid * duration) for cid in (3, 4)]
        kept = dict(leftMedia=3, rightMedia=4, duration=1)
        lane["transitions"] = [dict(rightMedia=2, duration=1), kept]
        self.save()
        output = self.root / "selection.asset"
        code, _, stderr = self.run_asset(output, clip_ids=(3, 4))
        self.assertEqual((code, stderr), (0, ""))
        asset, _ = project.load(output / "Editable.assetproj")
        lane = project.scene_tracks(asset)[0][2]
        self.assertEqual(lane["transitions"], [kept])
        self.assertEqual([clip["start"] for clip in lane["medias"]], [0, duration])

    def test_asset_selection_refuses_invalid_ids_and_dependencies(self):
        for case, ids, error in (
            ("unknown", (99,), "is unknown"),
            ("nested", (5,), "is nested"),
            ("transition", (2,), "transition boundary"),
            ("one-sided transition", (2,), "transition boundary"),
            ("captions", (2,), "captions"),
            ("marker", (2,), "markers"),
            ("animation", (2,), "animation"),
            ("linked", (2,), "linked clip groups"),
            ("dangling source", (2,), "dangling source ID"),
        ):
            with self.subTest(case=case):
                self.doc = donor_document("callout")
                lane = project.scene_tracks(self.doc)[0][2]
                kept = lane["medias"][0]
                removed = dict(copy.deepcopy(kept), id=3, start=kept["duration"])
                lane["medias"].append(removed)
                if case == "nested":
                    removed.update(_type="Group", tracks=[dict(medias=[dict(kept, id=5)])])
                elif case in ("transition", "one-sided transition"):
                    transition = dict(leftMedia=2, duration=1)
                    if case == "transition":
                        transition["rightMedia"] = 3
                    lane["transitions"] = [transition]
                elif case in ("captions", "marker"):
                    key = "captions" if case == "captions" else "toc"
                    removed["parameters"][key] = dict(keyframes=[dict(time=0, value="cue")])
                elif case == "animation":
                    removed["animationTracks"] = dict(visual=[dict(start=0, duration=1)])
                elif case == "linked":
                    kept["metadata"] = removed["metadata"] = dict(linkGroup=4)
                elif case == "dangling source":
                    kept["src"] = 99
                self.save()
                output = self.root / "refused.asset"
                code, stdout, stderr = self.run_asset(output, clip_ids=ids)
                self.assertEqual((code, stdout), (1, ""))
                self.assertIn(error, json.loads(stderr)["error"])
                self.assertFalse(output.exists())

    def test_asset_refuses_invalid_timeline(self):
        output = self.root / "refused.asset"
        for case, error in (
            ("missing scene track", "timeline.sceneTrack"),
            ("multiple scenes", "with one scene"),
            ("no clips", "no timed clips"),
            ("malformed lane", "list of clip objects"),
            ("invalid duration", "positive durations"),
            ("invalid edit rate", "positive edit rate"),
        ):
            with self.subTest(case=case):
                self.doc = donor_document("callout")
                scenes = self.doc["timeline"]["sceneTrack"]["scenes"]
                lane = scenes[0]["csml"]["tracks"][2]
                if case == "missing scene track":
                    del self.doc["timeline"]["sceneTrack"]
                elif case == "multiple scenes":
                    scenes.append(copy.deepcopy(scenes[0]))
                elif case == "no clips":
                    lane["medias"].clear()
                elif case == "malformed lane":
                    lane["medias"] = [None]
                elif case == "invalid duration":
                    lane["medias"][0]["duration"] = 0
                else:
                    self.doc["editRate"] = 0
                self.save()
                code, stdout, stderr = self.run_asset(output)
                self.assertEqual((code, stdout), (1, ""))
                self.assertIn(error, json.loads(stderr)["error"])
                self.assertFalse(output.exists())

    def test_asset_refuses_unresolved_sources(self):
        output = self.root / "refused.asset"
        for src in (
            "https://example.invalid/media.wav",
            "./missing.wav",
            r"C:\\media.wav",
            "./media",
        ):
            with self.subTest(src=src):
                self.doc["sourceBin"][0]["src"] = src
                self.save()
                code, stdout, stderr = self.run_asset(output)
                self.assertEqual((code, stdout), (1, ""))
                self.assertIn("relink", json.loads(stderr)["error"])
                self.assertFalse(output.exists())

    def test_asset_refuses_stale_hash_open_project_unsafe_name_and_existing_output(self):
        output = self.root / "refused.asset"
        for changes, message in (
            (dict(expected="0" * 64), "project changed"),
            (dict(name="../escape"), "asset name"),
        ):
            with self.subTest(changes=changes):
                code, stdout, stderr = self.run_asset(output, **changes)
                self.assertEqual((code, stdout), (1, ""))
                self.assertIn(message, json.loads(stderr)["error"])
                self.assertFalse(output.exists())
        with patch.object(project, "ensure_closed", side_effect=ValueError("project is open")):
            code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stdout), (1, ""))
        self.assertIn("project is open", json.loads(stderr)["error"])
        self.assertFalse(output.exists())
        output.mkdir()
        (output / "keep").write_bytes(b"keep")
        code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stdout), (1, ""))
        self.assertIn("already exists", json.loads(stderr)["error"])
        self.assertEqual(list(output.iterdir()), [output / "keep"])
        self.assertEqual((output / "keep").read_bytes(), b"keep")

    def test_asset_refuses_output_inside_installed_library(self):
        library = self.root / "Library"
        output = library / "User Libraries" / "Default" / "Editable.asset"
        output.parent.mkdir(parents=True)
        alias = self.root / "library-alias"
        alias.symlink_to(library, target_is_directory=True)
        paths = [output, alias / "User Libraries" / "Default" / "Editable.asset"]
        upper = self.root / "LIBRARY" / "User Libraries" / "Default" / "Editable.asset"
        # Default macOS volumes are case-insensitive; resolve() keeps the caller's spelling.
        if upper.parent.exists():
            paths.append(upper)
        for path in paths:
            with self.subTest(path=path), patch.object(bundles, "CAMTASIA_LIBRARY_ROOT", library):
                code, stdout, stderr = self.run_asset(path)
                self.assertEqual((code, stdout), (1, ""))
                self.assertIn("installed Library", json.loads(stderr)["error"])
                self.assertEqual(list(output.parent.iterdir()), [])

    def test_asset_cleans_up_after_copy_failure(self):
        output = self.root / "refused.asset"
        before = set(self.root.iterdir())
        with patch.object(bundles, "copy_snapshot", side_effect=OSError("copy failed")):
            code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stdout), (1, ""))
        self.assertIn("copy failed", json.loads(stderr)["error"])
        self.assertEqual(set(self.root.iterdir()), before)

    def test_asset_interrupted_at_publication_leaves_no_output(self):
        output = self.root / "interrupted.asset"
        before = set(self.root.iterdir())

        def interrupt(temporary, destination):
            self.assertTrue((temporary / "Editable.assetproj").is_file())
            self.assertFalse(destination.exists())
            raise KeyboardInterrupt

        with (
            patch.object(bundles, "publish_asset", side_effect=interrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.run_asset(output)
        self.assertEqual(set(self.root.iterdir()), before)

    def test_asset_refuses_to_replace_a_concurrently_created_empty_output(self):
        output = self.root / "occupied.asset"
        before = set(self.root.iterdir())
        publish = bundles.publish_asset
        occupied = []

        def create_output_then_publish(temporary, destination):
            destination.mkdir()
            occupied.append(destination.stat().st_ino)
            publish(temporary, destination)

        with patch.object(bundles, "publish_asset", side_effect=create_output_then_publish):
            code, stdout, stderr = self.run_asset(output)
        self.assertEqual((code, stdout), (1, ""))
        self.assertIn("already exists", json.loads(stderr)["error"])
        self.assertEqual(output.stat().st_ino, occupied[0])
        self.assertEqual(list(output.iterdir()), [])
        self.assertEqual(set(self.root.iterdir()), before | {output})

    def test_complete_bundle_preserves_unknown_companions_modes_and_internal_references(self):
        before = bundles.tree(self.source)
        report = self.stage()
        self.assertTrue(report["written"])
        self.assertFalse(report["nativeVerified"])
        self.assertEqual(project.load(self.output)[0], self.doc)
        self.assertEqual(bundles.tree(self.output), before)
        self.assertEqual(bundles.tree(self.source), before)
        self.assertTrue(report["destination"]["allSourcesBundled"])
        for name in before[1]:
            self.assertNotEqual(
                (self.source / name).stat().st_ino, (self.output / name).stat().st_ino
            )
            self.assertEqual((self.output / name).stat().st_nlink, 1)

    def test_external_basename_collisions_get_distinct_relative_slots_without_changing_payload(
        self,
    ):
        first, second = self.external("one", b"first"), self.external("two", b"second")
        self.doc["sourceBin"][0]["src"] = str(first)
        other = copy.deepcopy(self.doc["sourceBin"][0])
        other.update(id=9, src=str(second), future={"retain": True})
        self.doc["sourceBin"].append(other)
        (self.source / "media-packed").mkdir()
        (self.source / "media-packed/retain.txt").write_bytes(b"do not replace")
        self.save()
        report = self.stage(selected=[1, 9])
        candidate = project.load(self.output)[0]
        expected = copy.deepcopy(self.doc)
        for entry in expected["sourceBin"]:
            entry["src"] = f"./media-packed-1/source-{entry['id']}/日本語 audio.wav"
        self.assertEqual(candidate, expected)
        self.assertEqual(
            [Path(self.output / e["src"]).read_bytes() for e in candidate["sourceBin"]],
            [b"first", b"second"],
        )
        self.assertEqual((self.output / "media-packed/retain.txt").read_bytes(), b"do not replace")
        self.assertEqual((self.source / "project.tscproj").read_bytes(), self.raw)
        self.assertTrue(report["destination"]["allSourcesBundled"])

    def test_external_symlinks_and_hardlinks_become_regular_independent_files(self):
        external = self.external()
        alias = external.with_name("linked.wav")
        os.link(external, alias)
        link = external.with_name("selected.wav")
        link.symlink_to(alias)
        self.doc["sourceBin"][0]["src"] = str(link)
        os.link(self.source / "companion.bin", self.source / "hard-companion.bin")
        self.save()
        inspected = bundles.inspect_bundle(self.source)[2]
        row = inspected["sources"]["sources"][0]
        self.assertTrue(row["symlink"])
        self.assertEqual(row["hardLinkCount"], 2)
        self.stage()
        entry = project.load(self.output)[0]["sourceBin"][0]
        copied = self.output / entry["src"]
        self.assertFalse(copied.is_symlink())
        self.assertEqual(copied.stat().st_nlink, 1)
        self.assertEqual(copied.name, "selected.wav")
        copied.write_bytes(b"independent edit")
        (self.output / "companion.bin").write_bytes(b"independent companion edit")
        self.assertEqual(external.read_bytes(), b"external bytes")
        self.assertEqual((self.source / "companion.bin").read_bytes(), b"unknown companion\x00")
        self.assertEqual(
            (self.output / "hard-companion.bin").read_bytes(), b"unknown companion\x00"
        )

    def use_svg(self, raw):
        source = self.source / "media/art.svg"
        source.write_bytes(raw)
        self.doc["sourceBin"][0]["src"] = "./media/art.svg"
        self.save()
        return source

    def test_absolute_svg_pngs_survive_bundle_relocation_with_originals_withheld(self):
        absolute = self.root / "photo.png"
        file_uri = self.root / "encoded space.PNG"
        for image in (absolute, file_uri):
            image.write_bytes(png())
        href = file_uri.as_uri().replace("file:", "FILE:", 1).encode()
        raw = svg(os.fsencode(absolute)).replace(
            b"</s:svg>", b'<s:image href="' + href + b'" width="2" height="2"/></s:svg>'
        )
        original = self.use_svg(raw)
        original.chmod(0o600)
        reviewed = bundles.inspect_bundle(self.source)[2]
        expected_svg = reviewed["svgDependenciesSha256"]
        args = [
            "stage",
            str(self.source),
            "--expected-sha256",
            self.expected,
            "--copy-source",
            "1",
            "--output",
            str(self.output),
        ]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(bundles.main(args), 1)
            self.assertIn("--expected-svg-sha256", json.loads(err.getvalue())["error"])
            self.assertFalse(self.output.exists())
            self.assertEqual(bundles.main(args + ["--expected-svg-sha256", expected_svg]), 0)
        report = json.loads(out.getvalue())
        self.assertFalse(self.stage(expected_svg=expected_svg)["written"])
        pngs = report["sources"]["sources"][0]["svgPngs"]
        self.assertEqual([row["path"] for row in pngs], [str(absolute), str(file_uri)])
        self.assertEqual([row["sha256"] for row in pngs], [project.digest(png())] * 2)
        self.assertEqual(original.read_bytes(), raw)
        self.assertEqual((self.source / "project.tscproj").read_bytes(), self.raw)

        moved = self.root / "Relocated.cmproj"
        self.output.rename(moved)
        for image in (absolute, file_uri):
            image.rename(image.with_suffix(".withheld"))
        candidate, _ = project.load(moved)
        entry = candidate["sourceBin"][0]
        self.assertEqual(entry["src"], "./media-packed/source-1/art.svg")
        expected = copy.deepcopy(self.doc)
        expected["sourceBin"][0]["src"] = entry["src"]
        self.assertEqual(candidate, expected)
        self.assertEqual(
            (moved / entry["src"]).read_bytes(),
            raw.replace(os.fsencode(absolute), uri()).replace(href, uri()),
        )
        self.assertEqual((moved / "media/art.svg").read_bytes(), raw)
        self.assertEqual(stat.S_IMODE((moved / entry["src"]).stat().st_mode), 0o600)
        export.check_source_files(candidate, moved)

    def test_missing_invalid_or_ambiguous_svg_png_refuses_without_publishing(self):
        image = self.root / "photo.png"
        href = os.fsencode(image)
        self.use_svg(svg(href))
        with self.assertRaisesRegex(ValueError, r"art.svg: SVG image 0 missing PNG.*photo.png"):
            self.stage()
        image.write_bytes(b"invalid PNG")
        reviewed = bundles.inspect_bundle(self.source)[2]
        with self.assertRaisesRegex(ValueError, r"art.svg: cannot embed SVG PNGs: .*PNG signature"):
            self.stage(expected_svg=reviewed["svgDependenciesSha256"])
        image.write_bytes(png())
        self.use_svg(svg(href, attributes=b'href="other.png"'))
        reviewed = bundles.inspect_bundle(self.source)[2]
        with self.assertRaisesRegex(ValueError, r"art.svg: cannot embed SVG PNGs: .*unambiguous"):
            self.stage(expected_svg=reviewed["svgDependenciesSha256"])
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_changed_svg_png_refuses_without_publishing(self):
        image = self.root / "photo.png"
        image.write_bytes(png())
        self.use_svg(svg(os.fsencode(image)))
        reviewed = bundles.inspect_bundle(self.source)[2]
        copy_snapshot = bundles.copy_snapshot

        def change_image(source, output, expected):
            copy_snapshot(source, output, expected)
            if source.name == "art.svg":
                image.write_bytes(png(7, 11))

        with patch.object(bundles, "copy_snapshot", side_effect=change_image):
            with self.assertRaisesRegex(ValueError, "PNG.*changed before staging"):
                self.stage(expected_svg=reviewed["svgDependenciesSha256"])
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_svg_png_symlink_retargeted_after_inspection_refuses_staging(self):
        original = self.root / "original.png"
        replacement = self.root / "replacement.png"
        original.write_bytes(png())
        replacement.write_bytes(png(7, 11))
        link = self.root / "photo.png"
        link.symlink_to(original)
        self.use_svg(svg(os.fsencode(link)))
        reviewed = bundles.inspect_bundle(self.source)[2]

        link.unlink()
        link.symlink_to(replacement)

        with self.assertRaisesRegex(ValueError, "SVG dependency hash missing or changed"):
            self.stage(
                expected=reviewed["projectSha256"],
                expected_svg=reviewed["svgDependenciesSha256"],
            )
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_svg_png_symlink_into_application_is_not_staged(self):
        asset = self.root / "Vendor.app/photo.png"
        asset.parent.mkdir()
        asset.write_bytes(png())
        link = self.root / "photo.png"
        link.symlink_to(asset)
        self.use_svg(svg(os.fsencode(link)))
        with self.assertRaisesRegex(ValueError, "SVG image 0 uses an application or font resource"):
            self.stage()
        self.assertFalse(self.output.exists())

    def test_identical_rerun_is_noop_but_different_or_aliased_outputs_refuse(self):
        self.stage()
        self.assertFalse(self.stage()["written"])
        (self.output / "extra").write_bytes(b"retain occupied output")
        before = bundles.tree(self.output)
        with self.assertRaisesRegex(ValueError, "different data"):
            self.stage()
        self.assertEqual(bundles.tree(self.output), before)
        for output in [self.source, self.source / "nested.cmproj"]:
            with self.subTest(output=output), self.assertRaises(ValueError):
                self.stage(output=output)
        linked = self.root / "Alias.cmproj"
        linked.symlink_to(self.source, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.stage(output=linked)
        self.assertEqual((self.source / "project.tscproj").read_bytes(), self.raw)

    def test_matching_output_with_a_hardlinked_companion_is_not_independent(self):
        self.stage()
        target = self.output / "companion.bin"
        target.unlink()
        os.link(self.source / "companion.bin", target)
        with self.assertRaisesRegex(ValueError, "hard-linked"):
            self.stage()
        self.assertEqual(target.read_bytes(), b"unknown companion\x00")

    def test_case_alias_of_input_refuses_instead_of_becoming_an_identical_noop(self):
        alias = self.source.with_name("original.cmproj")
        if not alias.exists():
            shutil.copytree(self.source, alias)
        samefile = os.path.samefile

        def case_identity(a, b):
            if {Path(a), Path(b)} == {self.source, alias}:
                return True
            return samefile(a, b)

        before = bundles.tree(self.source)
        # Model macOS identity on case-sensitive CI; the same paths are actual
        # filesystem aliases on the native case-insensitive verification host.
        with patch.object(os.path, "samefile", side_effect=case_identity):
            with self.assertRaisesRegex(ValueError, "outside the input"):
                self.stage(output=alias)
        self.assertEqual(bundles.tree(self.source), before)

    def test_nested_output_through_case_alias_refuses_before_staging_inside_input(self):
        alias = self.source.with_name("original.cmproj")
        if not alias.exists():
            shutil.copytree(self.source, alias)
        samefile = os.path.samefile

        def case_identity(a, b):
            if {Path(a), Path(b)} == {self.source, alias}:
                return True
            return samefile(a, b)

        before = bundles.tree(self.source)
        with patch.object(os.path, "samefile", side_effect=case_identity):
            with self.assertRaisesRegex(ValueError, "outside the input"):
                self.stage(output=alias / "Nested.cmproj")
        self.assertEqual(bundles.tree(self.source), before)
        self.assertFalse(list(self.source.glob(".camtasia-bundle-*")))

    def test_stale_hash_selection_and_unverified_identity_refuse_without_output(self):
        for changes in [
            dict(expected="0" * 64),
            dict(expected="invalid"),
            dict(selected=[]),
            dict(selected=[1, 1]),
            dict(selected=[True]),
            dict(selected=[2]),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.stage(**changes)
            self.assertFalse(self.output.exists())
        self.doc["authoringClientName"]["version"] = "unverified"
        self.save()
        with self.assertRaisesRegex(ValueError, "verified Mac"):
            self.stage()
        self.assertFalse(self.output.exists())

    def test_missing_remote_and_foreign_sources_refuse_without_partial_output(self):
        for stored in ["absent.wav", "https://example.test/speech.wav", r"C:\Media\speech.wav"]:
            self.doc["sourceBin"][0]["src"] = stored
            self.save()
            with self.subTest(stored=stored), self.assertRaises(ValueError):
                self.stage()
            self.assertFalse(self.output.exists())
            self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_bundle_symlinks_special_files_fonts_and_application_resources_refuse(self):
        link = self.source / "alias"
        link.symlink_to(self.source / "companion.bin")
        with self.assertRaisesRegex(ValueError, "linked/special"):
            self.stage()
        link.unlink()
        os.mkfifo(link)
        with self.assertRaisesRegex(ValueError, "linked/special"):
            self.stage()
        link.unlink()
        for stored in [self.source / "private.otf", self.source / "Vendor.app/resource.bin"]:
            stored.parent.mkdir(exist_ok=True)
            stored.write_bytes(b"do not redistribute")
            with (
                self.subTest(stored=stored),
                self.assertRaisesRegex(ValueError, "physical fonts/application"),
            ):
                self.stage()
            stored.unlink()
        self.assertFalse(self.output.exists())

    def test_ownership_refusal_before_or_after_copy_leaves_inputs_and_no_partial_output(self):
        before = bundles.tree(self.source)
        for results in [
            [ValueError("save and close project")],
            [None, ValueError("new live handle")],
        ]:
            with patch.object(project, "ensure_closed", side_effect=results):
                with self.assertRaises(ValueError):
                    self.stage()
            self.assertEqual(bundles.tree(self.source), before)
            self.assertFalse(self.output.exists())
            self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_changed_companion_is_detected_and_owned_staging_is_cleaned(self):
        original = bundles.copy_snapshot

        def changed(source, output, expected):
            original(source, output, expected)
            if source.name == "companion.bin":
                source.write_bytes(b"simultaneous external edit")

        with patch.object(bundles, "copy_snapshot", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "changed"):
                self.stage()
        self.assertEqual(
            (self.source / "companion.bin").read_bytes(), b"simultaneous external edit"
        )
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_copy_failure_does_not_publish_or_remove_an_occupied_output(self):
        self.output.mkdir()
        (self.output / "owner.bin").write_bytes(b"existing owner bytes")
        with patch.object(bundles, "copy_snapshot", side_effect=OSError("disk full")):
            with self.assertRaisesRegex(OSError, "disk full"):
                self.stage()
        self.assertEqual((self.output / "owner.bin").read_bytes(), b"existing owner bytes")
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_publication_failure_removes_only_the_owned_empty_reservation(self):
        before = bundles.tree(self.source)
        with patch.object(os, "replace", side_effect=OSError("publish failed")):
            with self.assertRaisesRegex(OSError, "publish failed"):
                self.stage()
        self.assertEqual(bundles.tree(self.source), before)
        self.assertFalse(self.output.exists())
        self.assertFalse(list(self.root.glob(".camtasia-bundle-*")))

    def test_unreadable_companion_directory_refuses_instead_of_silently_omitting_it(self):
        scan = os.scandir

        def unreadable(path):
            if Path(path) == self.source / "empty":
                raise PermissionError("cannot read companion directory")
            return scan(path)

        with patch.object(os, "scandir", side_effect=unreadable):
            with self.assertRaisesRegex(PermissionError, "companion directory"):
                self.stage()
        self.assertFalse(self.output.exists())

    def test_external_physical_font_and_app_resources_are_not_pulled_into_bundle(self):
        for name in ("private.otf", "Vendor.app/Contents/resource.bin"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"retain outside project")
            self.doc["sourceBin"][0]["src"] = str(path)
            self.save()
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "physical fonts"):
                self.stage()
            self.assertEqual(path.read_bytes(), b"retain outside project")
            self.assertFalse(self.output.exists())

    def test_cli_reports_live_sources_and_stages_without_claiming_native_verification(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(bundles.main(["inspect", str(self.source)]), 0)
        report = json.loads(out.getvalue())
        self.assertEqual((report["schema_version"], report["owner"]), (1, "camtasia-bundles"))
        self.assertEqual(report["sources"]["sources"][0]["referenceKind"], "relative")
        self.assertEqual(report["companions"]["companion.bin"]["mode"], stat.S_IMODE(0o640))
        out, err = io.StringIO(), io.StringIO()
        args = [
            "stage",
            str(self.source),
            "--expected-sha256",
            self.expected,
            "--copy-source",
            "1",
            "--output",
            str(self.output),
        ]
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(bundles.main(args), 0, err.getvalue())
        self.assertFalse(json.loads(out.getvalue())["nativeVerified"])
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            self.assertEqual(bundles.main(["inspect", str(self.root / "missing.cmproj")]), 1)
        self.assertIn("select a saved", err.getvalue())


if __name__ == "__main__":
    unittest.main()
