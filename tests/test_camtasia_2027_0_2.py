from __future__ import annotations

import copy
import plistlib
from pathlib import Path
import tempfile
import unittest

from test_annotations import clip, fixture as annotation_fixture
from test_caption_block_transitions import fixture as transition_fixture, selected
from test_captions import spec
from test_caption_decorations import fixture as decoration_fixture, run as rich_run
import test_schema_audit as schema_fixtures
import annotations
import captions
import effects
import project
import schema_audit
import luts
import transition_presets
from test_luts import app_fixture as lut_app
from test_transition_presets import app_fixture as transition_app


class Camtasia202702Tests(unittest.TestCase):
    def test_resources_accept_exact_new_build_and_refuse_crossed_build_pairs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cases = [
                (
                    lut_app(root),
                    lambda app: luts.resources(app, root / "no-user-resources"),
                    "Owned.cube",
                ),
                (transition_app(root), transition_presets.installed, "SyntheticPreset"),
            ]
            for app, reader, name in cases:
                path = app / "Contents/Info.plist"
                info = plistlib.loads(path.read_bytes())
                with self.subTest(app=app.name):
                    self.assertEqual([item["name"] for item in reader(app)], [name])
                for version, build in [
                    ("2027.0.2", "2026.136"),
                    ("2026.2.5", "2027.147"),
                    ("2027.0.3", "2027.147"),
                    (["2027.0.2"], "2027.147"),
                    ("2026.2.5", "2026.132"),
                    ("2026.2.4", "2026.136"),
                    ("2026.2.6", "2026.136"),
                ]:
                    info.update(CFBundleShortVersionString=version, CFBundleVersion=build)
                    path.write_bytes(plistlib.dumps(info))
                    with (
                        self.subTest(app=app.name, version=version, build=build),
                        self.assertRaisesRegex(ValueError, "verified Camtasia Mac"),
                    ):
                        reader(app)

    def test_identity_requires_exact_platform_build_and_format(self):
        doc = annotation_fixture()
        self.assertTrue(project.is_native_format10(doc))
        annotations.require_native(doc)
        effects.require_native(doc)
        for key, value in (
            ("version", "2027.0.3"),
            ("version", "2026.2.6"),
            ("platform", "Windows"),
            ("name", "Other"),
        ):
            other = copy.deepcopy(doc)
            other["authoringClientName"][key] = value
            with self.subTest(key=key, value=value):
                self.assertFalse(project.is_native_format10(other))
                with self.assertRaises(ValueError):
                    annotations.require_native(other)
                with self.assertRaises(ValueError):
                    effects.require_native(other)
        for version in ("9.0", "11.0"):
            other = dict(doc, version=version)
            with self.subTest(format=version):
                self.assertFalse(project.is_native_format10(other))
                with self.assertRaises(ValueError):
                    annotations.require_native(other)
                with self.assertRaises(ValueError):
                    effects.require_native(other)

    def test_caption_and_annotation_edits_preserve_native_documents(self):
        doc = transition_fixture("Fade")
        before = copy.deepcopy(doc)
        expected = copy.deepcopy(doc)
        key = "dynamic-caption-current-word-glow-radius"
        selected(expected)["def"][key] = 12.0
        self.assertEqual(captions.set_display(doc, 6, spec(definition={key: 12})), expected)
        self.assertEqual(doc, before)

        annotation = annotation_fixture()
        before = copy.deepcopy(annotation)
        expected = copy.deepcopy(annotation)
        clip(expected)["def"]["horizontal-alignment"] = "left"
        self.assertEqual(
            annotations.edit_annotation(
                annotation, 3, {"schema_version": 1, "definition": {"horizontal-alignment": "left"}}
            ),
            expected,
        )
        self.assertEqual(annotation, before)

    def test_single_build_operator_extends_caption_display_edits(self):
        doc = decoration_fixture()
        result = captions.set_display(
            doc, 6, {"schema_version": 1, "rich": {"underline": 1, "strikethrough": 1}}
        )
        for name in ("underline", "strikethrough"):
            self.assertEqual(rich_run(result, name)["value"], 1)
        self.assertEqual(result["authoringClientName"]["version"], "2027.0.2")

    def test_profile_keeps_corrections_for_the_exact_build(self):
        baseline, doc, profile = schema_fixtures.SchemaAuditTests().current_profile_fixture()
        self.assertEqual(profile["upstreamCommit"], schema_audit.UPSTREAM_COMMIT)
        self.assertEqual(profile["upstreamSha256"], schema_audit.UPSTREAM_SHA256)
        for version in ("2025.0.3", "2026.2.4", "2026.2.5"):
            other = copy.deepcopy(doc)
            other["authoringClientName"]["version"] = version
            with (
                self.subTest(version=version),
                self.assertRaisesRegex(ValueError, "does not match"),
            ):
                schema_audit.audit(other, baseline, profile)
        result = schema_audit.audit(doc, baseline, profile)
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["upstreamErrors"])
        self.assertEqual(result["profile"], "mac-2027.0.2-format-10")
        effect = doc["timeline"]["effect"]
        effect["effectName"] = "Border"
        self.assertNotIn(
            "Border", baseline["definitions"]["effect"]["properties"]["effectName"]["enum"]
        )
        self.assertTrue(schema_audit.audit(doc, baseline, profile)["ok"])
        effect["effectName"] = "InventedEffect"
        self.assertFalse(schema_audit.audit(doc, baseline, profile)["ok"])
        effect["effectName"] = "Border"
        doc["timeline"]["sourceTrack"]["transcriptionSet"] = "true"
        self.assertFalse(schema_audit.audit(doc, baseline, profile)["ok"])
        self.assertEqual(schema_audit.read_profile("mac-2027.0.2"), profile)


if __name__ == "__main__":
    unittest.main()
