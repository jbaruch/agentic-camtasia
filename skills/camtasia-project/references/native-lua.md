# Camtasia's in-app Lua API

These observations target Camtasia Mac 2027.0.2 (build 2027.147). The editor
runs Lua 5.4 scripts against its open document through the bundled
`Contents/Resources/CamtasiaMCP` server, whose one tool `run_camtasia_lua`
launches `Camtasia --run-lua SCRIPT`. `scripts/native_lua.py` drives it; the
command contract is in [the helper contract](helper.md#native-lua-authoring).

## Enabling it

Enable agentic workflows with these preferences.

```bash
defaults write com.techsmith.camtasia EnableAgenticWorkflows -bool YES
defaults write com.techsmith.camtasia CMACFSAgenticWorkflows -bool YES
```

The verification host stored `ScriptExecutionPermission=2` after **Always
Allow** and then ran scripts without per-script approval. Writing it is enough:
with all three keys deleted, the three writes here enabled Lua on Camtasia Mac
2027.0.2, and `native_lua.py readback` ran with no Script Execution Request
([native record](https://github.com/jbaruch/agentic-camtasia/pull/183#issuecomment-7718173368)).

```bash
defaults write com.techsmith.camtasia ScriptExecutionPermission -int 2
```

Change preferences with the editor closed, then start the exact app with
`open -a`. If a **Script Execution Request**
appears, stop the Lua operation and record the request as a residual. Use
`native_lua.py readback` on one disposable openable project as the smallest
probe. The agent must neither click the request nor ask someone to click it.
The operator may independently enable **Always allow script execution** once as initial setup.

Before the first Lua `captions` operation that calls `addDynamicCaptions` on a
host, Camtasia may show a one-time **Enable audio transcription** consent modal
for on-device Whisper.cpp. It blocks automation. The agent must not answer it;
the operator gives consent once per host. Until consent is given, `captions`
may time out with an unknown outcome. Do not infer whether the native operation
completed; follow the [native recovery procedure](native-verification.md#serialized-native-work-and-stability).

Lua requires an open document. A missing document or a pending approval can
cause a timeout. Treat a timeout alone as an unconfirmed cause and follow the
[native recovery procedure](native-verification.md#serialized-native-work-and-stability).

## Sandbox

The script environment has no `io`, `os`, `require`, `load` or `getmetatable`.
`print` output is discarded. An `error(message, 0)` message is returned in the
tool text, followed by `--- stderr ---` and the process log, so results travel
as an error message. Class tables are proxies: `pairs` lists no members.
Member names were read from `libCSMediaLib.dylib` strings and confirmed by calls.

Use AppleScript to save the document and [headless export](helper.md#headless-export)
to render an MP4.

## Document commands

For the sole open project, run `osascript` with the exact project and editor
paths. Choose `empty`, `check`, `save` or `discard` according to the operation
you are authorized to perform.

```bash
osascript "{camtasia_skill_root}/scripts/native_lua.applescript" "<action>" "<absolute-project-path>" "<absolute-editor-app-path>"
```

The donor session uses `new` to create the scratch document and return its
window ID and project ID. `save-new` and `discard-new` take the window ID and
project ID as the fourth and fifth arguments. They act only when exactly one
untitled document with both IDs is open. Otherwise they refuse and leave the
document open.

`empty` checks that there are zero open documents.
`check` verifies the only open document's path without modifying it. `save` saves
and closes it. `discard` closes it without saving. A successful call exits 0
and prints the supplied project path. If the document is still loading,
`check` exits nonzero and reports `still loading (3)` on stderr. Other
failures also exit nonzero with a diagnostic, including an unexpected document
count, a path mismatch, invalid arguments or an Apple event error. For a
loading diagnostic, recheck the path once the document is ready. For other
refusals, verify the arguments, app and document state with the
[native recovery procedure](native-verification.md#serialized-native-work-and-stability)
before retrying. Use
`open -a "<absolute-editor-app-path>" "<absolute-project-path>"` to open a
project for direct Lua or AppleScript work.

For an owned leftover project, `discard-path` takes the same arguments and
closes the matching open document without saving, even when other documents
are open. It resolves symlinks when matching paths. Success prints the supplied
project path and exits 0. A missing match reports the requested path and exits
nonzero. Follow the [health checks and ownership procedure](native-verification.md#native-adapter-procedure)
before using this action.

## Native donor projects

Run `native_lua.py donor --output NEW.cmproj` with exactly one of `--effect NAME`,
`--behavior NAME`, `--transition NAME`, or `--callout NAME`. Use a native
inventory name for effects, behaviors and transitions. For callouts, use the
filename stem from the running editor's `Contents/Resources/AnnotationsBin/Callout`,
such as `32-basic-speech-bubble`. The reserved name `cleared-media` creates the
transparent zero-stroke Bold rectangle that `media_replacement.py clear` takes as
its template. The output must be a new bundle in an existing
directory. The usual `--editor-app` and `--timeout` overrides apply.

The session requires the sole Camtasia Mac 2027.0.2 editor with zero open
documents and agentic workflows enabled. It creates an untitled document,
adds a callout and the requested object, saves the new bundle, and closes it.
Effect, behavior and transition donors use a two-second source-free callout at
timeline zero. Transition donors have a one-second incoming transition. The
command takes no target project. Inspect the saved donor for Camtasia-assigned
clip IDs before passing it to a JSON helper. That helper's compatibility checks
still apply, including matching effect or behavior owner types and any required
owner clocks.

Success prints JSON with the bundle path in `candidate`, the digest of its
`project.tscproj` in `candidateSha256`, the editor identity, the requested kind
and name, and the insertion and project validation results. Rendering requires
a separate check. Exit 2 reports argument syntax errors. Exit 1 reports a
refusal or native failure, including an existing output, missing preset,
unsupported editor, failed insertion or invalid save. The session attempts to
close its scratch document unsaved after a confirmed no-op, Lua error, save
failure or late output collision. It preserves any existing output. If Lua
execution or an Apple event fails without a confirmed outcome, or the session
cannot verify and close its scratch document, preserve the document and any output and follow the
[native recovery procedure](native-verification.md#serialized-native-work-and-stability).

## Object model

- `Camtasia.currentProject` has the properties `editFPS` (705600000),
  `canvasWidth`, `canvasHeight`, `numTracks`, `tracks` and `mixer`.
- `tracks[i].mediaVector` follows the scene-0 lane order and clip start order.
  Media expose no clip ID. `timeRange.start` and `.duration` are project ticks.
- The geometry parameters `xPosition`, `yPosition`, `xScale`, `yScale` and
  `cropLeft`/`Top`/`Right`/`Bottom` correspond to `translation0`/`1`,
  `scale0`/`1` and `geometryCrop0`–`3`, read with `:valueAtTime(ticks)`.
- `getNumberOfEffects` counts effects and behaviors.
  `getNumberOfVisualAnimations` counts visual animation intervals. Both are
  properties, not methods.

## Construction

- `P:createEffect(name)` with `media:addEffect(effect)` covers every
  `Camtasia.effectLibrary.visualEffectNames` entry, using native defaults.
- `P:createBehaviorEffect(name)` with `media:addBehaviorEffect(effect)` adds a
  behavior spanning the clip: its `start` is 0 and its `duration` equals the
  clip's. A tool that later changes the clip duration must also change the
  behavior's. Presets whose middle phase holds still: `fade`, `flyIn`, `scale`,
  `explode`. Others loop: `reveal` pulses opacity to 0.45 and `popUp` wobbles.
  `P:createCustomBehaviorEffect` takes edge and center objects built from raw
  integer codes and is not wrapped.
- `P:createTransition(name, ticks)` with `media:addLeftTransition` or
  `addRightTransition` writes a lane transition with that full duration.
- `P:addCannedAnimation(media, name, Camtasia.TimeRange(start, duration))`
  takes a clip-relative range. `Scale Up` keyframes scale to 1.25 and holds
  there, so it is not an entrance.
- `Camtasia.speech.addDynamicCaptions(media[, "block"|"scrolling"])` adds a
  dynamic-caption Callout for the clip's source transcription. Omitting the
  style uses the build default. Use `native_lua.py captions PROJECT --clip-id
  ID --style block|scrolling --output CANDIDATE` with a scene-0 clip carrying
  audio and a new sibling `.tscproj` path. The saved callout has its own ID and
  clock. Word points belong to the selected audio source track. Follow the [headless caption workflow](captions.md#headless-dynamic-caption-workflow)
  for known-word staging and MP4 verification.
- `Camtasia.speech.injectTranscription(media, transcript)` replaces the source
  transcription. `Camtasia.Transcript():addWord(text, startTicks, ticks,
  confidence)` builds the transcript. Only the onset is stored, and points are
  sorted. `captions.py set-transcription` covers this offline and is preferred.
- `Camtasia.outputSingleFrame(ticks, path[, width, height])` writes a
  composited PNG matching the exported frame.

A native save after any of these renumbers IDs from 1. Read IDs again.

## Timing edits

Pass a saved `.tscproj` and a new sibling `--output` file. Split, trim and
stretch also take the source project’s scene-0 top-level `--clip-id`.

- `split --at SECONDS` takes an absolute timeline position.
- `trim [--start SECONDS] [--end SECONDS]` takes amounts to remove. Omitted
  amounts default to zero.
- `split` and `trim` put new video edges on the project frame grid. Audio-only
  `AMFile` edges can land on any whole project tick. A `StitchedMedia` target
  stays on the frame grid even when every segment is audio: subframe cuts on
  audio-only stitches have no 2027.0.2 saved and rendered evidence yet.
- `stretch --factor RATIONAL` scales the duration. The runner passes the
  numerator and denominator as integer literals for Lua to divide at the
  native call. A clip can end at the next clip's start. See `stretch` in the
  script for the supported range and refusals.
- `ripple --start SECONDS --duration SECONDS [--track N] [--stitch]` deletes
  a range and moves later media earlier. Pass a 1-based scene-0 lane with
  `--track` or omit it for project scope. Pass `--stitch` to request native
  stitching of eligible survivors. If the selected scope contains only
  `AMFile` clips, start and duration can be any whole project ticks. In other
  scopes both edges must land on whole project frames. Ripple refuses invalid
  lanes, nonpositive durations and ranges outside the project timeline.

Stdout uses the `camtasia-native-lua` schema version 1. `result.before` and
`result.after` carry Lua-read `start` and `duration` in ticks. Split returns
both pieces in timeline order in `result.after`. Ripple returns timing
lists for clips ending at or beyond the cut start within the selected scope.
Each row includes the 1-based `lane` and `position` at the time of the read.
Edits save to the candidate and preserve the source. `diffIgnoreIds` reports
`count`, `changes` and `truncated` from the saved candidate or an `error`
if that comparison is unavailable. Exit 0 reports success, 1 reports a
refusal or native failure, and 2 reports invalid CLI syntax. Errors go to
stderr.

After a confirmed Lua failure in an edit session, the runner attempts to
close the candidate unsaved. The discard command requires the candidate's
file path to match the sole open document. The candidate file stays on disk.
If the outcome is unknown or the discard fails, preserve the document state
and follow the [native recovery procedure](native-verification.md#serialized-native-work-and-stability).

Reinspect the saved candidate for renumbered IDs and export it to verify
rendered timing. See `split`, `trim`, `stretch` and `ripple` in
`skills/camtasia-project/scripts/native_lua.py` for argument validation and
refusals, and `edit` and `session` for reporting and candidate retention.

### Native timing target scope

1. Limit this exception to `split`, `trim`, `stretch`, `ripple`, `audio-range`,
   `hold`, `stitch`, `group` and `smartfocus` in `native_lua.py`
   on Camtasia Mac 2027.0.2 (build 2027.147). The native `Q1` probe could
   enumerate scene-0 tracks and their top-level media but found no Lua handle
   for an existing nested child. The smallest probe is to open a saved project
   with one populated group and attempt to obtain its existing child's media
   handle from the group exposed in `tracks[i].mediaVector`.
2. For `split`, `trim`, `stretch` and `smartfocus`, resolve the clip ID across all scenes
   and nested containers in the saved JSON. Refuse a missing or ambiguous ID,
   a nested clip, or a clip outside scene 0 before opening a candidate. Bind
   only the located scene-0 top-level clip through its verified lane, position,
   start and duration.
3. For `ripple` and `audio-range`, inspect top-level clips on the named
   scene-0 lane or all scene-0 lanes for project-scope `ripple`. Before opening
   a candidate, refuse projects with more than one scene and intervals with an
   edge strictly inside an in-scope `Group` or `StitchedMedia`.
4. For `audio-range`, apply the same edge check to the interval including both
   ramps. Bind the affected clips by lane, position, start and duration. For
   linked A/V, address the top-level wrapper in Lua and read the saved audio
   parameters from its audio payload.
5. For `hold`, refuse projects with more than one scene. The selected source
   must be a scene-0 top-level `VMFile` or `UnifiedMedia` clip. Both types were
   verified natively on PR #136: [linked A/V](https://github.com/jbaruch/agentic-camtasia/pull/136#issuecomment-7680452692)
   and [video-only](https://github.com/jbaruch/agentic-camtasia/pull/136#issuecomment-7680829788).
   A top-level `ScreenVMFile` (a screen recording without audio) is also
   allowed. Camtasia saves its hold as a `ScreenIMFile`:
   [issue #8 native record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7709403517). A linked recording (`UnifiedMedia`
   with a `ScreenVMFile` video child) is also allowed. Its hold is a standalone
   silent `ScreenIMFile`, and the wrapper and its audio stay unchanged:
   [linked recording record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7713524568).
   Refuse `Group`, `StitchedMedia` and other containers at the selected time.

6. For `stitch` and `group`, require a single scene.
7. For `stitch` and `group`, bind only top-level non-container targets.
8. For `group`, require every selected video or audio clip's span from
   `mediaStart` through `mediaStart + duration` to fit the selected source
   stream's range after conversion from the stream's `editRate` to project
   ticks. A still image (`IMFile`) has a one-frame stream that Camtasia holds
   for the whole clip, so require only `mediaStart` 0. Native evidence:
   [PR #164](https://github.com/jbaruch/agentic-camtasia/pull/164).

9. For `smartfocus`, the located clip must be a `ScreenVMFile`. Emit the
   duration as an exact Lua ratio. After the save, find the recording by its
   original lane, position and timing, since Camtasia can renumber IDs, and
   require `scale0` keyframes that differ from the original's. Native evidence:
   [PR #185](https://github.com/jbaruch/agentic-camtasia/pull/185#issuecomment-7718632730).

### Native timing evidence

The ripple run used Camtasia Mac 2027.0.2 (build 2027.147) on macOS 27.2
at head `8ed684e`. The batch used AppleScript create/save, Lua seeding,
three ripple runs, native readback and headless MP4 export with ffprobe.
Every command succeeded and readback reported zero mismatches.

| Scope | Saved lane 3 timing | Lane 4 witness | Headless MP4 |
| --- | --- | --- | --- |
| Source | `UnifiedMedia` 1–7 s, `VMFile` at 8 s | 6 s | 8.5 s / 255 frames |
| `--track 3` | `UnifiedMedia` 1–3 s and 3–5 s, with source offsets 0 s and 4 s. `VMFile` at 6 s. | 6 s | 6.5 s / 195 frames |
| `--track 3 --stitch` | `StitchedMedia` 1–5 s, with children at local 0–2 s and 2–4 s and source offsets 0 s and 4 s. `VMFile` at 6 s. | 6 s | 6.5 s / 195 frames |
| Project scope | Same as `--track 3` | 4 s | 6.5 s / 195 frames |

All three edits removed source seconds 2–4. The flash and tone onsets moved
from 2.5 and 5.5 s to 2.5 and 3.5 s and agreed within one frame. The blue
clips retained their 0.5 s durations.

A second run at the head with the scope refusals and the audio-only grid
allowance covered the remaining variants:

| Case | Saved timing after edit | Other lane | Headless MP4 |
| --- | --- | --- | --- |
| Project scope `--stitch` on the A/V seed | `StitchedMedia` 1–5 s, children at local 0–2 s and 2–4 s with source offsets 0 s and 4 s. `VMFile` at 6 s. | 4 s | 6.5 s, flash and tone at 2.5 and 3.5 s |
| `--track 3 --start 3.01 --duration 1.01` on an audio-only lane (`AMFile` tone 1–7 s) | `AMFile` 1–3.01 s and 3.01–5.99 s, source offsets 0 s and 3.02 s | 6 s | 6.5 s, tone onsets 2.500 and 4.490 s |

Saving a seed document immediately after `createMedia` crashed Camtasia in its
asynchronous loudness analyzer. Waiting for analysis before saving avoided it.

A third batch at `b477e5d` reran all five ripple variants (`--track 3`, `--track 3
--stitch`, project scope, project scope `--stitch` and the audio-only subframe
cut). It passed each candidate through the two-cycle `native_roundtrip.py
--schema` save/reopen. Every candidate reported `ok: true`, `saveReopen: true`,
no readback mismatches and a passing schema audit. After the roundtrip, the
project-scope `--stitch` and audio-only candidates kept the timing and MP4
markers shown above.

[Native ripple verification record](https://github.com/jbaruch/agentic-camtasia/pull/119#issuecomment-7664676363) ·
[Second record](https://github.com/jbaruch/agentic-camtasia/pull/119#issuecomment-7665171503) ·
[Roundtrip record](https://github.com/jbaruch/agentic-camtasia/pull/119#issuecomment-7665263962)

In two native verification runs on macOS 27.2, the foreman used Camtasia Mac
2027.0.2 (build 2027.147, project format 10.0). Each edit started from a
disposable project created and saved through AppleScript, with a six-second
linked A/V take placed through Lua. The saved baseline was one `UnifiedMedia`
at 1 s with duration 6 s and `mediaStart` 0 s. Lua before/after timing matched
the saved JSON for each edit.

| Operation | Saved timing after edit | Headless MP4 |
| --- | --- | --- |
| `split --at 4` | Two `UnifiedMedia` clips. The first starts at 1 s with duration 3 s and `mediaStart` 0 s. The second starts at 4 s with duration 3 s and `mediaStart` 3 s. | 7.0 s, video and audio, no silence gap at the join |
| `trim --start 1 --end 1` | Start 2 s, duration 4 s, `mediaStart` 1 s | 6.0 s, video and audio |
| `stretch --factor 3/2` | Start 1 s, duration 9 s, scalar `3/2` | 10.0 s, video and audio |

[Foreman's native verification record](https://github.com/jbaruch/agentic-camtasia/pull/115#issuecomment-7662827241)

## SmartFocus

Run `smartfocus PROJECT --clip-id ID --duration SECONDS --output CANDIDATE` on a
top-level `ScreenVMFile`. It calls `Camtasia.applySmartFocus(m, seconds)`, which
adds one zoom interval ending at the focus point Camtasia finds in the
recording's cursor data. Success reports `savedFocus` with the saved `scale0`
keyframes; a save without a zoom fails. Native record:
[PR #185](https://github.com/jbaruch/agentic-camtasia/pull/185#issuecomment-7718632730). See [animations](animations.md#smartfocus).

## Frame hold

Run `hold PROJECT --track N --at S --duration S --hold-track M --output CANDIDATE`.
Use 1-based scene-0 lane numbers and choose a higher, visible, unlocked,
nonmagnetic destination lane. Its interval must be clear. The runner inserts
an overlay at the requested timeline time. Existing clips keep their timing
and the source audio continues through the overlay. It writes a new sibling
`.tscproj` using the timing edit contract.

Select a top-level `VMFile`, a screen recording without audio
(`ScreenVMFile`), or a linked clip with a `VMFile` or `ScreenVMFile` video
child. The start is inclusive and the clip end is exclusive. Both
times must be expressible in whole project ticks and frames. Camtasia takes
a clip-relative offset and applies the media in-point when choosing the frame.
Success reports `savedHold` with the saved type (`IMFile`, or `ScreenIMFile`
for a screen recording), start, duration
and `mediaStart` in project ticks. Render the candidate to check the picture
and audio. The native probe verified clip-relative timing for an unstretched
`VMFile` with a nonzero source in-point. Stretched clips were verified on
Camtasia Mac 2027.0.2 (build 2027.147) with scalars 1/2 and 2. The saved hold's
`mediaStart` equals the clip's `mediaStart` plus the clip-relative offset
divided by the scalar: 3.0 s for 1/2 and 1.5 s for 2 in the probes. Roundtrip
and export passed, and the held frame matched the mapped source frame (PSNR
28.4 dB for 1/2 and 28.5 dB for 2, against at most 17.6 dB and 19.1 dB for the
adjacent frames). Record: [PR #152 verification](https://github.com/jbaruch/agentic-camtasia/pull/152#issuecomment-7684081668).
Linked A/V holds, unstretched and with scalar 2, were verified on the same
build: the held picture matched the mapped source frame and the audio
waveform continued through the overlay. Export level follows the project's
loudness normalization once Camtasia has analyzed the source. Records:
[linked A/V](https://github.com/jbaruch/agentic-camtasia/pull/152#issuecomment-7684191890) ·
[stretched linked A/V](https://github.com/jbaruch/agentic-camtasia/pull/152#issuecomment-7684230186).

## Audio range edits

Run `audio-range PROJECT --track N --start S --duration S --ramp S --mode MODE --output CANDIDATE`.
Track numbers are 1-based. Start is absolute timeline time. Start, duration,
and ramp use seconds expressible in whole project ticks. The ramp must be
positive. The fade-out ends at the range start and the fade-in begins at the
range end. The entire interval including both ramps must have continuous
top-level audio coverage on the lane. Use `silence`, `volume`, or `restore` for the mode. Pass
`--volume V` only with `volume`. See `audio_range` in
`skills/camtasia-project/scripts/native_lua.py` for argument limits.

The runner checks the lane, range coverage, and arguments before creating or
opening a candidate. It writes a new sibling `.tscproj` through the native
document session. The source stays intact. The schema version, exit statuses,
and candidate retention follow the timing edit contract. Before and after
timing arrays list the affected clips in lane order. The report also includes
`diffIgnoreIds` and `volumeKeyframes`. Each `volumeKeyframes` entry names the
saved lane, position, and clip ID, with a `keyframes` array of saved
`{time, value}` pairs. Times are stored in clip-relative ticks. The array
includes any neighboring ramp points and is empty for a scalar volume.
Restore removes the range's keyframes.

Native readback matched the saved 1–7 s linked A/V clip on Camtasia Mac
2027.0.2 (build 2027.147), macOS 27.2, at head `b85646c`. A rerun at `7b68bd1`
with explicit ramps reproduced the same keyframes and RMS levels. There,
`native_roundtrip.py --schema` saved and reopened each candidate with
`ok: true`, `saveReopen: true`, no readback mismatches and a passing schema audit.
[Native verification record](https://github.com/jbaruch/agentic-camtasia/pull/121#issuecomment-7665206168) ·
[Roundtrip record](https://github.com/jbaruch/agentic-camtasia/pull/121#issuecomment-7665368703)

| Edit | Saved volume keyframes (clip-relative seconds → value) | Headless MP4 decoded RMS |
| --- | --- | --- |
| Source | None | −20.78 dB throughout the clip |
| Silence at 2 s for 1 s with `--ramp 0.05` | 0→1, 0.95→1, 1→0, 2→0, 2.05→1 | −101.8 dB or lower in the four range windows |
| Volume 0.4 at 4 s for 1 s with `--ramp 0.1` | 0→1, 2.9→1, 3→0.4, 4→0.4, 4.1→1 | −28.75 to −28.77 dB in the range windows |
| Restore the silenced range with `--ramp 0.05` | None | −20.78 dB throughout the clip |

## Separate or remove linked audio

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" audio-split PROJECT \
  --track N --at SECONDS --mode separate --output CANDIDATE
```

Use a single-scene Camtasia Mac 2027.0.2 project and a new sibling `.tscproj`
for the candidate. Select one top-level linked A/V file clip with a 1-based
lane and an absolute timeline time in whole project ticks. The start is
inclusive and the end is exclusive. Groups, stitched clips, standalone
streams, and ambiguous selections are refused before opening the candidate.

`--mode separate` produces a video clip and an audio clip on distinct lanes.
`--mode remove` leaves only the selected clip's picture on its original lane.
The report includes Lua timing before and after the edit, the ID-insensitive
saved diff, and `savedStreams` with the matched `VMFile` and, after separation,
`AMFile`. The runner checks that the saved streams retain the linked clip's
start, duration, and media start and refer to the original source streams even
if Camtasia renumbers IDs. An ambiguous saved stream match or a mismatch fails
the command and preserves the candidate for inspection. Loudness
normalization is outside this command. Use a headless MP4 export to verify
playback after the edit.

## Place a placeholder or empty Group

Use an existing 1-based lane in a single-scene project. The start and duration
must be whole project frames and ticks, with a nonnegative start and positive
duration. The interval must be clear on the selected lane. Clips on other lanes
can occupy the same interval.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" place "<project.tscproj>" --kind placeholder --track 1 --at 3 --duration 2 --output "<placeholder.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" place "<project.tscproj>" --kind group --track 1 --at 3 --duration 2 --output "<group.tscproj>"
```

Each command writes a new sibling candidate. The Group starts empty, even if
other lanes contain clips in its interval. Success reports `savedEntry` with
the saved `type` (`PlaceholderMedia` or `Group`), `start`, and `duration` in
project ticks, plus the ID-insensitive clip comparison. A placeholder also
reports its saved `width` and `height`. Verification requires the native
placeholder shape recorded below: no source, an empty `ident`, the canvas
dimensions, `scalar` 1, `mediaStart` 0 and `mediaDuration` equal to the
duration. Exit 1 reports a
refusal or native failure. The helper removes the copy after a preflight
refusal and preserves a candidate when the saved placement fails verification.
Use headless MP4 export to verify the rendered result.

An unreplaced placeholder renders into the MP4 as Camtasia's dashed card that
reads "Drag and drop media or assets here." Replace every placeholder before
delivery. An empty Group renders nothing.

The foreman verified this on Camtasia Mac 2027.0.2 (build 2027.147), macOS 27.2
and format 10.0 at `5c1eb60`. The input was a source-free callout project from
`native_lua.py donor`. A 2 s placeholder and a 2 s empty Group were placed on an
empty lane at 3 s. Each saved as `PlaceholderMedia` or `Group` from 3 to 5 s and
left the existing callout unchanged. The saved `PlaceholderMedia` had no
source-bin entry, an empty `attributes.ident`, `attributes.width` 1920 and
`attributes.height` 1080 (the canvas), `scalar` 1 and `mediaDuration` equal to
its duration. Each passed `native_roundtrip.py --schema`
with `saveReopen` and no readback mismatches. At 4 s the headless MP4 showed the
placeholder card and nothing for the Group.
[Native verification record](https://github.com/jbaruch/agentic-camtasia/pull/135#issuecomment-7680261944)

## Stitch adjacent clips

`stitch` joins two existing top-level clips on a single-scene lane without
deleting time. Give their exact start times in either order. The clips must be
touching, unity-speed VMFile, ScreenVMFile or AMFile spans on the same source stream, with the
first source out-point equal to the second source in-point. Clips with lane
transitions are outside this route.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" stitch "<project.tscproj>" --track 1 --first-at 0 --second-at 2 --output "<stitch.tscproj>"
```

The report's `savedEntry` gives the saved StitchedMedia timing and both
children's stored timing and source offsets in project ticks. If the final
child's stored duration extends beyond the parent end, `effectiveDuration`
gives its playable duration. Check frames on both sides of the join after
headless export.

In the [PR #150 native record](https://github.com/jbaruch/agentic-camtasia/pull/150#issuecomment-7682798212), Camtasia Mac 2027.0.2 (build 2027.147)
on macOS 27.2 saved format 10.0. The source was a 640×360, 30 fps, 8 s
take placed as four VMFile spans. Stitch joined the first two into a 4 s
StitchedMedia, with child source starts of 0 s and 2 s. Schema save/reopen
reported no mismatches. All 240 exported frames matched the unedited control.

## Group existing clips

Select a nonempty half-open interval on an existing single-scene lane. The
Group occupies the entire interval, including any gaps. Each child starts at
its original timeline offset from the Group start. Partial overlaps are
refused. Use plain unity-speed VMFile, IMFile or AMFile clips on source track
zero. Image and audio clips need single-stream sources. The selected stream
must cover the full clip span. A still image holds its one-frame stream for
the whole clip, so an image must start at its source start instead. Linked A/V clips, containers, transitions,
and clips with effects, animations or edited geometry are outside this route.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" group "<project.tscproj>" --track 1 --start 1 --duration 4 --output "<group.tscproj>"
```

The native edit recreates the source ranges on one Group lane and removes the
original entries. The Group uses the canvas dimensions by default. Pass both
`--width` and `--height` to set explicit bounds. The report confirms the saved
dimensions, relative child clocks, source in-points and ID-insensitive
comparison. Export the input and candidate to check visible equivalence at
the default size.

In the [PR #150 native record](https://github.com/jbaruch/agentic-camtasia/pull/150#issuecomment-7682798212), Camtasia Mac 2027.0.2 (build 2027.147)
on macOS 27.2 saved format 10.0. The source was the same 640×360, 30 fps, 8 s
take as in the stitch test. The 4 s Group preserved both selected VMFile
clips' absolute starts at 5 s and 7 s. Schema save/reopen reported no
mismatches. All 240 exported frames matched the unedited control.

## Import and place media

Use a local media file on a clear single-scene lane. Camtasia checks
`canLoadSource` before constructing the media. Supply `--duration` for
still images such as SVG. With no override, moving media such as Lottie
uses its native duration. An override for moving media must fit within its
native duration. Both the placement and duration must land on whole project
frames. When the native duration is needed to check for overlap or frame
alignment, Lua checks it before adding the clip to the lane.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" import "<project.tscproj>" --media "<graphic.svg>" --track 1 --at 0 --duration 3 --output "<svg.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" import "<project.tscproj>" --media "<animation.json>" --track 1 --at 0 --output "<lottie.tscproj>"
```

As with `timeline.py add-source`, keep the source file in place. The sibling
candidate references it from its current location and the report confirms
that the saved source resolves to the requested file. Use self-contained
SVG or Lottie files or retain their dependencies alongside them. Run a
schema roundtrip and headless export to check the imported artwork.

In the [PR #150 native record](https://github.com/jbaruch/agentic-camtasia/pull/150#issuecomment-7682798212), Camtasia Mac 2027.0.2 (build 2027.147)
on macOS 27.2 saved format 10.0. The self-contained SVG reopened as a 3 s
IMFile and the Lottie JSON as a 2 s VMFile. Both passed schema save/reopen
with no mismatches after AutoSave recovery snapshots were moved aside.
Headless MP4 exports of the same candidates rendered the SVG rectangle in
solid red at 8–11 s and the Lottie fill in green at 8–10 s. The decoded
samples at 7.5 s matched the original take.
[PR #150 headless export record](https://github.com/jbaruch/agentic-camtasia/pull/150#issuecomment-7683683170)

A screen recording without audio imports as a `ScreenVMFile`. Camtasia Mac
2027.0.2 saved one this way, and `hold` and `stitch` accept it. The matte
owners built from it passed roundtrip and export.
[Issue #8 native record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7709403517)

See [AutoSave cleanup](#autosave-cleanup) for imported media.

## Library insertion

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" library-insert PROJECT \
  --asset PATH --track N --at SECONDS --output CANDIDATE
```

Pass a single-scene Camtasia Mac 2027.0.2 `.tscproj` and a new sibling
`.tscproj` for the output. Select an existing scene-0 lane with the 1-based
`--track` and an absolute whole-frame time with `--at`. Pass a staged
`.assetproj` or a `.asset` directory with exactly one internal project.
The runner checks that the asset fits the lane and that relative source-bin
files resolve inside the staged asset directory. It validates the original
project before copying media to the same normalized relative paths in the
target bundle. It preserves existing source references, reuses files with
identical bytes, and refuses conflicts before writing.
Keep the asset and the target bundle media available through native verification.

The editor creates a Group from the asset path and inserts it on the requested
lane. The command reports the original lane clip count as `result.before`
and the inserted Group's `start` and `duration` in ticks as `result.after`.
The saved Group must match the Lua timing. The report includes `diffIgnoreIds`
from the saved candidate and `stagedFiles` listing the newly copied paths
relative to the target bundle. On failure, the command retains the staged
media with any candidate it keeps for recovery. If the command leaves no
candidate of its own, it removes its copies and reports the rollback. The
[timing edit exit codes](#timing-edits) and candidate retention rules apply.
See [AutoSave cleanup](#autosave-cleanup) for media-backed insertions.
Run a [schema roundtrip](native-verification.md#native-adapter-procedure) and
headless export to verify the Group and any source-backed child. See
[staged asset requirements](library.md#insert-a-staged-asset-by-path).

## AutoSave cleanup

Camtasia 2027.0.2 writes a crash-recovery snapshot to
`~/Library/Application Support/TechSmith/Camtasia/AutoSave/` when a native
edit changes a media-backed project, for example `import`, `library-insert`,
`split`, `stitch` or `hold`. The snapshot survives save and close, and a later
open of the project raises "Project Recovered". Every successful
`native_lua.py` edit that saves a candidate runs this cleanup. A failed edit,
including one whose saved candidate fails verification, leaves snapshots alone.
It keeps the candidate and points to the native recovery procedure. Cleanup requires a
confirmed save and close with no documents open.
See the [operator-designated AutoSave owner contract in AGENTS.md](https://github.com/jbaruch/agentic-camtasia/blob/main/AGENTS.md#release-scope).
The command removes only new files whose `<UUID>-<pid>-<hex>.tscproj` name
has a PID field equal to the verified editor PID and whose `sourceBin[].src`
paths, resolved with symlinks followed from the AutoSave directory or from
the candidate's directory, equal the saved candidate's sorted resolved paths.
Camtasia writes snapshot sources relative to either location.
`autosaveRemoved` and `autosaveRetained` list removed and retained new file
names. A malformed snapshot, symlink or non-regular file with the verified editor PID stops cleanup before
any removals and is reported with the reason. A cleanup failure returns
`ok: false` and exit 1, keeps the candidate and any staged media, and reports
retained snapshot paths in `error` and `autosaveError`. If the directory
cannot be listed, the error names the directory. A failed unlink stops
further removals and the report lists any removals already completed.

## Editor behavior

AppleScript `open` sometimes stalled Camtasia's Opening window with an empty
progress bar, needing a relaunch. LaunchServices `open -a` opened the same
files reliably, so `native_lua.py` opens that way and brings Camtasia to the
front. A long editor session that had run many scripts produced the stall more
often. Start each batch with the [health preflight](native-verification.md#serialized-native-work-and-stability).
