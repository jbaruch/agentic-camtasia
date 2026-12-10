from __future__ import annotations

import contextlib
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))
import captions  # noqa: E402
import project  # noqa: E402

RATE = 705600000


def fixture() -> dict:
    return {
        "version": "10.0",
        "editRate": RATE,
        "width": 1080.0,
        "height": 1920.0,
        "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
        "sourceBin": [
            {
                "id": 1,
                "src": "./talk.mp4",
                "sourceTracks": [
                    {"type": 0, "range": [0, 344000], "editRate": 48000, "parameters": {}},
                    {"type": 2, "range": [0, 345535], "editRate": 48000, "parameters": {}},
                ],
            }
        ],
        "timeline": {
            "id": 2,
            "sceneTrack": {"scenes": [{"csml": {"tracks": []}}]},
            "trackAttributes": [],
        },
    }


def spec(*words, **extra) -> dict:
    return {"schema_version": 1, "words": [dict(text=t, start=s) for t, s in words], **extra}


class ExternalTranscriptionTests(unittest.TestCase):
    def test_words_become_native_zero_duration_points(self) -> None:
        doc = fixture()
        before = copy.deepcopy(doc)
        result = captions.set_transcription(
            doc, 1, 1, spec(("The", 0), ("problem", "0.08"), ("is,", 0.44))
        )
        self.assertEqual(doc, before)
        stream = result["sourceBin"][0]["sourceTracks"][1]
        self.assertTrue(stream["transcriptionSet"])
        self.assertEqual(
            stream["parameters"]["transcription"],
            {
                "type": "string",
                "keyframes": [
                    {"endTime": 0, "time": 0, "value": "The", "duration": 0},
                    {"endTime": 56448000, "time": 56448000, "value": "problem", "duration": 0},
                    {"endTime": 310464000, "time": 310464000, "value": "is,", "duration": 0},
                ],
            },
        )
        self.assertEqual(
            captions.transcription(result, 1, 1), stream["parameters"]["transcription"]
        )
        self.assertEqual(
            result["sourceBin"][0]["sourceTracks"][0], before["sourceBin"][0]["sourceTracks"][0]
        )

    def test_existing_transcription_requires_explicit_replacement(self) -> None:
        first = captions.set_transcription(fixture(), 1, 1, spec(("Old", 1)))
        with self.assertRaisesRegex(ValueError, "replace: true"):
            captions.set_transcription(first, 1, 1, spec(("New", 2)))
        replaced = captions.set_transcription(first, 1, 1, spec(("New", 2), replace=True))
        frames = replaced["sourceBin"][0]["sourceTracks"][1]["parameters"]["transcription"][
            "keyframes"
        ]
        self.assertEqual([f["value"] for f in frames], ["New"])
        with self.assertRaisesRegex(ValueError, "boolean"):
            captions.set_transcription(fixture(), 1, 1, spec(("A", 1), replace="yes"))

    def test_invalid_words_streams_and_builds_refuse(self) -> None:
        cases = [
            (spec(("A", 1), ("B", 1)), "strictly ordered"),
            (spec(("A", 1), ("B", "1/2")), "strictly ordered"),
            (spec(("A", 8)), "inside the source audio"),
            (spec(("A", -1)), "inside the source audio"),
            (spec(("A", "1/11")), "whole tick"),
            (spec((" ", 1)), "nonempty"),
            (spec(("two\nlines", 1)), "single-line"),
            (spec(("Hello\x00world", 1)), "without NUL"),
            (spec(("%GAP", 1)), "reserved native %GAP"),
            (spec(("%GAP-ish", 1)), "reserved native %GAP"),
            ({"schema_version": 1, "words": []}, "nonempty words"),
            ({"schema_version": 1, "words": [{"text": "A"}]}, "exactly text and start"),
            ({"schema_version": 2, "words": [{"text": "A", "start": 0}]}, "schema_version 1"),
        ]
        for value, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                captions.set_transcription(fixture(), 1, 1, value)
        with self.assertRaisesRegex(ValueError, "stream kind"):
            captions.set_transcription(fixture(), 1, 0, spec(("A", 1)))
        old = fixture()
        old["authoringClientName"]["version"] = "2027.0.3"
        with self.assertRaises(ValueError):
            captions.set_transcription(old, 1, 1, spec(("A", 1)))

    def test_cli_stages_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source, words, output = (
                root / "short.tscproj",
                root / "words.json",
                root / "out.tscproj",
            )
            source.write_bytes(project.encode_document(fixture()))
            words.write_text(json.dumps(spec(("Hello", "0.5"))))
            stdout = io.StringIO()
            argv = ["set-transcription", str(source), "--source-id", "1", "--source-track", "1"]
            with contextlib.redirect_stdout(stdout):
                code = captions.main(argv + ["--spec", str(words), "--output", str(output)])
            self.assertEqual(code, 0)
            self.assertTrue(json.loads(stdout.getvalue())["written"])
            staged = project.load(output)[0]
            self.assertEqual(
                captions.transcription(staged, 1, 1)["keyframes"][0]["time"], RATE // 2
            )


if __name__ == "__main__":
    unittest.main()
