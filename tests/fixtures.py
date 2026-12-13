from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/camtasia-project/scripts"))


def document() -> dict:
    return {
        "version": "10.0",
        "authoringClientName": {"name": "Camtasia", "platform": "Mac", "version": "2027.0.2"},
        "editRate": 1000,
        "width": 1280,
        "height": 720,
        "sourceBin": [{"id": 1, "src": "absent-media-is-not-read.mp4", "opaque": ["keep"]}],
        "metadata": {"keep": "metadata"},
        "timeline": {
            "id": 2,
            "parameters": {"opaque": {"future": True}},
            "sceneTrack": {
                "scenes": [
                    {
                        "csml": {
                            "tracks": [
                                {
                                    "medias": [
                                        {
                                            "id": 3,
                                            "_type": "VMFile",
                                            "src": 1,
                                            "parameters": {},
                                            "attributes": {"future": "keep"},
                                        }
                                    ]
                                }
                            ]
                        }
                    }
                ]
            },
        },
        "future": {"payload": [True, None, "日本語"]},
    }
