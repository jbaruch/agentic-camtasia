# Mac build and project-format selection

Select Camtasia Mac 2027.0.2, build 2027.147, with project format `10.0`.
Read the app bundle’s `Contents/Info.plist` to verify the installed identity.
Check the project format and authoring client separately. All observations
about earlier builds and UI workflows below are non-executable historical
evidence. Use the [non-UI procedure](native-verification.md#native-adapter-procedure)
for current validation.

## Mac 2027.0.2 native checks

The installed Mac 2027.0.2 build is **2027.147** on macOS 27.2.1. Native saves
keep project format `10.0` and write authoring version `2027.0.2`. The native adapter and resource discovery target this version/build pair.

Historical evidence from the recorded 2027.0.2 native checks follows. A helper-authored 1080×1920 project with an AV source, a PNG source, an audio
transcription and a dynamic-caption Callout opened without repair dialogs. The
first native save normalizes, rather than rejects, the authored fields:
AV source streams share the audio sample rate as `editRate` (video range in
samples), `bitDepth` becomes 0, measured `integratedLUFS`/`peakLevel` replace
placeholders, absolute `src` paths become bundle-relative, clips gain default
`metadata` entries and explicit zero `geometryCrop0`–`3`, audio clips gain
`gain`, `loudnessNormalization`, `mixToMono`, `sourceFileOffset` and
`channelNumber`, image clips gain `trimStartSum: 1`, typed caption colour
descriptors collapse to bare doubles and authored clip IDs are renumbered.
The transcription keyframes are unchanged. The backed-up native adapter's
second save/reopen changes only the two source `lastMod` cache timestamps.

Use `--profile mac-2027.0.2` with `schema_audit.py` for this authoring identity
and format only. The profile includes `Border` and retains the Group-caption
and captioned-stitch checks. Omit `--profile` for raw audits of any build.
The native save passes the profile. The raw
upstream report retains only the known `transcriptionSet` omission. The resource
helpers read all 148 installed transition definitions and 32 LUTs. A rendered
export of the native save keeps the authored layout and word timing and reaches
the project's −14 LUFS `targetLoudness`. These checks do not rerun the earlier
per-feature native matrices on this build.

## Historical Mac 2026.2.5 typography and audio

These non-executable observations come from format-10 native saves and exports
on Mac 2026.2.5 (2026.136). The installed-resource comparison with 2026.2.4
found 2,525 byte-identical files, including presets, fonts and LUTs, plus three
additional noise-removal ONNX files.

Nine four-second native movies verify 1,080 decoded frames. Five complete decoded
video/audio pairs match: caption reopen, typography reopen, typography root/Group,
Group reopen and Rev reopen. The fitted-caption control retains all eleven words
and expected highlighting across all 120 frames. The 2026.2.4 and 2026.2.5 text
movies have different RGB bytes and identical decoded audio. The inspected frames
retain their visible layout; measured mean absolute RGB differences in the caption
regions are about 0.56 and 1.27 on the 0–255 scale for the two specimens. Keep
render baselines separate by build; these observations do not identify the internal
cause of the pixel difference or certify every font and layout control.

AI Noise Removal still saves `VSTEffect-DFN3NoiseRemoval`, bare `Amount: 0.8`,
`Bypass: 0.0` and native opaque processor metadata. Its UI still exposes Amount
and activation. No model selector was observed. The fixed noisy-speech control's
quiet-section RMS falls about 22.6 dB; projected SNR rises from 11.0 to 20.0 dB,
with fitted speech gain about −0.14 dB and measured alignment −528 samples.
Its two native stereo 16-bit, 44.1 kHz Wave exports reproduce all 176,400 sample
frames. This establishes the exercised cleanup result, not a comparison with the
earlier build's DSP output or a universal quality guarantee.

## Format-10 schema corrections

The 2027.0.2 profile retains corrections from historical, non-executable
Mac 2026.2.4 native probes. It
adds the demonstrated `Tiling`, `CursorSmoothing`, five gesture identifiers,
and native `WinCompression`/`Pitch` identifiers (see [audio](audio.md)). It also
admits `Vignette` and the spaced native names `CRT Monitor`, `Static Noise`, and `Torn Edge`,
the gesture category, and the boolean `sourceTrack.transcriptionSet` retained
by native recording and generated-transcription saves.
In a historical Mac 2026.2.4 format-10 export, the native `Tiling` preset
rendered repeated tiles with typed doubles `positionU.x`, `positionU.y`,
`positionV.x`, and `positionV.y` defaulting to 400, 0, 0, and 400, respectively.
It also adds the standalone `Caption` branch observed in historical VTT/SAMI
imports; see [captions](captions.md) for native entity, RTF, and timing results.
An independently saved/reopened native empty project also omits `sourceBin`;
the format-10 profile makes that root key optional. Semantic source-reference
checks still apply when media clips exist.
The profile also admits the natively rendered `TypeWinSVG` Sketch Motion Callout
and its single `DrawPercentageFade` drawing modifier. All twenty presets have
independent native rerenders over video and neutral gray, with inspected drawing
and Fade phases; see [Sketch Motion](advanced-features.md#sketch-motion-annotations).
All 41 native text-callout presets also have inspected independent rerenders.
The profile adds their five missing speech/thought-bubble and text-arrow shape
identifiers; see [text callouts](advanced-features.md#text-callout-presets).
All 32 current shape presets also have inspected independent native rerenders.
The profile adds `shape-star` and `shape-octagon`; see
[shape presets](advanced-features.md#shape-presets) for native fill opacity,
style-dependent geometry, and the misleading Abstract triangle filename.
Seven Blur/Highlight and six standalone keystroke presets have inspected native
rerenders and a matched source-only control. The profile adds the demonstrated
`TypeWinHighlighter`, `TypeWinSpotlight`, `TypeWinPixelate` and `MacKey` names;
see [processing annotations](advanced-features.md#blur-pixelation-and-highlight)
and [standalone keystrokes](advanced-features.md#standalone-keystroke-callouts).
Default/custom theme application, missing-theme-ID persistence, Arial font
replacement and fresh-process `.camtheme` import/export also have independent
native rerenders under this existing profile; see [themes](advanced-features.md#themes).
All 32 factory LUT filters also have inspected independent native sequence pairs
under this existing profile. Native `LutEffect` mirrors, filename dependencies,
static descriptor resaving and the measured control-audio difference are in
[color LUT filters](advanced-features.md#color-lut-filters).
Fresh native recordings also save `timeline.metadata` with source capture
dimensions such as `RecordingWidth: "3024"` and `RecordingHeight: "1898"`.
These are strings and remain separate from the resized project's numeric
`width`/`height`. The format-10 profile admits the native metadata object without
relaxing unrelated timeline fields.
These three visual presets use typed animated double parameters and native
`uiHints`; Torn Edge also uses bare booleans for its four edge switches.
Their eight-second native movies show scanlines/warping, visible grain, and
a transparent rough border respectively. Each saved project independently
reopened with its effect controls retained, and the three movies' decoded
audio hashes match. Preserve `metadata.effectIndex` and native wrapper/child
mirrors. The project effect name is distinct from the `.tsceffect` filename;
for example, `CRT Monitor` retains its space.

Native **Modify → Add Effects → Visual Effects → Vignette** is available even
when absent from the palette scan. The default saves bare numeric parameters
`Amount: -100.0`, `Size: 50.0`, `Roundness: 0.0`, and `Feather: 100.0` in
`categoryVisualEffects`, with wrapper/child mirrors and `effectIndex: "0"`.
Its native movie darkens the image perimeter while retaining the bright center.
Independent reopen retains all four controls; a fresh render reproduces the
decoded video and audio. Do not wrap these bare fields in animated doubles
merely because neighboring visual presets use that representation.

Native trimmed/styled media-property saves additionally retain `Colorize` on
wrapper/video mirrors, Callout and image owners. The format-10 profile adds this
exact effect identifier; the pinned upstream enum omits it. A 72-second native
pair and direct color controls verify output. See
[styled replacements](media-quick-properties.md#trimmed-and-styled-replacement).

An [installed-template project](https://github.com/jbaruch/agentic-camtasia/pull/156#issuecomment-7684753421)
saved, reopened and exported in build 2027.147 with `sourceEffect` on 13
`IMFile` clips, including children of `StitchedMedia`. The format-10 profile
admits the object on image clips, matching the upstream `VMFile` definition.

The [short/portrait/wide replacement](media-quick-properties.md#short-and-differently-sized-av)
probe needs no profile correction. Its portrait source has a 96000 track clock
and 32000 Hz audio; preserve those distinct native rates. Aspect fit, short-source
clamping and remembered-duration restoration have native render evidence.

Preserve unknown fields and investigate schema errors with a same-build
native specimen.

The matching profile also admits the native recorded-cursor identifiers absent
from the upstream enum; parameter and independent rerender contracts are in
[cursors](cursors.md). Upstream identifiers such as `CursorPhysics` remain
distinct from their UI labels.

The format-10 profile also admits the natively observed `Sepia` identifier.
The [effect-curve probe](advanced-features.md#visual-effect-parameter-curves)
uses native Callout Auto Animate and a trimmed 2× linked-video sequence. Their
saved effect curves, cleared constant and inspected exports establish this
identifier in the exercised build. The correction leaves unrelated enum values,
parameter shapes, categories and property rejection unchanged.

## Recorded-cursor smoothing

The 2026.2.4 probe uses an actual `ScreenVMFile` and the original TREC's recorded
pointer data, rather than a generated path. Native **Cursor Smoothing** saves
`CursorSmoothing` in `categoryCursorEffects`. The preset supplied integer
`moveTime: 705600000`, `delayTime: 176400000`, and `lingerDuration: 564480000`,
plus typed double parameters `easeType`, `enableLingers`, and `lingerBounds`.
The property panel displayed one-second movement, 0.25-second delay, easing,
and pause detection. These times use the project's 705600000-tick clock.

A matched bypass comparison at 500% cursor scale exposes visibly different
cursor locations and pauses at 4.5, 5.5, 6.5, and 7.5 seconds. Both movies are
eight seconds, 640×360 H.264. The independently reopened smoothed project
retained 500% scale, one-second movement, 0.25-second delay, easing, and pause
detection. Preserve the effect's scalar tick values separately from its typed
animated controls. The result establishes actual recorded-cursor processing;
it does not establish every click sound, keyboard overlay, or cursor preset.

## Recorded keyboard and windows

Recorded Keystroke and Window Spotlight use the separate
`categoryScreenRecordingEffects`. Their native names, tick/position controls,
recording dependencies, and independent rerenders are documented in
[recorded cursors and events](cursors.md#recorded-keystrokes-and-active-windows).
The format-10 profile admits their observed identifiers for this exact build.

The same profile adds 23 native left/right click identifiers missing from the
pinned upstream enum. `LeftClickScaling` and `categoryClickEffects` already
exist upstream. All 24 presets have positive native output and independent
reload/rerender evidence. The native generated-path specimens also establish
`CursorPath` for this build. Recorded overrides and generated-path keyframes use
different click representations; read [click editing](cursors.md#inserting-and-removing-clicks).

## Current native behaviors

All thirteen palette behaviors have native application/save, inspected phase
frames, and independent saved-project batch rerenders. The matching profile
adds six behavior names and ten phase-specific identifiers missing upstream.
Read [behavior phases](behaviors.md) for the complete entry/center/exit map,
mixed tick/second/rational controls, wrapper/video mirrors, and measured audio
comparison limits. The earlier seven-preset Mac 2025 result remains scoped to
that build; do not infer newer preset availability from its enum.

## Current native animations and geometry

Twenty-five saved animation/geometry specimens independently reload and render
decoded-identical output. They cover all twelve native presets, five easing
choices, Auto Animate, crop/corner pin, and short/retimed boundaries. The
format-10 profile adds native `MediaPath`; its typed point/Bézier curves remain
distinct from ordinary visual animation intervals. Read
[native animations](animations.md) for ownership, source-position tick clocks,
SmartFocus dependencies, negative keyframe starts, and coupled geometry.

## Current native transitions

The [native transition contract](transitions.md) adds 24 rendered presets plus
a clean control, with 25 independent editor reopen/rerender comparisons. The
matching format-10 profile adds 23 missing transition identifiers while keeping
other name/type/property constraints and exact-build scoping.

## Native gesture effects

All five current gesture presets were applied to the same generated eight-second
AV clip, independently saved/reopened, and inspected across native exported
frames. Their decoded audio hashes match; the added gestures change the picture.
Native identifiers and the omitted `categoryGestureEffects` enum value are
admitted only in the demonstrated format-10 profile.

| UI preset | `effectName` | Inspected behavior |
| --- | --- | --- |
| Tap | `tapGestureEffect` | Central indicator changes appearance on press/release, then disappears. |
| Double Tap | `doubleTapGestureEffect` | Two presses with an additional `gesture_midDuration` phase. |
| Tap and Hold | `tapAndHoldGestureEffect` | Press/hold/release; the pressed indicator remains visible at 2.5 seconds and is gone at 3.8 seconds. |
| Pinch | `pinchGestureEffect` | Two indicators converge; native `secondXPosition`/`secondYPosition` defaults are 250/100. |
| Swipe | `swipeGestureEffect` | Indicator moves from the center to the right; the second-position defaults are 250/0. |

The initial preset uses typed double parameters for mask position, phase
durations, color, and radius, with scalar `invertEffect`. The observed radius
is 44 and alpha 0.8. Keep native left/right edge modifiers and their metadata.
The inner `gesture_*Duration.defaultValue` numbers are **seconds** (for example
0.5), while effect `start`/`duration` and edge-modifier durations are **project
ticks**. The Tap specimen has outer duration 852364800 and fade durations
141120000; these are distinct from the inner phase controls. Native bounds can
be subframe. Preserve them rather than deriving an outer length by summing
inner defaults or multiplying every field whose name contains “Duration.”

## Feature discovery

Use `native_lua.py inventory` to inspect the installed effect and transition
resources. Use a saved 2027.0.2 project or a Lua-authored specimen and verify
rendering through the [native procedure](native-verification.md#native-adapter-procedure).
