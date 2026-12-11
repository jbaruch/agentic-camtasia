# Camtasia's in-app Lua API

These observations target Camtasia Mac 2027.0.2 (build 2027.147). The editor
runs Lua 5.4 scripts against its open document through the bundled
`Contents/Resources/CamtasiaMCP` server, whose one tool `run_camtasia_lua`
launches `Camtasia --run-lua SCRIPT`. `scripts/native_lua.py` drives it; the
command contract is in [the helper contract](helper.md#native-lua-authoring).

## Enabling it

- `defaults write com.techsmith.camtasia EnableAgenticWorkflows -bool YES`
- `defaults write com.techsmith.camtasia CMACFSAgenticWorkflows -bool YES`.
  This feature switch reveals **Settings → Advanced → AI Options → Allow AI
  agents to connect to Camtasia (Beta)**. Without it, `--run-lua` only shows
  "Camtasia is already running".
- Relaunch Camtasia. The first script of a session shows **Script Execution
  Request** (Cancel / Always Allow / Allow for this session). A person answers
  it; **Always allow script execution** in the same AI Options section persists
  the choice.

A script runs only with an open document. Without one, or before approval, the
tool reports `Timed out. Ensure Camtasia has an open project and retry.` after
about five minutes.

## Sandbox

The script environment has no `io`, `os`, `require`, `load` or `getmetatable`.
`print` output is discarded. An `error(message, 0)` message is returned in the
tool text, followed by `--- stderr ---` and the process log, so results travel
as an error message. Class tables are proxies: `pairs` lists no members.
Member names were read from `libCSMediaLib.dylib` strings and confirmed by calls.

Lua cannot save or export. Saving goes through AppleScript `save document 1`;
rendering goes through [headless export](helper.md#headless-export).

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
  dynamic-caption Callout lane for the clip's source transcription, in the
  build's default style.
- `Camtasia.speech.injectTranscription(media, transcript)` replaces the source
  transcription. `Camtasia.Transcript():addWord(text, startTicks, ticks,
  confidence)` builds the transcript. Only the onset is stored, and points are
  sorted. `captions.py set-transcription` covers this offline and is preferred.
- `Camtasia.outputSingleFrame(ticks, path[, width, height])` writes a
  composited PNG matching the exported frame.

A native save after any of these renumbers IDs from 1. Read IDs again.

## Editor behavior

AppleScript `open` sometimes stalled Camtasia's Opening window with an empty
progress bar, needing a relaunch. LaunchServices `open -a` opened the same
files reliably, so `native_lua.py` opens that way and brings Camtasia to the
front. A long editor session that had run many scripts produced the stall more
often. Relaunch Camtasia before a batch.
