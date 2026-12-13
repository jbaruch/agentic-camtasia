# Local delivery

Delivery is a local MP4 rendered headlessly by [`export.py`](#headless-mp4-export)
through Camtasia Mac 2027's bundled CLExporter. Every other local output comes
from that MP4 with local ffmpeg. Smart Player, web-page export, SCORM/LMS
packaging, native per-format export dialogs, format conversion to older
Camtasia formats, and transparent (alpha) WebM are out of scope. Verify each
output's actual streams and frames; a filename suffix does not select a codec.
Audio-only delivery's loudness and sample-rate observations are in [audio](audio.md).

## Headless MP4 export

Mac 2027.0.2 bundles `Contents/Resources/CLExporter`, the process the editor
itself launches for previews. Given a saved project JSON, an AVF settings plist
and sRGB profile paths, it renders without the editor window or a running
editor. `scripts/export.py` owns the arguments, settings and success contract;
see [the helper contract](helper.md#headless-export).

For timeline SVG sources, preflight checks local absolute PNG paths and
`file:///` PNG URIs for existing files. A missing dependency stops export
and names the SVG, image index and PNG path. Restore the PNG or embed it
in a [staged bundle](bundles.md). Other SVG dependencies require separate checks.

Pass `--lut-folder DIR` once per custom CUBE directory. The JSON report lists
those directories in `lutFolders`. Before launch, export checks each timeline
`LutEffect` filename against installed and user Color LUTs and the supplied
folders. A missing CUBE stops export and names the project field and filename.
Supply the directory holding that CUBE or restore the resource to its lookup
location. Use [the LUT helper](helper.md#color-lut-json-editing) to select and
validate a complete 3D CUBE, then inspect the decoded render for its effect.

The export settings are H.264 High (`avc1`, AutoLevel) with a 24-frame keyframe
interval, AAC audio, and automatic bit rates. Exercised output at 640×360 has
`yuv420p` video and stereo AAC at 44100 Hz.

The settings plist's `rangeStartTime` and `rangeDuration` use project ticks:
two seconds/1.5 seconds produced exactly a 1.5-second file. `width`/`height`
set the output frame; a 1080×1920 export of a 1920×1024 preview project
letterboxes its canvas. Loudness follows the project's `targetLoudness`: a
−14 target measured −14.0 LUFS integrated. Dynamic-caption word highlights,
image sources and authored transcription render as in the editor preview.

The exporter exits 3 after every observed successful render and 2 when the
project cannot be loaded; OpenTelemetry and crash-reporter lines on stderr are
noise. One run that inherited a shell's standard input never exited after
writing a complete file; pass no input and keep a timeout. Inspect decoded
frames and audio; the summary line does not verify rendered content.

## Selectable captions

Place `master.srt` or `master.vtt` alongside the local `master.mp4`. Generate
the file with [caption sidecar export](captions.md#export-explicit-closed-captions)
using the same project and time range as the MP4.

To include a selectable subtitle track in the container, mux the WebVTT as
`mov_text` with ffmpeg. The command copies the existing video and audio.
Use a `.mov` output path for MOV. `mov_text` holds one cue at a time: muxing
overlapping cues shortens or empties them. Mux only a sidecar without
overlapping cues, or ship the `.srt`/`.vtt` file beside the MP4 instead.

```bash
ffmpeg -i master.mp4 -i master.vtt -map 0:v:0 -map '0:a?' -map 1:s:0 -c:v copy -c:a copy -c:s mov_text with-captions.mp4
```

Any captions already burned into the source MP4 remain visible in the copied
video stream. Use a render without burned-in captions for selectable-only
delivery.

## Derived outputs with ffmpeg

Start from the verified local MP4 (`<master.mp4>` below). Write each derivative
to a new path and probe it with `ffprobe` before delivery. Commands below were
run against a 640×360/30 fps H.264 test clip; the ffmpeg 9.1 encoders
`libvpx-vp9`, `libopus`, `prores_ks`, `libmp3lame` and native `aac` were present.

**WebM (VP9 + Opus).** Opaque only; this is not an alpha output.

```bash
ffmpeg -i "<master.mp4>" -c:v libvpx-vp9 -crf 32 -b:v 0 -row-mt 1 -c:a libopus -b:a 128k "<out.webm>"
```

The probe reported `vp9`/`yuv420p` and `opus` at 48000 Hz. Container duration
ran about 8 ms over the eight-second source; check duration against the source
rather than assuming equality.

**GIF (two-pass palette).** Set the frame rate and width in the filter chain.

```bash
ffmpeg -i "<master.mp4>" -vf "fps=15,scale=640:-1:flags=lanczos,palettegen=stats_mode=diff" -y "<palette.png>"
ffmpeg -i "<master.mp4>" -i "<palette.png>" -lavfi "fps=15,scale=640:-1:flags=lanczos [x]; [x][1:v] paletteuse=dither=sierra2_4a" -loop -1 -y "<out.gif>"
```

`-loop -1` disables looping metadata for single playback. The default,
`-loop 0`, writes the infinite-loop sentinel. The
test eight-second clip produced 120 frames at 15 fps. Delete the palette
scratch file once the GIF is written.

**MOV.** Use ProRes 422 (`apcn`, Standard profile) for an editing master, or
remux H.264 without re-encoding for a quick MOV container.

```bash
ffmpeg -i "<master.mp4>" -c:v prores_ks -profile:v 2 -pix_fmt yuv422p10le -c:a pcm_s16le "<out_prores.mov>"
ffmpeg -i "<master.mp4>" -c copy -f mov "<out_h264.mov>"
```

ProRes 422 probed as `prores` / `yuv422p10le`; the H.264 remux kept `h264` /
`yuv420p`. The ProRes output is larger; choose by the consumer's needs.

**Audio only (WAV, MP3, M4A).** Drop video with `-vn`.

```bash
ffmpeg -i "<master.mp4>" -vn -c:a pcm_s16le "<out.wav>"
ffmpeg -i "<master.mp4>" -vn -c:a libmp3lame -q:a 2 "<out.mp3>"
ffmpeg -i "<master.mp4>" -vn -c:a aac -b:a 128k "<out.m4a>"
```

Probed as `pcm_s16le`, `mp3` and `aac` respectively, each reporting the source's
44100 Hz sample rate when it is preserved. Audio fidelity and the loudness
contract are in [audio](audio.md).

Probe any output with:

```bash
ffprobe -v error -show_entries stream=codec_name,codec_type,width,height,pix_fmt,sample_rate,channels -show_entries format=duration -of compact "<out>"
```

## Out of scope

- **Transparent WebM and any alpha output.** An MP4 carries no alpha channel,
  so a derivative of the local MP4 cannot be transparent. Recorded-cursor
  isolation is delivered as opaque pixels; see [cursors](cursors.md).
- **Smart Player, web-page export, SCORM/LMS packages and player checks.**
  Hotspot and quiz behavior in those packages is unverifiable here.
- **Native per-format export dialogs and batch export.** These are UI routes;
  use `export.py` for each project, then the ffmpeg commands above.
- **Format conversion to older Camtasia formats.**

## Historical observations

Earlier Mac 2026.2.4 and 2026 native dialog observations (WebM transparency,
QuickTime codec menus, GIF loop metadata, batch queues) are not delivery
contracts and are not reproduced here. Their facts remain in
[mac versions](mac-versions.md) and [project format](project-format.md)
where they describe imports and version history.
