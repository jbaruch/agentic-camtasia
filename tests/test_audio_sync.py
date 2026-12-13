from __future__ import annotations

import contextlib
import copy
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
from struct import pack
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import wave

from test_timeline import RATE, empty, project, timeline

SAMPLE_RATE = 8000
CLICKS = (1200, 4200, 10900, 14300, 20700)
DURATION = 4


def write_wav(path: Path, clicks: tuple[int, ...], *, delay: int = 0, noise: int = 0) -> None:
    count = SAMPLE_RATE * DURATION
    pattern = hashlib.shake_256(b"fixed audio test noise").digest(count)
    samples = [noise * (byte - 128) // 128 for byte in pattern]
    for click in clicks:
        for step in range(160):
            samples[click + delay + step] += (160 - step) * (85 if step % 8 < 4 else -85)
    with wave.open(str(path), "wb") as audio:
        audio.setparams((1, 2, SAMPLE_RATE, 0, "NONE", "not compressed"))
        audio.writeframes(pack(f"<{count}h", *samples))


def decode_wav(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[bytes]:
    """Supply PCM for the mono, already-at-rate WAV fixtures."""
    path = command[command.index("-i") + 1]
    start = Fraction(command[command.index("-ss") + 1])
    duration = Fraction(command[command.index("-t") + 1])
    try:
        with wave.open(path, "rb") as audio:
            audio.setpos(round(start * SAMPLE_RATE))
            pcm = audio.readframes(round(duration * SAMPLE_RATE))
    except (EOFError, wave.Error) as exc:
        raise subprocess.CalledProcessError(1, command) from exc
    return subprocess.CompletedProcess(command, 0, stdout=pcm)


class AudioSyncTests(unittest.TestCase):
    def setUp(self) -> None:
        root = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(root)
        self.target = self.root / "source.tscproj"
        self.output = self.root / "candidate.tscproj"
        self.reference_audio = self.root / "reference.wav"
        self.moving_audio = self.root / "moving.wav"
        write_wav(self.reference_audio, CLICKS)
        write_wav(self.moving_audio, CLICKS, delay=SAMPLE_RATE // 2, noise=1700)
        doc = empty()
        doc["videoFormatFrameRate"] = 30
        probe = {
            "streams": [
                {
                    "codec_type": "audio",
                    "duration": DURATION,
                    "sample_rate": SAMPLE_RATE,
                    "channels": 1,
                }
            ]
        }
        with patch.object(timeline, "probe", return_value=probe):
            doc, reference = timeline.add_source(doc, self.reference_audio, self.target)
            doc, moving = timeline.add_source(doc, self.moving_audio, self.target)
        self.enterContext(patch.object(timeline.subprocess, "run", side_effect=decode_wav))
        self.doc, (self.reference, self.moving) = timeline.place(
            doc,
            {
                "schema_version": 1,
                "clips": [
                    {"track": 0, "source": reference, "stream": "audio", "start": 2, "duration": 4},
                    {"track": 1, "source": moving, "stream": "audio", "start": 1, "duration": 4},
                ],
            },
        )
        self.tracks = project.scene_tracks(self.doc)[0]
        self.ref = self.tracks[0]["medias"][0]
        self.clip = self.tracks[1]["medias"][0]

    def run_sync(self, *options: str, apply: bool = False) -> tuple[int, dict]:
        self.target.write_bytes(project.encode_document(self.doc))
        argv = [
            "sync",
            str(self.target),
            "--reference-clip",
            str(self.reference),
            "--clip",
            str(self.moving),
            *options,
        ]
        if apply:
            argv.extend(("--apply", "--output", str(self.output)))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = timeline.main(argv)
        self.assertEqual(self.target.read_bytes(), project.encode_document(self.doc))
        self.assertFalse(out.getvalue() and err.getvalue())
        return code, json.loads((err if code else out).getvalue())

    def test_measure_noisy_delay_and_apply_only_the_destination_start(self) -> None:
        code, result = self.run_sync("--max-lag", "1")
        self.assertEqual(code, 0, result)
        self.assertEqual(result["audioLagSeconds"], 0.5)
        self.assertEqual(result["offsetSeconds"], 0.5)
        self.assertGreater(result["correlationScore"], 0.9)
        self.assertFalse(self.output.exists())
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["startTicks"], RATE * 3 // 2)
        self.assertEqual(result["appliedOffsetSeconds"], 0.5)
        expected = copy.deepcopy(self.doc)
        project.scene_tracks(expected)[0][1]["medias"][0]["start"] = RATE * 3 // 2
        self.assertEqual(project.load(self.output)[0], expected)
        self.assertFalse(self.run_sync(apply=True)[1]["written"])

    def test_negative_local_lag_and_negative_timeline_shift_with_trim(self) -> None:
        write_wav(self.reference_audio, CLICKS, delay=SAMPLE_RATE // 2)
        write_wav(self.moving_audio, CLICKS)
        self.ref.update(mediaStart=RATE // 4, duration=3 * RATE, mediaDuration=3 * RATE)
        self.clip["start"] = 3 * RATE
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["audioLagSeconds"], -0.25)
        self.assertEqual(result["offsetSeconds"], -0.75)
        self.assertEqual(result["startTicks"], 9 * RATE // 4)

    def test_unrelated_audio_silence_and_repeated_clicks_refuse(self) -> None:
        for clicks in ((1800, 5300, 9800, 16800, 22500), ()):
            with self.subTest(clicks=clicks):
                write_wav(self.moving_audio, clicks, noise=1000 if clicks else 0)
                code, result = self.run_sync("--max-lag", "1", apply=True)
                self.assertEqual(code, 1)
                self.assertIn("low-confidence audio match", result["error"])
                self.assertFalse(self.output.exists())
        periodic = tuple(range(0, SAMPLE_RATE * DURATION, SAMPLE_RATE // 2))
        write_wav(self.reference_audio, periodic)
        write_wav(self.moving_audio, periodic)
        code, result = self.run_sync("--max-lag", "1", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("score 1.000", result["error"])
        self.assertFalse(self.output.exists())

    def test_either_clip_exceeding_its_audio_source_range_refuses_before_decoding(self) -> None:
        for clip in (self.ref, self.clip):
            with (
                self.subTest(clip=clip["id"]),
                patch.object(timeline.subprocess, "run") as decoder,
                patch.dict(clip, mediaStart=RATE // SAMPLE_RATE),
            ):
                code, result = self.run_sync(apply=True)
                self.assertEqual(code, 1)
                self.assertIn(f"clip {clip['id']} exceeds its audio source range", result["error"])
                decoder.assert_not_called()
                self.assertFalse(self.output.exists())

    def test_negative_start_refuses_apply(self) -> None:
        self.ref["start"] = 0
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("before zero", result["error"])
        self.assertFalse(self.output.exists())

    def test_linked_starts_snap_to_frame_and_check_collision_after_snapping(self) -> None:
        write_wav(self.moving_audio, CLICKS, delay=3920)
        audio = dict(self.clip, id=100)
        video = dict(self.clip, id=101, _type="VMFile")
        self.clip.update(_type="UnifiedMedia", audio=audio, video=video)
        self.doc["sourceBin"][1]["sourceTracks"].insert(
            0, {"type": 0, "range": [0, 32000], "editRate": 8000, "sampleRate": 30}
        )
        audio["trackNumber"] = 1
        # The 1.510 s estimate clears the preceding clip at 1.505 s.
        # The snapped 1.500 s start overlaps it.
        other = dict(self.ref, id=200, start=0, duration=301 * RATE // 200)
        for member in (self.clip, audio, video):
            member["start"] = 2 * RATE
        self.tracks[1]["medias"].insert(0, other)
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("overlap clip 200", result["error"])
        self.assertFalse(self.output.exists())
        other["duration"] = 3 * RATE // 2
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 0, result)
        self.assertEqual(result["offsetSeconds"], -0.49)
        self.assertEqual(result["appliedOffsetSeconds"], -0.5)
        self.assertEqual(result["startTicks"], 3 * RATE // 2)
        saved = project.scene_tracks(project.load(self.output)[0])[0][1]["medias"][1]
        self.assertEqual(saved["start"], 3 * RATE // 2)
        self.assertEqual(saved["audio"]["start"], saved["video"]["start"])
        self.assertEqual(saved["audio"]["start"], saved["start"])

    def test_lag_limit_bounds_the_search(self) -> None:
        code, result = self.run_sync("--max-lag", "0.25", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("low-confidence audio match", result["error"])
        code, result = self.run_sync("--max-lag", "5.1", apply=True)
        self.assertEqual(code, 1)
        self.assertIn("at most 5 s", result["error"])
        self.assertFalse(self.output.exists())

    def test_missing_media_decoder_and_invalid_target_refuse(self) -> None:
        with patch.object(timeline.subprocess, "run", side_effect=FileNotFoundError):
            code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("install ffmpeg", result["error"])
        self.moving_audio.write_bytes(b"invalid wav")
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("could not decode", result["error"])
        self.moving_audio.unlink()
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("readable local media file", result["error"])
        self.clip["_type"] = "VMFile"
        code, result = self.run_sync(apply=True)
        self.assertEqual(code, 1)
        self.assertIn("clips with audio", result["error"])
        self.assertFalse(self.output.exists())
