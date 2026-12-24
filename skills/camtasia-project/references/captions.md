# Captions and transcripts

> Historical (non-executable): UI-produced observations in this reference, such as menus, dialogs, checkboxes, computer-use or mouse-helper captures, record how an earlier specimen was made. They are not instructions. Current work uses the non-UI helpers and routes in `native-verification.md`.

These structures were observed in the local Mac workflow and are corroborated
by the speaker-toolkit reference linked in [sources](sources.md). They are not
a universal caption schema for all Camtasia releases.

## Source recognition versus display

The dynamic-caption workflow stores words in
`sourceBin[].sourceTracks[].parameters.transcription.keyframes` on an audio
stream. Storage ownership does not determine the parameter's clock. The native
2026.2.4 WAV probe has a source-track `editRate` of 48000 and range 0–384000,
but its transcription point times use the **705600000-tick clock**: the first
word at 14112000 is 0.02 seconds, and the last observed word starts at
4710144600, or 6.675375 seconds. Dividing these values by the audio sample
rate would put the words far outside the eight-second source. Measure word
onsets and native display before choosing a clock for another representation.
Some recorded workflows use `%GAP` pause markers; preserve them when present,
without requiring the current native recognizer to emit them.
The display is a separate `Callout` with `def.modifier == "dynamicCaption"`.
Correcting display text alone may leave the source transcript unchanged.

Keep each recording's transcript separate. Map word times through source
selection, clip trims, speed, containers, and scene placement before using
them as timeline cut points or chapters. Never divide every timestamp by the
project edit rate or source sample rate solely because of the containing object.

## External recognition

Camtasia Mac 2027.0.2 recognizes speech with the bundled whisper.cpp
`ggml-tiny-q5_1` model. Dynamic captions render from whatever source points the
project holds: a TechSmith preview project captions a silent audio file from
authored points. `captions.py set-transcription` stores words from an external
recognizer, such as a larger Whisper model with word timestamps, as native
zero-duration points (`time == endTime`, `duration: 0`) on the 705600000-tick
clock and sets `transcriptionSet`. Twenty-one externally recognized words on a
helper-authored Mac 2027.0.2 project rendered at their onsets through a clip
with a one-second `mediaStart`, and a native save/reopen left them unchanged.
Correct the words with the same faithfulness rules as native recognition.

## Corrections

- Keep reliable native word onsets when correcting names and punctuation.
- Treat recognition, word timing, and editorial wording as separate tasks.
- Preserve pause markers deliberately; check gaps at sentence boundaries.
- When collapsing a false start, align the retained words with the actual
  delivery rather than the discarded lead-in.
- Make manual onset overrides occurrence-specific for repeated words.
- Review interpolated words against speech; interpolation is not measured timing.
- Keep corrected captions faithful to the meaning actually spoken.

The local workflow creates sentence blocks from punctuation using
`dynamic-caption-new-paragraph-for-each-sentence`. Caption styling can involve
both `def.font.size` and rich-text `fontSize` attributes. Preserve rich-text
range semantics. On the exercised Mac 2025.0.3 format-9 text callout,
`def.textAttributes.keyframes[].value[].rangeStart` and `rangeEnd` use UTF-8
byte offsets. The string `Unicode: café — 日本語` has 19 Python characters and
28 UTF-8 bytes. A whole-string `rangeEnd` of 19 omitted the Japanese suffix;
28 rendered the complete string. A CJK-capable font alone did not repair the
incorrect ranges. Check the byte range against the text and verify glyph coverage in decoded output.

## Headless dynamic-caption workflow

The combined block and scrolling workflow passed native MP4 verification on
Camtasia Mac 2027.0.2 (build 2027.147): both styles saved and reopened with
matching transcription, mapped onsets and highlight controls; repeated
960×540 exports showed the expected word highlights at the tested times. See
the [native run evidence](https://github.com/jbaruch/agentic-camtasia/pull/127#issuecomment-7677042082).
Use a saved disposable project with a linked A/V clip and follow the
[native preflight and recovery procedure](native-verification.md#serialized-native-work-and-stability).

`native_lua.py captions` checks the host's on-device transcription consent
before contacting Camtasia. This applies to the default style, `block`, and
`scrolling`. If consent is missing or false, the command exits with an error
before creating a candidate. Only the operator gives consent by running
`defaults write com.techsmith.camtasia EnableAITranscription -bool YES`
themselves. If a native operation times out after preflight, follow the
[native recovery procedure](native-verification.md#serialized-native-work-and-stability).

1. Run `native_lua.py captions` with the scene-0 A/V clip ID, `--style block`
   or `--style scrolling`, and a new sibling `.tscproj` output. Inspect the
   saved project with `captions.py inspect`. Read the source ID and zero-based
   source-track index from `audioUses` and the new callout ID from `displays`.
2. Use `captions.py set-transcription` on that saved candidate to stage known
   words and their measured source-relative onsets. Set `replace: true` in the
   spec when intentionally replacing native recognition. Use `captions.py
   map` with the saved A/V clip ID to confirm the projected timeline onsets.
3. On a fresh native display, do not set `start` or `duration` with
   `captions.py set-display`: the native display already spans its source, and
   its default `DropShadow` makes the bounds guard refuse the edit. Set only a
   contrasting current-word colour through the existing static controls. For
   other eligible displays, `set-display` can set bounds to the intended
   frame-aligned interval. Keep the native placeholder and style. Stage each
   edit to a new sibling project so relative media paths still resolve.
4. Run `native_roundtrip.py --schema` on the final candidate with the pinned
   schema and exact editor. Read IDs again and compare the saved word points,
   mapped onsets, display bounds, and highlight controls. Export through
   `export.py` to a fresh MP4. Sample decoded frames inside successive word
   intervals and check that the highlight colour lands on the readable expected
   word in both styles. Repeat the export at the same seek points to check timing
   reproducibility.

## Historical native generation, source edits, and styling

The earlier native probe imported an eight-second synthetic-speech WAV, added
it to the timeline, and used a native dynamic-caption style. Camtasia generated
20 source word points with `type: "string"` and retained
`sourceTrack.transcriptionSet: true`. TechSmith documents
[on-device transcription and source binding](https://support.techsmith.com/hc/en-us/articles/26713588518413-Dynamic-Captions-Best-Practices).
The inspected installation includes its speech model under
`Resources/models/speechToText`. Trimming a timeline clip does not shorten the
underlying source that the recognizer processes; do not infer recognition cost
or scope from the visible clip duration alone.

The generated display is a `Callout` with `def.modifier: "dynamicCaption"`.
Its native `def.text` remains the preset's `ABC` placeholder while actual words
come from the source transcription. Replacing that placeholder with a transcript
does not reproduce the measured native workflow. The palette/menu add action
created a 60-second display despite the eight-second audio. **Modify → Duration**
bounded it to eight seconds before export. Check both source and display bounds.

Selecting the audio in the Dynamic Captions tool exposes individual editable
word fields. Changing one occurrence of `synthetic` to `SYNTHETIC` changed only
that source point's value; all 20 `time`, `endTime`, and `duration` values stayed
unchanged. Deleting the display and adding a different native style preserved
the edited source transcription. A separate project copy retained its original
lowercase word, confirming that the intended project's source data was edited.
Preserve measured subframe onsets; do not quantize these points to video frames.

The Arial two-line style rendered complete text blocks. The Bebas three-line
word-red style rendered the current word in red at the source word boundaries.
Its native **Split captions by sentence** checkbox saves
`dynamic-caption-new-paragraph-for-each-sentence: 1.0`. Word styling also uses
`dynamic-caption-current-word-enabled` and its color/stroke/scale companions;
preserve the native font, layout, easing, and past/future-word controls instead
of reconstructing a style from one flag. Both specimens independently reopened.
The edited transcript and sentence setting survived, and a fresh word-red export
after reopening has identical decoded video and audio to the first export.

## Dynamic caption backgrounds

Mac 2026.2.4 (2026.132), format 10, saves independent block and active-word
backgrounds in the existing dynamic `Callout.def`. The
[caption helper contract](helper.md#caption-json-editing) points to the script
anchors that own accepted inputs, parameter representations and validation.

The isolated native saves use bare JSON numbers. Block opacity 70% saved alpha
`0.699999988079071`; its Radius changed from `24.0` to `48.0`. Word background
opacity 85% saved alpha `0.850000023841858`; Scale 40% to 20% changed extra size
from `0.4` to `0.200000002980232`. Its Radius changed from `6.0` to `18.0`, and
Time from `0.1` to `0.25`. Native hex choices `#204080` and `#20C060` changed
their separate saved RGB channel entries without changing alpha. The color
well displayed alpha 1 while background opacity was zero. Text color, text
scale, stroke, glow, word easing and block transition remained separate controls.

Eight isolated native saves establish the twelve fields: block opacity/radius/RGB
and word opacity/scale/radius/time/RGB. The helper's combined definition matches
the UI-saved definition. Both native exports have identical complete decoded
RGB and PCM; the inspected frame shows the rounded navy block and green active-
word rectangle behind the red word. No font or proprietary preset is distributed.

The batch contains nine four-second movies and 1,080 checked highlight frames.
Five complete decoded RGB/PCM comparisons match: native UI against helper,
helper against its same-process reopen, zero background alpha against baseline,
root against Group containment, and Group against its same-process reopen.
Independent block-only and word-only controls isolate both backgrounds; every
movie retains identical decoded audio. Five helper candidates retain their
payloads, source data and bundled recording/WAV bytes. Native saves change
thumbnail/duration caches; the Group additionally remaps clip IDs, fills neutral
child lane defaults and drops its unused neutral root-lane attributes. The
reopened root helper's saved JSON is byte-identical; the Group changes only its
thumbnail cache. These checks retain each caption/source/ancestor clock.

## Active-word stroke color and glow

Mac 2026.2.4 (2026.132), format 10, saves the current word's stroke color and
glow as bare numeric entries in its existing dynamic `Callout.def`. The probe
retained the ordinary white text outline, active-word fill and highlight flag,
source recognition, native placeholder, rich ranges and all clip/source clocks.
It used the existing word Stroke Weight control at 8 and no word background.

Choosing native stroke color `#2050D0` changed only its RGB entries, saving
`0.125490196078431`, `0.313725490196078` and `0.815686274509804`. Stroke opacity
65% then changed its separate alpha to `0.649999976158142`; Glow 20 changed its
radius from `0.0` to `20.0`. Each step also updated native reset bookkeeping.
The new values introduce no source IDs, external resources or timed parameters.

Version 0.60.0's ten native movies contain 1,200 mapped highlight frames and
identical decoded PCM. Separate RGB, opacity and glow controls produce different
decoded picture. The inspected frame shows the blue word outline around red
active text. A second comparison retains the same text and color with word extra
width zero; its inspected frames isolate the softer halo from Glow 20.

The complete native before/after payload differs only at those five definition
entries and the observed reset/command bookkeeping. Staged root and Group
edits differ only at the five entries. Their recognized-word and cue maps,
source-bin data, bundled recording and WAV bytes remain unchanged. Native root
and isolated-glow saves retain the complete parsed input payload. The Group
save only remaps the three clip IDs, adds observed neutral child-lane defaults
and removes its unused neutral root-lane attributes.

Four complete decoded RGB/PCM comparisons match: native UI against helper,
helper against its same-process reopen, root against Group, and Group against
its same-process reopen. Both reopened project JSON files are byte-identical.
Every export returned to its expected editor document without an unsupported-
feature prompt. All current specimens pass the exact-build schema profile and
native-compatibility checks. Other display controls and RTF forms remain pending.

## Block-transition selection and reversal

Mac 2026.2.4 (2026.132), format 10, saves the native Block Transition choice in
the existing dynamic `Callout.def`. Selecting **Slide Left** changes only
`dynamic-caption-block-transition-name` to `"SlideLeft"`, apart from thumbnail,
command-count and reset bookkeeping. Reverse changes its separate numeric field
from `0.0` to `1.0`. Entering Duration 0.75 in this UI commits 0.8, saving that
bare numeric value instead of 0.5. Selecting **None** saves the empty name while
retaining Reverse 1 and Duration 0.8. No transition object, shader or resource is
added to the project.

Version 0.61.0 copies the saved choice from a caller-selected native caption
template and edits reversal through the existing display editor. The probe
retains the target's own duration, reverse, reset metadata, source words, partial
rich ranges, backgrounds and clocks during name copying. Source and target
projects remain unchanged during staging; no native preset is distributed.

Use `set-display` with a schema-version-1 spec containing
`definition.dynamic-caption-block-transition-name` to edit an existing bare
name directly. On Camtasia Mac 2027.0.2 the name is `""` (None) or one of the
178 `captions.TRANSITION_NAMES`. A native sweep rendered every transition
registry name. 177 differ from both None and the Fade animation Camtasia
substitutes for an unknown name; `Fade` is that animation and differs from None.
`Grow` and `RadialBlur` render as the fallback, so they and unknown names are
refused:
[native sweep](https://github.com/jbaruch/agentic-camtasia/pull/181#issuecomment-7716313431). See the `set-display` and `copy-block-transition` command
contracts in `skills/camtasia-project/scripts/captions.py` for direct choices
and same-build specimen copying.

Ten four-second movies contain 1,200 decoded frames. Six complete RGB/PCM pairs
match: native UI against helper, helper against its same-process reopen, root
against Group, Group against its same-process reopen, native None against helper
None, and native None against the baseline. Every movie retains identical audio.
Seven inspected frames distinguish initial text movement, reversed movement and
the longer entry while the rounded panel remains stationary; later frames show
the second sentence with the expected active words. This specimen does not
establish transition playback at every sentence boundary. The 2027.0.2 native
sweep linked above covers rendering of each registry transition as a block entry.

Whole-payload comparisons retain source-bin data, recognized-word/cue maps,
recording and WAV bytes. Native saves change thumbnail caches; the Group also
remaps three clip IDs, adds neutral child-lane defaults and prunes unused neutral
root-lane attributes. Both reopened project JSON files are byte-identical.
All eighteen current specimens pass the exact-build schema profile and native-
compatibility checks. Other caption layout, typography and RTF work is on
request.

## Longer vertical edits and export checks

A Mac 2026.2.4 format-10 vertical edit verifies 195 corrected words over
80.866667 seconds, sentence blocks, a three-line Bebas display, and a lavender
current-word highlight. Recognition mistakes and speaker-authorized grammar
repairs were applied to the source points; the original recording remained
byte-identical. Matched native onsets were retained. Merged wording used the
first retained onset, and additional words used measured local recognition
onsets. Preserve `%GAP` markers and extend the display's bounds to the actual
timeline duration; the native constructor initially lasted only 60 seconds.

The preset's `def.font` was white while its rich-text `fgColor` value was
`"(0,0,0,255)"`. The noncurrent words rendered black against a dark panel.
Setting the applicable rich-text color to `"(255,255,255,255)"` produced white
noncurrent words while preserving the separate lavender highlight. Inspect
both representations when changing caption color; font color alone did not
override the native rich-text value. Preserve the preset's `ABC` placeholder
and attribute ranges rather than replacing it with the spoken transcript.

The first export after layout/preview edits contained frozen word highlights
inside some longer blocks, despite correct source times and a correct editor
preview. Restarting the saved project in a fresh editor process produced two
exports with identical complete decoded video/audio and correctly advancing
highlights in inspected passages. The internal cause is not established.
Inspect decoded MP4 frames across longer blocks. If highlights freeze,
preserve the failed movie separately and follow the
[native failure procedure](native-verification.md#serialized-native-work-and-stability).

## Other caption forms

The Mac 2025.0.3 native Add Caption command produced
`UnifiedMedia.audio.parameters.captions` on the `AMFile` child, with
`type: "caption"`. Its point keyframes have equal `time` and `endTime`, zero
`duration`, and `value: {"text": "...", "textAttributes": null}`. A text value
holds until the next point; an empty value clears it. The native probe changed
from caption one at zero to caption two at four seconds and cleared at eight.
Native save and export retained this structure, and inspected frames at two
and six seconds show the corresponding captions.

The dedicated **File → Import → Captions** SRT importer (historical UI observation) produced a different
native form on the same build: a standalone media node with `_type: "Caption"`
and `parameters.captionData`, using the same point-value structure. Two SRT
cues at zero/four seconds produced two points; the clip's eight-second duration
bounded the final cue without an extra empty point. The clip also carried
`allowTrimOut: false`, `maxMediaDuration`, ordinary clip timing, `scalar`,
`effects`, `metadata`, and `animationTracks`; it had no source-bin reference.
The imported clip saved, reopened, and rendered both expected texts. The
exact-build schema profile adds this observed unstyled form with strict fields;
styled per-cue values and other variants require their own samples. Global
caption styling uses the separately observed `timeline.captionAttributes`. Use the
dedicated caption importer rather than treating an SRT as generic media.

In this zero-trim, speed-1 probe, four seconds serialized as 2822400000 ticks
with project `editRate` 705600000, while the source-track clock was 48000.
Identify parameter clocks independently of the source sample range. A follow-up native test trimmed
two source seconds, used `scalar: "1/2"` for 2× speed, and placed each clip at
one timeline second. Both audio-child captions and standalone `Caption` clips
retained point times 0/4 seconds in their media clock. Native exports changed
caption at timeline second 2, following
`timelineStart + (captionTime - mediaStart) * scalar`. Frames at 1.9667 and
2.0333 seconds confirmed the boundary. Native SRT export produced cues
1.000–2.000 and 2.000–4.000, matching trim, speed, and offset. This probe
establishes root clocks. The Group contract below adds closed-cue mapping;
The ordinary-AV stitched-parent contract below adds its separate virtual clock;
recording and other stitched forms retain their own investigation.

`timeline.captionAttributes` enabled captions and supplied font, colors,
language, alignment, and background settings. These observed companions do
not establish that every field is required in all versions. The native export
used burned-in caption style. Historical observation, out of scope: a web
export with **Closed captions** and Smart Player CC playback exposed a toggle
that plain MP4 export lacks. Smart Player and web-package delivery are not
verified in this plugin. An SRT export contains timed text and does not carry every
native word-highlighting or styling feature. Inspect the actual project and
the local MP4 output instead of converting between these forms blindly.
[Upstream caption configuration](https://github.com/grandmasteri/pycamtasia/blob/443a41e37cddb460c0aa6e046c951cb17f241bf3/src/camtasia/timeline/captions.py).

The tested community `timeline.add_caption` convenience method produced ordinary
text `Callout` overlays without a caption modifier. Its method name does not
establish native closed-caption or dynamic-caption serialization.

## Historical VTT interchange

The non-executable Mac 2026.2.4 VTT import, export and reimport probe
produced standalone `Caption` clips with `captionData` points. The 2027.0.2
profile includes this observed branch. Accents and quotation marks survive; native VTT escapes `&` as `&amp;`, and
native reimport restores identical cue texts and times. Do not double-escape
project text or assume every VTT style survives interchange.

The zero-trim probe changes cues at four seconds in the native movie. A
Mac 2026.2.4 follow-up retains the two-second trim, `scalar: "1/2"`, and
one-second timeline offset; both the native VTT export and inspected frames
confirm cues at 1–2 and 2–4 seconds. Historical (non-executable): in the UI probe, caption export reset the format
menu to SRT, selecting VTT explicitly and inspecting the file contents was
needed, and typing `.vtt` alone produced a `.vtt.srt` containing SRT.
Use [`set-cues --cues`](helper.md#caption-json-editing) to stage plain SRT or
WebVTT cues and compare the candidate cues with the source. On audio without
closed captions it first adds the empty native caption owner that Camtasia's
Add Captions creates. Camtasia Mac 2027.0.2 saved, reopened and rendered cues
imported this way, and `sidecar` reproduced the input SRT. Camtasia's Lua API
has no caption importer.

## Export explicit closed captions

Native verification on Camtasia Mac 2027.0.2 passed for SRT and WebVTT sidecars
(see [PR #128 evidence](https://github.com/jbaruch/agentic-camtasia/pull/128#issuecomment-7677249071)).

Run `captions.py sidecar` on the same Camtasia Mac 2027.0.2 project used for
[local MP4 export](delivery.md#selectable-captions). Pass a new output path
with the matching suffix in an existing directory. The command refuses a missing
or non-directory parent before writing anything.

```bash
python3 -B "{camtasia_skill_root}/scripts/captions.py" sidecar project.cmproj --format vtt --output master.vtt
```

Use `--format srt --output master.srt` for SubRip. For a partial MP4, pass
the same `--start SECONDS` and `--duration SECONDS` arguments used with
`export.py`. The sidecar clips cues to the range and sets time zero at its
start. The command uses the existing closed-cue mapper for standalone Caption
clips, audio-owned captions and supported stitch parents, including trims,
inverse speed and Group clocks. Overlapping cues remain in start and end
order, with project order for exact ties.

Both formats use UTF-8 without a BOM. SRT uses CRLF and WebVTT uses LF. Cue
endpoints round to the nearest millisecond, with half milliseconds rounded up.
Cues whose rounded endpoints coincide are omitted. Blank cue lines are removed
so they cannot end a cue early. Ampersands and angle brackets use character
references. SRT also escapes braces used by some readers as styling controls.
Entity display in SRT depends on the reader.

The sidecar carries text and timing. Supported native text-only RTF is decoded
to plain text. Unsupported RTF and unsupported caption clocks fail with a
diagnostic before the output is written. Cue selection uses the explicit
project points independently of render visibility settings. Transcript words
and dynamic-caption display content are outside this command's scope. An empty
result writes a zero-byte SRT or a header-only WebVTT and reports zero cues.

## SAMI and native RTF strings

The historical probe also exported and imported SAMI. Its native `.smi` export uses
millisecond `SYNC Start` values and HTML entities. Reimport stores caption text
as **RTF strings** inside `value.text`, while `textAttributes` remains null.
Native rendering interprets those strings correctly, including the accented
text and quotes. A string-valued caption field is therefore not necessarily
plain text. Preserve the RTF payload and use an RTF-aware editing route or record a
residual. Do not apply plain-text replacements or byte-range
assumptions from the separate `Callout` representation.

The native SAMI export of the retimed probe omitted a final clearing entry.
Reimport extended the final cue from its intended end at second 4 to second 6.
This is a demonstrated interchange loss even though the imported text renders
correctly. Preserve exact end times in the source project or another measured
interchange format. For required SAMI delivery, an explicit empty paragraph
at the known end time can clear it; Microsoft's
[SAMI synchronization contract](https://learn.microsoft.com/en-us/previous-versions/windows/desktop/dnacc/understanding-sami-1.0)
uses a non-breaking-space entity to blank a paragraph. A separate copy with
`SYNC Start=4000` and `<P Class=enCC>&nbsp;</P>` imported and rendered with
the correct four-second clearing boundary. Its fresh native export after
independent project reopen has identical decoded video and audio to the first
corrected export. Take the end time and language class from the actual source;
do not hardcode this probe's values into another SAMI file.

Use actual saved recognition data or stage externally measured words with
`captions.py set-transcription`. Never invent keyframes from text. Validate the
candidate with `native_roundtrip.py` and inspect caption blocks and highlights
in decoded frames from `export.py`.

## Reusable caption helper verification

The [caption helper](helper.md#caption-json-editing) was verified on Mac 2026.2.4
(2026.132), format 10, using a generated 640×360, 30-fps, eight-second AV source
with actual synthetic speech. Native **Add Dynamic Caption Style → Bebas 3 Line
Word Red** generated nineteen recognized word points and one `%GAP` point.
Both source streams use edit rate 384000, audio sample rate is 48000, and word
times still use the 705600000 project-tick clock. Native **Add Captions** on the
linked clip creates `audio.parameters.captions` with empty points at zero and
four seconds and enables the existing global caption attributes. This confirms
that audio-owned form independently on the current build.

Three separate helper candidates share a two-second source trim, inverse speed
`1/2`, and one-second timeline placement. The consumed six source seconds become
a three-second visible clip at timeline seconds 1–4. Complete wrapper/video/audio
clocks agree; all source word points remain unchanged except the requested
occurrence correction below. Each candidate saves, closes, independently reopens
and exports two matching four-second MP4s. All three pairs reproduce complete
decoded video/audio, and decoded audio matches across caption forms.

The audio-owned case authors `First café & timing` at source seconds 0–4 and
`Second caption → end` at 4–8, with a final clearing point. Native output is
blank before timeline second 1, shows the first held cue at 1, and switches at
2. Eight inspected frames include both sides of that boundary. Native save
changes only the project thumbnail, command count and duration label.

The standalone `Caption.captionData` case uses the same first cue, ends its
second cue at source second 7, and explicitly clears there. Eight inspected
frames confirm cue starts at timeline seconds 1 and 2 and clearing at second 3.5
while video continues to 4. Its native initialization removes the probe's empty
`attributes` object, adds the four observed clip metadata defaults
(`audiateLinkedSession`, `clipSpeedAttribute`, `colorAttribute`, `effectApplied`),
and allocates ID 10→6. Cue points, complete clocks, maxMediaDuration, source data
and audio survive. These initialization differences are separate from the
helper's field-preserving transformation and the three bookkeeping fields.

The dynamic case corrects source point 7 from `useful` to `HELPFUL` while retaining
all twenty `time`, `endTime` and `duration` values and the `%GAP` marker. It bounds
the independent display to timeline seconds 1–4, enables sentence splitting and
changes only its rich `fgColor` to white. The native `ABC` placeholder, default
font, style/preset identifiers and partial underline/strikethrough byte ranges
stay intact. Native save changes only the same three bookkeeping fields.

Fourteen inspected dynamic frames verify the trimmed opening, corrected text,
advancing red highlights, later words and pause clearing. The source `We` onset
precedes the two-second trim and is omitted; the first visible word is `build`.
Unlike a closed cue, a partly trimmed dynamic word does not carry into this
native display. `HELPFUL` starts at source second 2.42475 and maps to timeline
1.212375; `tools` starts at 2.87475 and maps to 1.437375. Frames at 1.2/1.2333
and 1.4333/1.4667 seconds bracket those changes. The odd-tick `%GAP` point retains
its exact rational mapped tick rather than being quantized to a video frame.

All candidates pass structural validation and the existing exact-build schema
profile with no compatibility errors. Raw community errors for `Caption` and
`transcriptionSet` remain separate. No new profile relaxation was needed.
The attempted dedicated VTT import in this batch hung inside the host's native
OneDrive-location check before importing; it was recovered without changing
cloud configuration. The separate current-build interchange evidence above
remains the import contract. This helper verification uses the known unstyled
Caption form, actual native audio-caption/recognition captures and saved output.

These checks cover the exercised plain values, root clocks and display controls.
RTF editing, Group closed clocks and Group source-word/display clocks have separate
contracts below. Audio source-file offsets and explicit caption-scene sequencing
also follow below. Physical font closure and other requested delivery settings retain their own
checks. Native definitions, recognition models, fonts and media remain outside
the package. Completed disposable projects, exports, screenshots and diagnostics
are deleted after incorporating the findings and generated-fixture tests.

## Group-contained closed-caption clocks

Version 0.49.0 adds closed-cue mapping, plain cue authoring and selected-child
retiming through Group-only ancestry. The
[caption helper contract](helper.md#caption-json-editing) owns selectors, clocks,
cropping, exact rational output and refusal rules. Version 0.50.0 adds the
source-word and display-bound contract below. Closed holds and recognized word
onsets retain their distinct source-trim behavior. Stitched clocks and explicit
scene sequencing have separate contracts below.

Locally observed on Mac 2026.2.4 (2026.132), format 10. Native **Edit → Group**
keeps the closed parameter on its linked audio child and leaves cue points in
the source clock. Native-template JSON assemblies then exercise a trimmed 1×
Group, zero-in-point 2× and 0.5× Groups, and three nested Groups around a trimmed,
2× child. Both audio-owned cues and standalone `Caption.captionData` render
the same closed holds. Parent cropping carries the cue already active at the
visible opening. The three-level case shows source cue TWO at global seconds
1–1.5, THREE at 1.5–2.5, FOUR at 2.5–3 and blank output at 3–3.5.

Helper-authored media and global timeline cues match independently written
source-point expectations in both forms. Timeline ALPHA at 1.25–1.75 and BETA
at 2.25–2.75 survive native save and render with the intervening blanks.
Retiming the linked child or standalone Caption in its immediate parent clock
retains every ancestor. Shortening an eight-second child to six seconds leaves
its Group eight seconds long; the last two seconds render blank, and decoded
audio after second 6.1 is silent.
The helper does not resize parents to the edited child's extent.

Signed child and nested-Group starts retain their container-relative meaning;
root placement stays nonnegative. A regression combines inner-Group and child
starts of −1 second beneath a root Group starting at 1. Both caption forms show
TWO at 1–3, THREE at 3–5, FOUR at 5–6 and blank output at 6–7, matching an
independent root clip trimmed to source second 2. Negative parent-clock retiming
retains complete linked mirrors and all ancestors.

Twenty-six native exports total 155.5 seconds at 640×360/30 fps with stereo
44.1-kHz AAC. All 4,665 rendered frames pass cue/clear gates. Independent flat
controls match complete decoded pictures for trims, speeds, nested holds and
linked-child retiming. Five saved projects reopen byte-identically, and four
reopened export pairs reproduce complete decoded video/audio. Cue authoring
and standalone Caption retiming preserve the unchanged Group's decoded audio.

Grouping is not an assertion of whole-stream audio equality with a flattened
layout. The initial native grouping comparison changes samples only in the last
0.0594 seconds; its interior seconds 1–7 are identical. The fast/nested layouts
also differ from their flat audio controls while pictures match. The cause is
unestablished. Compare caption edits against the same Group/audio layout.

Native saves retain complete clocks and source/cue payloads, renumber the new
nested IDs, serialize Group in-points/durations as floats and initialize lane
flags. They omit empty Group-contained Caption metadata. The exact-build
auditor permits that omission only with Group-only ancestry. Root metadata stays
required and present values retain object validation; raw community errors remain
separate. Forty-five input/saved schema checks
pass the profile and native guards. Known positive-in-point accelerated/slowed
Group reload drift remains refused. Other unexercised container forms and native
speed combinations require their own evidence. Completed disposable data is removed.

## Group source-word and dynamic-display clocks

Version 0.50.0 extends default `map` to recognized words through Group-only
ancestry. `--closed-only` retains the independent closed-cue route. The
[caption helper contract](helper.md#caption-json-editing) owns source eligibility,
parent cropping, exact ticks and display-bound inputs. Group source retiming now
accepts actual transcription without a closed parameter. Parent-clock display
bounds change only the selected clean display; every ancestor survives.

Locally observed on Mac 2026.2.4 (2026.132), format 10. A native-template
eight-second AV clip contains generated speech; native **Bebas 3 Line Word Red**
generates fifteen words and one `%GAP` point. The source-track edit rate remains
48000 while transcription uses 705600000 ticks/sec. Native **Edit → Group**
places audio and display inside the same Group, adds its text Quick Property and
retains all source points. Ungrouped/grouped controls have identical decoded
pictures and audio.

The source word `useful` starts at 0.47 seconds, and `tools` starts at 0.88.
A Group trim of 0.7 seconds, placed at global second 1, carries the active
`useful` hold at the opening and switches to `tools` at 1.18. A source trim on
the audio child instead omits earlier word onsets and starts with `tools` at
1.18; its output matches the independent root-audio trim control. A negative
audio-child placement carries the opening hold through the parent crop.

A zero-in-point 2× Group retains exact word/gap times. A three-level case has a
negative inner-Group start and two parent crops; it matches an independent
single-Group source window. Its opening `tools` hold is visible at 1–1.02, followed
by `with`. The native gap starts at source tick 4656078001; its mapped odd tick
and rational seconds remain unrounded. At 30 fps, a short mapped word can fall
between rendered frames without losing its source onset from the map.

Positive display bounds inside a Group match a separate root display control.
A display at parent seconds −1–5 matches the visible 0–5 control while its Group
and audio remain eight seconds long. These edits preserve the placeholder,
partial rich ranges, native style, geometry, Quick Property bindings and source
transcription. They gate the independent display, without moving audio or
expanding its parent.

An assembled root-display/Group-audio control retains all transcription but
renders no words: all 180 active-window frames are uniform gray. Keep audio and
display inside the exercised common Group, or verify another native binding
before relying on it. A source-word clock map alone does not establish display
association, arbitrary caption presets or cross-container source discovery.

Nineteen native exports total 139 seconds. All 3,960 mapped highlight/gap and
display-window frames pass, with the separate 210-frame binding diagnostic above.
Seven independent comparisons match complete decoded pictures; six also match
audio. Four reopened pairs reproduce complete decoded video/audio and four saved
projects reopen byte-identically. Thirteen whole-payload comparisons preserve
all sixteen source points and bundled source bytes, allowing only observed
thumbnail/duration bookkeeping, Group numeric serialization and explicit nested
ID/Quick Property remapping. All 34 input/saved profile checks pass unchanged;
the existing raw `transcriptionSet` discrepancy remains separate.

The negative audio-placement and equivalent Group-trim movies differ in audio
only around global seconds 0.996–1.368. Their seconds 2–7 are sample-identical;
the cause of the opening difference is unestablished. Read-only word mapping
does not promise audio identity across alternate native clock layouts. Audio source-file offsets follow below. Other stitched/recording variants,
remaining dynamic controls retain separate work. Explicit scene sequencing
follows below. Completed disposable data is removed.

## Ordinary-AV stitched caption clocks

Version 0.51.0 maps and edits the native stitched parent's closed cues and maps
its recognized word sequence. Select the parent ID from closed inspection or
the `StitchedMedia` container in `audioUses`. Internal child IDs identify source
occurrences; they are not interchangeable parent selectors. The
[caption helper contract](helper.md#caption-json-editing) owns the supported
shape, source validation, returned provenance and refusal rules.

Locally observed on Mac 2026.2.4 (2026.132), format 10. Native **Edit → Split**
at four seconds duplicates the complete audio-cue parameter onto each linked
half. Native **Stitch Selected Media** creates one `StitchedMedia`, moves the
closed parameter to that parent's `parameters.captions` and removes it from
both audio children. Source transcription remains on the source stream. The
parent's closed clock is the virtual stitch, not either child's source trim.

A second native stitch joins source seconds 0–3 and 5–8. Its closed points
become `ONE` at 0, `TWO` at 2, `THREE` at 3, `FOUR` at 4 and empty at 5.
Its word sequence retains only onsets inside the selected source windows.
`Every` at 2.979375 holds across the join until `Blue` at 3.39875; the removed
`word follows the speaker.` points do not appear in the rendered block.
Forming independent per-child word holds would incorrectly clear that join.
All sixteen original source word/gap points remain unchanged.

A parent trim of 0.7 seconds, placed at global second 1, omits earlier virtual
word onsets and starts highlighting `tools` at 1.18. The active closed cue
still carries into the trim. Cropping the same stitched parent through an outer
Group instead carries `useful` at second 1, then switches to `tools` at 1.18.
The native Group contains the stitched parent and its independent display.

Parent retiming preserves all internal children. A 2× parent and an independent
flat control render an authored `STITCHED EDIT` cue at 1.5–2.5 seconds while
source words retain their own onsets. Display bounds are edited separately.
The exact-build schema profile admits the parent's strict caption-point form
while retaining the upstream checks for every other parameter. Raw community
errors remain visible; input documents stay unchanged.

Default stitched mapping separates `words`, the nominal source-word clock, from
`displayWords`, the measured visible-highlight clock. At unit parent speed they
agree. At 2× parent speed, the first child follows the normal source clock, but
onsets in the final child are projected earlier again. With a final child starting
at virtual second 4 and placement at global second 1, `Blue` at source 5.39875
has nominal time 3.699375 and visible highlight time 3.3496875. A three-child
control with the same final boundary reproduces this behavior; moving that
boundary to second 5 moves the projection. Slowing the parent produces the
corresponding delayed final-window highlights. Removing closed cues leaves the
highlight behavior unchanged. The helper implementation owns the projection;
its internal cause in Camtasia is unestablished.

Trimming into the final child rebases the measured display projection at that
trim. Upper eligibility also follows projected display time: a parent consuming
source seconds 0–5 at 2× highlights `Blue` and `Rivers`, whose original onsets
are beyond second 5. `words` correctly omits those future source-word onsets;
`displayWords` reports their actual visible holds while retaining original source
provenance. Never use native highlight timing as an audio-cut clock.

A separate native Group containing the unit-speed stitched parent and its display
accepts 2× Group speed with uniform source/highlight timing. Keep the stitched
parent at unit speed and apply speed to that common Group for this measured
alternative. A slowed stitched parent inside an accelerated Group retains the
owner-local display projection even when the nominal speeds cancel.

Twenty-six native exports total 158.6 seconds and 4,758 frames. All frames pass
both closed-cue and visible-highlight/gap checks using the corresponding map.
Six independent reopen/fresh-process pairs reproduce complete decoded RGB and
PCM. Three helper project reopens are byte-identical. Twenty-one whole-payload
comparisons preserve source transcription, bundled media and all unrelated
payload after only observed thumbnail/duration bookkeeping, crop-default
normalization and Group serialization changes. All 52 input/saved schema checks
pass the profile and native guards; raw upstream diagnostics remain separate.

The continuous unit-speed stitched picture matches the independent flat control. Decoded
audio differs between these native layouts; preserved source bytes do not
establish sample identity after stitching. Compare edits against the same
stitched layout and verify its own independent reopen/export. Recording holds
and audio-only additions follow below. Mixed-source composition and audio source-file offsets follow below.
Explicit caption-scene sequencing follows below. Completed
disposable data is removed.

## Audio-only stitched caption clocks

Version 0.52.0 adds ordinary same-source audio-only stitched parents to the
[caption helper contract](helper.md#caption-json-editing). The native parent
owns closed cues; its children are plain `AMFile` nodes. Source and physical
audio IDs coincide for these children. Parent text/cue edits and retiming retain
every child, its parameters and source transcription. Recording holds and
mixed-source composition and explicit scene sequencing follow below.

Locally observed on Mac 2026.2.4 (2026.132), format 10. An eight-second mono
48-kHz WAV contains synthetic speech. Native Bebas word-red generation saves
fifteen words and one gap in the project tick clock. Native Split at four
seconds duplicates closed points on both audio halves. Stitch Selected Media
moves those points to one parent, removes the child parameters and keeps all
source points unchanged. The exact-build schema profile also admits the strict
caption-point form on ordinary `AMFile`, without changing the generic parameter
map or recording-specific types.

A native stitch of source 0–3 and 5–8 seconds produces parent closed points at
0/2/3/4/5. Its `Every` onset at 2.961 holds across the join until `blue` at
virtual 3.442. The unstitched control instead clears words at second 3 until
`blue`. All original source points remain available to other uses.

A parent trim at 0.7, placed at global second 1, omits earlier word onsets and
begins with `tools` at 1.23. An outer Group crop instead carries `useful`, whose
source onset is 0.5. The native Group retains the display's text Quick Property
and its global geometry through an observed local-position rebase.

Audio-only parent retiming accepts exact subframe cuts. A 0.01-second trim and
placement, with 7.99-second duration, saves and reopens without video-frame
quantization. A helper-authored `AUDIO EDIT` cue renders at global seconds 2–4,
while internal children and source points remain unchanged. The independent
display stays on its own video frame bounds.

Parent 2× and slowed controls reproduce the final-child display projection
observed for AV stitches. Keep using `words` for nominal source-word timing and
`displayWords` for the measured display projection. A unit-speed audio stitch
and display inside a 2× common Group match the independent sped flat control's
complete picture. Existing source/Group crop distinctions remain intact.

Exact mapped onsets do not guarantee a native pixel change on that same frame.
The source word `clear` starts at 1.6 seconds. At 30 fps, both unit-speed flat
and stitched movies retain `with` on frame 48 and switch to `clear` on frame 49.
Their 2× controls likewise switch one frame after the exact mapped boundary.
Some slowed, subframe and Group layouts show the same one-frame delay at
`useful` or `clear`. The source points and exact map ticks are preserved; no
general offset or rounding repair is inferred. Inspect exports when a specific
video frame matters. The internal cause is unestablished.

Fifteen exports total 109 seconds and 3,270 frames. All closed-cue states and
word-presence/gap states match. Exactly 3,255 highlights match the projected
holds; the remaining fifteen frames are the explicit one-frame boundary
observations above, each followed by the expected word. Five inspected reference
sheets cover every word in the full, trimmed, slowed and joined/separate layouts.
Three independent reopen pairs reproduce complete decoded RGB and PCM, and the
three saved projects reopen byte-identically. Thirteen whole-payload comparisons
allow only observed thumbnail/duration caches, Group numeric serialization,
track defaults, ID/Quick Property remapping and display-position rebasing. All
sixteen source points and thirteen bundled WAV copies remain unchanged. All 37
input/saved checks pass the exact-build profile and native guards, with raw
upstream discrepancies retained separately.

The unit-speed, trimmed and common-Group-speed pictures match their independent
flat controls. Decoded audio also matches for the trim control, but differs for
the unit-speed and Group-speed layouts. Use the same layout's independently
reopened output as its audio control; source preservation does not promise
sample identity across native layouts.

One source-skip opening crashed with a background memory-corruption trap while
the main thread initialized the tool palette. The old process exited; a fresh
matching process opened, saved and exported the same candidate normally. This
does not establish a project-parser rejection. Original saved bytes stayed
unchanged and the original editor window was restored. Completed disposable
projects, media, exports, screenshots and audit records are removed after shipping.

## Linked moving recording caption clocks

Version 0.53.0 extends root and Group caption mapping/retiming to native linked
moving recordings on Mac 2026.2.4 / format 10. The recording's `UnifiedMedia`
contains a `ScreenVMFile` video and same-source `AMFile` audio. Native closed
cues remain on the audio child; recognized words remain on its selected source
stream. Select the logical wrapper or its audio child. `validate_caption_clock`
in `scripts/captions.py` owns the recording source and mirror checks.
`stitched_children` owns the separate parent/child selection contract.

The current native recording captures synthetic speech played in one selected
browser window, with screen and application audio enabled and camera/microphone
disabled. Its TREC has a 2400×1810 picture, a variable-rate video stream and
stereo audio. Both saved stream ranges use a 44100 edit rate. Native dynamic
recognition instead saves caption-clock points: initial `%GAP` at zero, `We` at
1014123600 ticks, or 1.43725 seconds, followed by `build` at 1084683600. The
transcription clock remains independent of stream sampling. Native closed
recognition creates seven cues on the linked audio. These words and cues were
generated by Camtasia, not inferred from the synthetic input's written text.

The helper reuses the existing root/Group mapping contract. Wrapper, video and
audio clocks are mirrors. Source trim omits earlier word onsets; parent Group
crop carries an active word. Clean recording retiming changes all three clocks
and checks both selected stream capacities and edited video-frame alignment.
It preserves recorded cursor/source metadata, source processing, channel
selection, cue points and subframe word points. Existing cue/text and source-word
edits keep their preservation contracts. A dynamic display remains a separate
clip with independent bounds; the Group specimen contains both source and display.

Eight candidates cover root/unit clocks, source trim and inverse speed,
Group-contained audio/display, selected recording trim, parent Group trim/speed,
closed-cue replacement/clearing and a source-word case correction. Their 1,650
frames match every mapped closed-cue and word-highlight state. Inspected reference
frames distinguish the shortened source-trim sentence from the full sentence
carried through parent cropping. No timestamp shift is applied. The uppercase
display style hides the case-only correction visually; its saved source value
and mapped word are checked separately. This does not establish recognition
accuracy or latency for other speakers and recordings.

Native saves preserve all source entries, bundled TREC bytes, caption maps and
other payload apart from thumbnail/duration caches, numeric serialization and
the observed default on one Group track. Eleven exports total 75 seconds and
2,250 frames. Three independently reopened pairs reproduce complete decoded
RGB and PCM for root unit, root speed and Group-child trim layouts.
Root and Group unit-speed pictures
decode identically; their decoded audio differs. Source preservation does not
promise sample identity across native layouts. Use the same layout's reopened
export as its audio control. All seventeen current input/saved schema checks
pass the existing exact-build profile and native compatibility guards; no
recording-specific schema relaxation is added.

The initial Save As operation stalled in the documented OneDrive-classification
file read. Recovery JSON and the TREC were copied and hash-verified before native
Activity Monitor force-quit only the stalled test editor. Opening a staged
existing bundle avoided that filename-panel path; ordinary saves and local
exports completed in the fresh matching editor. No cloud setting, system
service or original project was changed. Audio source-file offsets follow below;
explicit caption-scene sequencing follows below.
Moving-recording stitches, holds and mixed-source Groups follow below.

## Linked moving recording stitched captions

Version 0.54.0 adds same-source moving-recording stitched parents, at root or
inside Groups, on Mac 2026.2.4 (2026.132) / format 10. The existing caption
commands select the parent for closed-cue mapping, text/cue edits and retiming.
Word mapping retains the separate nominal `words` and projected `displayWords`
clocks and every internal source/audio ID. `stitched_children` in
`scripts/captions.py` owns the verified child-family and source predicate;
the effect constructors retain their separate owner scope.

Native splitting of the eight-second speech recording at four seconds copies
the complete audio-cue parameter to both linked halves. Native stitching moves
those cues to the `StitchedMedia` parent and removes both child parameters.
The `ScreenVMFile`/`AMFile` children retain mirrored clocks and the selected TREC
source streams. Parent scale/cursor/audio companions survive editing. All 92
native source transcription points remain unchanged.

The final internal moving child extends to the native available recording end,
not just the visible parent end. The first child spans zero–four seconds; the
second starts at four, selects source second four, and retains a 58 1/30-second
duration despite the eight-second parent. Preserve that window. Retiming the
parent can expose more recorded source without changing any child clocks.

Native joining of source windows zero–three and five–eight creates parent cues
`ONE` at zero, `TWO` at two, `THREE` at three, `FOUR` at four and clear at five.
The stitched word `clear` holds across the join until the next retained source
onset, unlike the separately rendered unstitched source-skip control. Its
assembled paragraph omits the skipped words; source transcription stays intact.

The existing final-child projection also applies to recordings. Parent speed,
slowing, trims inside the final child and a three-child control with a different
final boundary match `displayWords`. The nominal source-word map stays separate
for speech cuts. Removing closed cues preserves every dynamic-highlight state.
Ten frames have one–three different pixels in the 20,020-pixel
highlight masks; the decoded masks are not pixel-identical across this control.
A common sped Group containing the unit-speed stitch and display
keeps uniform timing; speeding the stitched child inside an unsped Group retains
the owner-local projection. Parent cropping carries an active word and its full
sentence; trimming the stitched source omits earlier onsets and shortens that
sentence. Captions and display bounds remain independent.

A positive mapped hold need not contain a video frame. One projected `follows`
interval spans 4.9845625–5 seconds; the last 30 fps output frame is at 4 29/30
seconds and still highlights `word`. The logical hold remains in the map.
No timestamp shift or rounding repair is inferred from this unsampled interval.

Sixteen primary exports cover 3,210 frames with every closed-cue and highlighted
word/gap state checked against its exact map. Inspected reference frames cover
the source skip, future projected words, final trims, slowing, Group crop and
authored cues/clearing. Strict comparisons retain all source entries, bundled
TREC bytes, caption maps and other payload after the observed thumbnail/duration
caches, Group numeric serialization and track-default addition. Three normal
save/close/reopen/export pairs in the same editor process reproduce complete
decoded RGB and PCM streams and byte-identical saved projects. The nineteen
exports total 123 seconds and 3,690 frames. The unit-speed flat/stitch pair
matches decoded video and audio; the root/Group unit pair matches decoded video.
These are manual reopens, not fresh-process or adapter runs. Recording holds
follow below. Mixed-source Groups and audio source-file offsets follow below too.
Explicit caption-scene sequencing follows below. Completed disposable verification data is
removed after shipping.

## Moving and held recording captions

Version 0.55.0 maps and edits existing moving/held recording stitches at root
or inside Groups on Mac 2026.2.4 (2026.132) / format 10. The caption commands
select the stitched parent for closed cues and retiming. `stitched_children`
in `scripts/captions.py` owns child/source validation; `stitched_word_holds`
owns composed word and display timing. The helper preserves native frozen
pictures; it does not construct a hold from TREC internals.

Native **Edit → Playhead → Extend Frame to Playhead** extends the eight-second
linked speech recording to ten seconds. Its parent owns the unchanged closed
points. The first child remains the moving `UnifiedMedia` pair; the second is
a standalone silent `ScreenIMFile`. The frozen child starts at second eight,
selects source frame 7 29/30 seconds, keeps `mediaDuration: 1`, scalar one and
a 3,602-second virtual duration clipped by the ten-second parent. Preserve that
window and the negative cursor point times. The selected frame field alone does
not establish a general mapping for trimmed extensions; see the separate
[native picture limitation](matte-recording-owners.md#frame-extensions-of-linked-recordings).

A native middle extension fills seconds four–six between two moving pieces.
Stitching flattens these into a moving child, a two-second frozen child and a
final moving child. The latter starts at six, selects source second four and
retains the native 58 1/30-second available duration beyond the visible parent.
Parent closed points occur at zero/two/four/six/eight/ten; the equal `THREE`
points at four and six are retained. Source transcription remains unchanged.

Frozen children introduce no source word onset or speech audio. The last
retained word holds across a silent interval until the next moving onset or
parent end. The trailing example keeps `Flow.` highlighted through seconds
eight–ten; the middle example keeps `captions.` through the gap. Unstitching
the trailing example clears dynamic text at the audio endpoint, second eight.
The existing final-moving-child projection still applies after a middle hold.
A final frozen child has no such additional projection; its moving words keep
the nominal parent-speed clock. Source word and display reports remain separate.

Trimming the stitched source into the trailing hold omits earlier onsets and
shows no dynamic text. Cropping its enclosing Group into the same hold carries
the active `Flow.` word and full sentence. Parent cues can be authored inside
either silent interval independently of those word clocks. Retiming changes
only the selected parent clocks and retains all child/frame/source/cursor data.

A standalone frozen owner has no audio child and native Add/Remove Captions
are disabled. Use separate `Caption` media for a note over that held picture.
The exercised ten-second unstitched project removes the moving clip's closed
parameter and adds an independent caption layer. `SILENT HOLD NOTE` renders
at 8.2–9.2 seconds with explicit clearing, while its dynamic display stays blank
after second eight. Native save adds the ordinary caption metadata defaults and
the new lane's track attributes. No audio stream or transcription is fabricated.

Fourteen primary exports cover 120 seconds and 3,600 frames. Every closed-cue
and highlight/gap state matches its map, including exact zero visible masks
during expected blanks. Inspected frames confirm the held word, projected future
words, parent note and separate caption layer. Fourteen decoded hold windows
contain only zero PCM samples; moving speech remains present. Eleven strict
candidate comparisons retain source entries, bundled TREC bytes and caption maps.
Native serialization collapses nine named frozen crop/cursor/scale descriptors
to equivalent constants, adds caption/lane defaults for the separate layer and
retains the known Group numeric/track and thumbnail/duration cache changes.
Other fields remain equal. Four normal save/close/reopen/export pairs reproduce
complete decoded RGB and PCM streams and byte-identical saved projects. All
eighteen exports total 152 seconds and 4,560 frames. The native/helper unit pair
matches decoded video and audio; root/Group unit video also matches. These are
same-process manual reopens, not fresh-process or adapter runs. Word-hold
intervals include silence; retain source/audio provenance for speech cuts.
Mixed-source Groups, audio source-file offsets and explicit scene sequencing
follow below. Other caption gaps remain pending.

## Mixed-source caption compositions

Version 0.56.0 provides the native Group workflow for nonoverlapping captioned
clips from different sources. On Mac 2026.2.4 (2026.132), format 10, both the
linked-recording/WAV selection and two audio clips from separate files disable
**Edit → Stitch Selected Media**. **Group** is enabled and creates a common
container without merging their audio owners or source records. Keep the
same-source stitch contract above; use the exercised Group workflow for these
mixed-source sequences.

Inspect `audioUses` from the caption helper before editing. Each logical use
reports `clipId`, `audioClipId`, `sourceId`, `sourceTrack` and container ancestry.
Map or edit the selected caption child, not the Group or an assumed lane number.
Use the reported source ID/stream for `correct-words`. `caption_context` and
`closed_clock` in `scripts/captions.py` own ancestry/clock selection;
`correct_words` and `transcription` own source-specific corrections. The Group
keeps common placement, cropping and speed independently of each child clock.

The native probe combines a four-second linked speech recording and four seconds
of a separate eight-second synthetic WAV. The recording selects audio stream
one; the WAV selects stream zero. Both streams use edit rate 44100, while their
recognized points use the separate 705600000 caption clock. Native adding a
dynamic-caption style generates twelve WAV points, including its first `a` at
705600 ticks and its final `%GAP` at 2742667201. The recording's original 92
points remain unchanged. Adding native closed captions creates a separate
audio-owned parameter on the WAV. The duplicate generation display is removed;
one bounded dynamic display spans the eight-second sequence.

Two native Groups cover the linked-recording/WAV and two-audio layouts. Each
keeps separate caption parameters and the two source records. Closed texts
`RECORDING`, `VOICE`, `SECOND` and `WAV` occupy seconds zero–two, two–four,
four–six and six–eight. The shared dynamic display changes to the WAV's words
at the source handoff and clears its last highlight at the measured pause.
It does not compose a cross-file source transcription or virtual stitched word
hold. Keep each selected child's map and source provenance separate.

A common Group at 2× speed maps both voices/cues through its parent clock.
Cropping that Group into source two carries the active `another` word and its
sentence. Trimming only the WAV child to source second one omits earlier word
onsets, starts at the later `story,` onset and shortens the displayed sentence;
the recording and both raw transcriptions stay intact. A separate correction
changes only WAV point eight from `brightened` to `brighten`, retaining every
point time and the recording's source. Global cue authoring on that same child
places `SECOND EDIT` at 4.5–5.5 seconds without altering the recording's cues.

Eight primary exports cover 57 seconds and 1,710 frames. Every closed-cue and
highlight/pause state matches its source-specific map, including zero masks
during expected blanks. Four strict candidate comparisons retain both complete
source entries, TREC/WAV bytes, caption maps and other payload after the known
thumbnail/duration and Group numeric/track-default serialization. Twenty-four
current input/saved/native snapshots pass the exact-build profile and native
compatibility checks. Three normal save/close/reopen/export pairs reproduce
complete decoded RGB and PCM. The speed and correction projects also repeat
their saved bytes; the newly created audio Group adds only the known first-track
`{"IsLocked":"False"}` metadata default on reopening. All eleven exports total
78 seconds and 2,340 frames. Each root/Group layout pair matches complete decoded
video/audio in this probe. The rendered WAV interval has 0.999764 zero-lag
correlation with 176,400 actual input samples; both voices have nonzero measured
audio. These are same-process manual reopens, not fresh-process or adapter runs.
Completed disposable verification data is removed after shipping.
Audio source-file offsets and explicit scene sequencing follow below. Other
RTF forms and remaining display controls stay pending.

## Audio source-file offsets

Version 0.57.0 supports retained nonzero `AMFile.attributes.sourceFileOffset`
through the caption helper on Mac 2026.2.4 (2026.132), format 10. This is a
JSON-authored native probe, not an inferred UI command for changing audio sync.
The [caption helper contract](helper.md#caption-json-editing) owns units,
accepted values, physical bounds and the separate `audioFileOffsets` report.
Cue authoring, word corrections and retiming preserve each offset.

The native WAV controls independently distinguish one sample, 44,100 samples
and 705,600,000 samples. One sample advances speech by one 44.1-kHz sample;
44,100 advances it by one second. The project-tick-sized value runs beyond the
physical file and renders silent audio. All four controls have identical decoded
video: neither audio-owned closed cues nor dynamic word highlights move with
this physical skip. Do not subtract the offset from caption points or assume
recognized text remains synchronized to the shifted speech. A new transcription
or explicitly verified editorial alignment is a separate operation.

The sample rate converts the skip; the source range/edit rate bounds its
available duration. A deliberately inconsistent WAV range/edit-rate control
is repaired by native save to the real 44.1-kHz file metadata and reproduces
the one-second control. Read the actual saved stream, not invented metadata.
Negative offsets save but the export returns without a final movie and leaves
an empty temporary output in this probe. Negative/fractional skips, missing
sample rates and consumption beyond the physical source remain refused.

A helper candidate keeps the one-second offset, trims a further source second,
plays four logical source seconds at 2× and places the result at timeline
seconds one–three. Global cue edits render `OFFSET EDIT` then `SECOND CUE`;
the nominal word sequence starts with `story,`. The audio therefore consumes
physical seconds two–six while cue/word clocks retain logical seconds one–five.
A native mixed-source Group retains independent one-second recording/WAV skips;
its picture/caption stream matches the zero-offset control. A moving/held
recording stitch retains its audio-child offset and unchanged parent cues,
frozen frame and held last word. Neither source transcription is rewritten.

Seven primary movies cover 41 seconds and all 1,230 cue/highlight frames,
including exact blank masks. Inspected reference frames confirm the edited
cues, source handoff, shortened sentence and held word. Four same-process
save/close/reopen pairs reproduce complete decoded RGB/PCM and saved project
bytes. The thirteen accepted movies, including two unit/metadata diagnostics,
total 74 seconds and 2,220 frames. Four strict candidate comparisons retain
all other payload and both bundled file hashes after thumbnail/duration caches.
The initial flattened audio control also reallocates clip IDs and removes its
copied Group-only lane flags. Thirty-four input/saved/current profile audits
pass without native compatibility errors; raw schema omissions remain separate.

Known-shift comparisons against the actual WAV exceed 0.99966 correlation;
the recording's one-second skip exceeds 0.99901 against a separate native
zero-offset render. Raw TREC decoding is not used as that alignment reference.
The silent hold's interior at 8.05–10 seconds contains only zero PCM samples;
the first 0.05 seconds retains a small native AAC boundary tail. These are
manual reopens in the same editor process, not fresh-process adapter runs.
Completed disposable verification data is removed after shipping. Explicit scene
sequencing follows below. Other RTF forms and remaining dynamic display controls
stay pending.

## Sequencing caption scenes

Version 0.58.0 adds explicit scene sequencing through the
[caption helper contract](helper.md#caption-json-editing). On Mac 2026.2.4
(2026.132), format 10, a JSON-authored two-scene input opens as four seconds
and native save drops its second scene. Its four-second movie contains only
the first recording. The schema's scene array does not establish native
preservation. The project/schema auditors now refuse that unsafe multiscene
input on this exact build. Stage its explicit single-timeline composition
before running `native_roundtrip.py` on a disposable copy.

The positive workflow keeps each scene's local tracks and clips inside a
native Group and places those Groups in supplied order. A recording scene and
a WAV scene, each four seconds, render as an eight-second sequence. Root lane
flags and metadata move into the scene Groups; the new root lane is neutral.
Existing child IDs, Quick Property bindings, source entries, transcriptions,
closed cues, displays and nested clocks survive staging. Native save then
performs its explicit clip-ID and property-reference reallocation. The operation
adds no media, recognition, vendor definitions or fonts.

Supply scene durations explicitly, including blank time. Six-second scene
intervals retain two-second black/silent gaps after their four-second content,
including the final tail. A blank final scene remains three seconds after
reopening. A separate one-frame gap retains the 30-fps boundary and unchanged
subframe word onsets. A third scene uses standalone Caption media for
`SCENE THREE` at global seconds eight–nine, followed by a clear to second ten.
These are JSON-authored constructions verified by native saving and rendering;
they do not establish a direct native multiscene editor command.

After sequencing, inspect the new Group ancestry and select the logical audio
or Caption owner. A WAV-only parent-clock trim/speed edit consumes logical
source seconds one–five over global seconds four–six. A global cue edit places
`SCENE EDIT` at 4.25–5.5 seconds; the first scene and both source transcripts
remain unchanged. Its bounded dynamic display begins with `story,` and clears
with the retimed audio. The retained source-file sample skip stays separate
from these nominal caption/word clocks.

Copied audio-mute flags produce the same picture/audio as a separate root-lane
mute control. Native closed captions hide under that mute while dynamic words
remain visible. Mapping still reports nominal cue/word clocks; it does not
assert visibility under every lane control. Both decoded muted movies contain
only zero PCM samples. Inspected blank-picture frames are exact black, and
measured gap/tail interiors contain only zero samples.

Seven primary exports verify all 1,831 cue/highlight frames, including blank
masks, source handoffs and the one-frame gap. Seven strict candidate comparisons
retain all other payload and bundled TREC/WAV bytes after native ID/property
remapping, empty nested Caption metadata omission and thumbnail/duration caches.
Forty-one single-scene input/saved/current profile audits pass; the raw
multiscene input has its one expected native-compatibility refusal and no
profile errors. The pinned raw schema omissions remain separately reported.

Six normal save/close/reopen pairs reproduce complete decoded RGB/PCM and
saved project bytes. Eighteen movies total 4,682 frames. The independently
assembled padded constructor and mute controls match complete video/audio;
the padded saved projects also match bytes. Flatter two-/three-scene controls
match complete pictures but differ in audio. In the two-scene pair, every
stereo sample outside 3.979–4.029 seconds matches; the largest join difference
is 266 signed-16-bit units. Do not promise sample identity across different
native Group hierarchies. These are same-process manual reopens, not
fresh-process adapter runs. Completed disposable verification data is removed.
Other RTF forms and remaining dynamic display controls stay pending. Scene
marker, quiz and hotspot destinations retain their separate completion work.

## Global closed-caption styling

Version 0.47.0 adds `set-style` for existing `timeline.captionAttributes`.
The [caption helper contract](helper.md#caption-json-editing) owns the spec,
supported fields/fonts and refusal rules. This edits global closed-caption
appearance independently of cue content, timing and dynamic-caption Callouts.
RTF bodies are preserved; the separate text editor below handles supported RTF
content. Resolving local rich-style overrides and physical font closure are unchanged.

In the historical Mac 2026.2.4 (2026.132) format-10 probe, Caption Settings
exposed font, size, text color, background color and background opacity.
Changing size from 32 to 48 changed only `fontSize`. `defaultFontSize` stayed
true. The available fonts were Arial, Trebuchet MS and Verdana. A native
Trebuchet/48/orange/blue control retained all cue points and the existing
global flags, language and legacy opacity value.

Background opacity changed the alpha byte of `backgroundColor` from 204 to
128, leaving `opacity: 0.5` unchanged. Zero alpha removed the panel. A change
to background RGB preserved opacity. The foreground-alpha controls were
JSON-authored, natively saved, reopened and rendered. No native foreground
opacity slider was established.

An orange Verdana/40 control with transparent background has three foreground
alpha states. Full and intermediate alpha produce different visible fills.
At zero, the native black glyph outline remains readable: changing foreground
alpha does not hide the complete caption. All saved alpha bytes survive native
reopening. Rendered video pixels do not establish a general color/linear-alpha
calibration. The blue panel stores RGBA 32/48/96/128 and an exercised interior
pixel renders RGB 79/86/109 over gray video; native and helper controls agree.

Six whole-document native/helper comparisons cover size, font, foreground RGB,
background RGB, background alpha and a combined Verdana/size/clear-panel edit.
The first save also normalizes the copied source's filename/channel metadata,
IDs, unit-opacity default and track heights. Later comparisons differ only in
thumbnail/command caches and requested style values. Four additional literal
candidates verify complete style replacement, intermediate/zero foreground
alpha and the standalone imported-caption owner. No native definition or font
file is distributed.

Seven eight-second variants use `First café & timing`, then
`Second caption → end` at four seconds, with clearing at seven. Native Add
Caption's audio-owned form and the standalone `Caption.captionData` form render
the same global style. Six first-save comparisons preserve every other payload
after thumbnail normalization and the standalone clip's four known initial
metadata defaults. Four independent reopened saves are byte-identical.

Ten native exports are 640×360 H.264 at 30 fps with stereo 44.1-kHz AAC.
All three repeat pairs reproduce their complete 240 RGB frames and PCM.
Both audio-owned helper exports and both standalone-caption exports reproduce
the native combined-style control's decoded RGB exactly. All ten outputs have
identical decoded audio. Three contact sheets contain 126 inspected phase
frames; fourteen full-size views verify the accent, arrow, font/size, panel,
fill and persistent outline. All 180 sampled cue/clear frames and 160 tone
windows retain their expected behavior; RMS is 0.06786–0.06817 with 440-Hz tone
power above 0.9996.

Twenty-three snapshots pass the exact-build schema/profile and native hazard
checks. Raw errors on the three standalone-Caption snapshots retain the pinned
upstream schema's existing missing-branch diagnosis; no profile correction is
added. Original and reusable baseline bytes remain unchanged; all seven bundled
media hashes agree. Completed disposable projects, exports, screenshots and audit
files are deleted after incorporation.

## Native RTF text editing

Version 0.48.0 adds RTF inspection and substring edits through the
[caption helper contract](helper.md#caption-json-editing). Use the decoded text
and occurrence index to prepare a guarded edit spec. The helper retains cue
clocks and global style; it does not flatten RTF into plain text or reconstruct
local style runs. Supported parsing and style inheritance belong to that helper.
[Microsoft's RTF specification](https://officeprotocoldoc.z19.web.core.windows.net/files/Archive_References/%5BMSFT-RTF%5D.pdf)
and [Apple's RTF extensions](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/AttributedStrings/Tasks/RTFAndAttrStrings.html)
describe grouped controls and Unicode text encoding. Complex document content
and other RTF representations retain a separate editing contract.

The Mac 2026.2.4 (2026.132), format-10 native caption editor accepts formatted
paste into its Caption Text field and saves Cocoa RTF with null `textAttributes`.
This provides a current-build RTF capture without relying on the dedicated SAMI
importer. The attempted import in this batch stalled in the documented
OneDrive-classification/file-read path before saving captions. The exact hung
editor process was sampled and stopped through Activity Monitor after preserving
saved/recovery bytes; the replacement process completed editing and exports.
No cloud settings changed. The unrelated original project retained its hash.

Native captures include separate bold and italic font runs, an ANSI-escaped
accent, Unicode arrow/omega, escaped braces and backslash, and a backslash plus
literal newline. A native emoji paste uses an additional font-table entry and
unsigned UTF-16 surrogate controls. The editor's Unicode spelling can differ
from the helper's signed controls without changing the decoded text.

A linked audio-owned candidate replaces bold `café` with `COFFEE`, appends an
italic `s`, changes another bold word, inserts Unicode before a line boundary,
replaces text inside literal braces and appends punctuation. A separate native
caption-editor control authors the expected result. A standalone Caption uses
the same saved RTF and edits. Both candidates independently save, close, reopen
and export twice. Their four complete decoded RGB streams match the native
expected control, including formatting and line layout. Their audio matches too.

A third candidate clears every character from the first RTF cue and replaces
text spanning a normal/bold boundary in the second. The cleared RTF retains its
header and controls but renders no caption panel. Two exports separated by an
independent reopen match a separate plain-text control authored with the
previously verified cue representation. Remaining literal braces, backslash,
accent and arrow render correctly. This control is JSON-authored; the separate
rich expected-result control above is authored through the native text editor.

Nine eight-second H.264/AAC movies retain 640×360, 30 fps and stereo 44100-Hz
audio. All three repeat pairs match complete decoded video/audio; all nine
movies have identical decoded audio. All 2160 frames pass cue/clear-state checks,
including the original three-second gap boundary and seven-second final clear.
Three edited project reopens are byte-identical. First saves of audio-owned
edits change only the thumbnail; standalone initialization adds only the four
previously observed Caption metadata defaults. Fourteen document/profile checks
pass without compatibility errors. Four standalone snapshots retain the known
93 raw upstream Caption diagnostics; no profile correction was added.

Native glyph limits remain visible. The original native bold `café` capture
renders an extra replacement glyph at its following style boundary. Replacing
that word with ASCII removes it in both independently authored expected output
and helper output. The emoji renders as a missing-glyph box in both edited
outputs, including the native control with its saved emoji font entry. Successful
RTF decoding does not prove native glyph coverage, repair an existing native
boundary defect or provide physical font closure. Inspect actual output before
delivery. Nested timing, other RTF forms and remaining dynamic controls are on
request.

The policy review exposed a deletion boundary that the initial native batch
did not exercise: deleting an encoded paragraph token after an undelimited
style control can join that control to remaining text. The editor now leaves
zero-width lexical separators at removed chunks. Fixed library and CLI tests
cover the original reproducer and multiple removed chunks separated by retained
style controls.

A focused native follow-up uses JSON-authored RTF from the captured text-only
form, including explicit paragraph controls. It replaces a bold word, appends
italic text, deletes two paragraph/text chunks across a retained italic switch,
and clears a complete later cue. Audio-owned and standalone variants each
save/reopen and export twice. All four movies match a separately authored
literal RTF/plain-clear control in complete decoded video/audio. Both project
reopens are byte-identical; all 1200 frames pass cue/clear checks. Nine additional
profile/hazard checks pass with the same known raw Caption-branch diagnostics.
The five follow-up movies retain the first batch's identical audio. Existing
global style, clocks, source data and unrelated payload survive.

## Dynamic-caption character spacing and ligatures

Mac 2026.2.5 (2026.136), format 10, stores native **H Spacing** in the
existing `kerning` double inside the dynamic display's static
`def.textAttributes` frame. Native zero and 0.10 save as 0 and 0.1; the
starting specimen has -0.02. These are raw signed native units. The
[caption helper contract](helper.md#caption-json-editing) owns accepted inputs,
build scope, coverage checks and refusal conditions. The exercised helper edit
preserves the inactive underline and strikethrough properties' partial ranges.

The native UI's Hoefler Text choice changes the full-placeholder `fontName`;
its fallback Bebas font and size remain separate. Native H Spacing edits change
only `kerning` and the command counter. Native Ligatures saves
`enable-ligatures` plus its reset companion. The existing annotation definition
route edits that flag without reconstructing rich styles. Font availability and
glyph shaping must be checked on the rendering host.

The isolated 600×160 specimen uses Hoefler Text at rich size 32 and eleven
synthetic glyph-test words, including office, affinity, fluff and waffle.
At zero spacing, enabling ligatures visibly joins suitable glyphs and changes
text width. Increasing spacing to 0.1 with ligatures disabled visibly spreads
letters and moves waffle to a second line. These source-word corrections are a
glyph fixture; they preserve original onsets and do not describe the source WAV.
This establishes positive shaping and spacing behavior on the exercised font,
not every font or a newly introduced 2026.2.5 feature.

Eleven four-second exports verify 1,320 word-highlight frames. Eight complete
decoded RGB/PCM pairs match: native UI/helper, helper/reopen, root/Group,
Group/reopen, root zero-spacing/Group reset, reset/reopen, root ligatures-on/
Group ligatures-on and its reopen. All eleven audio streams match. Inspected
word-state contacts show complete text and each expected highlighted word.
Six staged specimens retain their parsed payloads and source data after native
saves; the helper and Group controls also reopen. Native grouping remaps IDs
and moves the caption's vertical translation onto the Group; its reopen adds
unlocked child-lane metadata. Bundled
WAV/recording bytes and the protected original remain unchanged. Four saved
root/Group candidates have eight raw upstream schema errors each, zero errors
under the exact-build profile and zero native compatibility errors.

Box reflow and explicit font fitting have separate
[native output checks](#dynamic-caption-box-reflow-and-explicit-fitting).
[Outline placement](#dynamic-caption-outline-placement) has separate output
checks. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; fit with explicit width and font size instead.

## Dynamic-caption line spacing

Mac 2026.2.5 (2026.136), format 10, saves native **V Spacing** as the existing
bare `def.line-spacing` number. The isolated native 0→1.5 edit also adds
`default-callout-line-spacing: "0"` and increments the command counter.
Use the [annotation helper contract](helper.md#annotation-json-editing) for
accepted inputs, static parameter forms and refusal conditions. The exercised
CLI definition edit preserves unrelated styles, reset data, source words and
clocks; it uses the same annotation route as other caption layout fields.

The 600×160 Hoefler Text specimen from the
[character-spacing controls](#dynamic-caption-character-spacing-and-ligatures)
has rich size 32, spacing 0.1, disabled ligatures and a two-line first sentence.
At frame 24, changing V Spacing to 1.5 increases measured major white-glyph-band
separation by 48 pixels. Inspected contacts retain all eleven synthetic words
and their expected highlights. The source-word fixture retains its onsets and
is independent of the spoken source WAV. The single-line second sentence
remains complete. These observations establish visible line spacing on this
specimen, without guaranteeing fitting for arbitrary boxes or spacing values.

Eight four-second exports verify all 960 word-highlight frames. Six complete
decoded RGB/PCM pairs match: native UI/helper, helper/reopen, root/Group,
Group/reopen, root zero-spacing/Group reset and reset/reopen. All eight decoded
audio streams match. Four staged candidates retain their parsed payloads and
bundled media after native saves; the root helper and Group reset also reopen.
Native grouping moves the caption translation onto the Group and remaps IDs;
reopening adds unlocked child-lane metadata. The protected original remains
unchanged. Four saved candidates have eight raw upstream schema errors each,
zero corrected errors and zero native compatibility errors under the exact-build
profile. Deterministic regressions retain partial rich styles and reset data,
exercise scalar/static typed line spacing, reject invalid or animated forms
atomically and stage the existing CLI without writing the source.

## Dynamic-caption alignment

Mac 2026.2.5 (2026.136), format 10, saves the native alignment buttons in the
existing `def.horizontal-alignment` and `def.vertical-alignment` strings.
The [annotation helper contract](helper.md#annotation-json-editing) owns accepted
inputs and refusal conditions. Its definition route edits those fields while
preserving word binding, clocks, geometry, reset metadata and partial rich styles.
The first native horizontal edit in this specimen also adds owner
`metadata.default-text` RTF, reorders rich properties and expands inactive
underline/strikethrough ranges from 0–1 to 0–3. Native top alignment adds owner
`metadata.default-callout-vertical-alignment: "center"`. The helper preserves
the original partial ranges and matches the native UI's complete rendered output.

The 600×160, rich-size-32 Bebas specimen uses eleven synthetic glyph-test words
with unchanged source onsets. At frame 24, the leftmost white glyph pixel moves
from x=433 to 523 to 612 for left, center and right. Top, center and bottom place
the top white pixel at y=805, 806 and 807. Two otherwise matching Hoefler Text
controls move that pixel from y=799 to 827 for top→bottom. Vertical placement is
font-dependent here; these controls do not establish alignment against the full
background box's edges. Verify the intended visual position with the actual font
and text. The glyph fixture remains independent of the spoken source WAV.

Fourteen four-second exports verify all 1,680 word-highlight frames. Six complete
decoded RGB/PCM pairs match: native right/bottom UI/helper, helper/reopen,
root/Group, Group/reopen, native center/Group center reset and reset/reopen.
All fourteen decoded audio streams match. Inspected contacts retain all eleven
words and their expected highlights. Nine staged candidates retain parsed
payloads and bundled media after native saves; the helper and Group reset also
reopen. Native grouping moves the caption translation onto the Group, remaps IDs
and adds unlocked child-lane metadata on reopen. The protected original remains
unchanged. Four saved candidates have eight raw upstream schema errors each,
zero corrected errors and zero native compatibility errors under the exact-build
profile. Deterministic regressions cover both axes' choices and center restoration
on root/Group displays while retaining owner reset RTF, partial styles and geometry.

## Dynamic-caption box reflow and explicit fitting

Mac 2026.2.5 (2026.136), format 10, uses the caption's existing `def.width` and
`def.height` to control available space. Use the
[annotation helper contract](helper.md#annotation-json-editing) for box edits and
the [dynamic display contract](helper.md#caption-json-editing) for
explicit rich font size. Apply both to the selected caption, including a child
inside a native Group. The exercised helper edits retain partial unrelated rich
styles, source words, source/display clocks, reset RTF and ancestor geometry.
Changing a child's box does not recalculate its Group's bounds.

The native Bebas specimen contains eleven source-bound words over four seconds.
At rich size 96, a 600×160 box paginates the first sentence into `A SECOND VOICE`,
`TELLS ANOTHER` and `STORY.`. Reducing height to 40 clips the large glyphs.
Explicitly changing size to 32 fits the complete first sentence on one line in
600×40. At 240×40, that sentence uses two successive one-line pages; at 240×160,
it wraps into two simultaneous lines. All eleven words remain complete in the
inspected contacts for these unclipped layouts, with the expected active-word
highlights. Width and height control reflow and page capacity here; no separate
line-count field was observed in the native panel.

The foreman locally observed the following on 2026-12-13 with Camtasia Mac
2027.0.2 (build 2027.147), macOS 27.2 and format 10.0, no UI involved. A native
block display from `native_lua.py captions` saves `def.width` 480,
`def.height` 270, `def.word-wrap` 1 and `def.resize-behavior: "resizeText"`. With
12 spoken words, changing only `def.width` to 240 re-wrapped the caption from 2
lines to 3. This held both at the root and inside a Group that holds the audio
and the display, which `sequence-scenes` produced. Every candidate passed
`native_roundtrip.py --schema` with no readback mismatches, and the active-word
highlight stayed on the spoken word. Setting `def.word-wrap` to 0 produced no
visible change in that probe.
[Probe record](https://github.com/jbaruch/agentic-camtasia/pull/144#issuecomment-7681462847) · [Native verification record](https://github.com/jbaruch/agentic-camtasia/pull/140#issuecomment-7681391919)

In the historical probe, **Auto-resize text** saved `resizeText` versus `resizeCallout`.
Both settings produce identical decoded output in the 600×40, size-96 control;
both clip. Setting `word-wrap` to zero also produces identical decoded output
to the wrapped 240×160 control. These retained flags do not establish automatic
fitting or a working no-wrap option for this block-caption specimen. Choose an
explicit font size and inspect the rendered text; do not infer those behaviors
from saved flags. Other fonts, arbitrary text and box sizes need their own output
check. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; see the result below.

**Verified on 2027.0.2.** On Camtasia Mac 2027.0.2 (build 2027.147), macOS 27.2.1 (26B131), format 10.0, a disposable synthetic block specimen rendered at 960×540 through CLExporter with decoded-frame measurement. The automatic-fit values `resizeText` and `resizeCallout` survived save/reopen and rendered frame-identically; both clipped the size-96 glyphs in a 600×40 box, while a size-32 control fit each sentence. For no-wrap in a 240×220 box, typed double descriptors with `defaultValue` 1 and 0 rendered frame-identically to bare `1`. Separately, the earlier 2027.0.2 bare-`0` probe showed no visible change at width 240, and the historical frame-identical bare-`0` comparison used 240×160. The Lua `display:doubleParam("word-wrap")` accessor returned an invalid parameter object, so no Lua edit was saved. Editor frames were not compared, and other fonts, text and box sizes were not tested. [Export probe](https://github.com/jbaruch/agentic-camtasia/pull/198)

For explicit fit, set width with `skills/camtasia-project/scripts/annotations.py set`
and paginate as needed. The `fontSize` edit in
`skills/camtasia-project/scripts/captions.py set-display` requires a size run
spanning the full placeholder. The size-32 control used the synthetic block
specimen in the export probe. The passing fit regression in `tests/test_caption_layout.py`
uses a full-placeholder size run in its root and Group specimens. In the fresh
2027 `ABC` block shape, only the fields in `captions.py`'s `NATIVE_PREFIX_FIELDS`
accept the byte-0 prefix; see `set_display`.

Fifteen four-second exports cover 1,800 decoded frames. Ten complete RGB/PCM
pairs match across the two flag counterexamples, native UI/helper parity,
root/Group parity, helper/Group reopening and the selected Group child's return
to a one-line box. All fifteen audio streams match. Highlight checks cover all
1,560 frames in the thirteen unclipped exports, using four unique decoded layouts
and exact full-stream equality for their counterparts. Inspected contacts show
every word state. Four saved root/Group candidates have eight raw upstream schema
errors each, zero corrected errors and zero native compatibility errors under
the exact-build profile.

Native saves retain the helper payloads apart from thumbnail-cache updates in
the multiline root and one-line Group. The Group reopen adds unlocked child-lane
metadata. Source data, word clocks, bundled WAV/recording bytes and protected
originals remain unchanged. Native grouping remaps IDs and moves the caption's
translation onto its parent; the subsequent child-height edit preserves those
parent values. Two earlier cold opens of a separate size-96 glyph-test input
hung in native text layout. Each recovery followed a confirmed Not Responding
state and preserved input bytes. The successful UI-derived candidates do not
establish the cause or a general geometry restriction.

## Dynamic-caption outline placement

Mac 2026.2.5 (2026.136), format 10, renders the existing
`def.text-stroke-alignment` and `def.text-stroke-width` on a dynamic-caption
Callout. Use the [annotation helper contract](helper.md#annotation-json-editing)
for editing and refusal conditions. The exercised definition edits preserve
partial rich styles, owner reset RTF, source words, clocks and ancestor geometry.
The native stroke-weight edit adds owner
`metadata.default-callout-text-stroke-width: "4"`; helper edits retain that reset.
No placement switch was observed in the native caption panel.

The four-second Bebas specimen uses rich size 64, a 600×160 box and eleven
source-bound words. With stroke weight 8 and active-word extra width zero, the
colored active `TELLS` ink at frame 24 has these measured pixel bounds:

| Placement | Saved value | Ink width × height |
| --- | --- | --- |
| No outline | Weight zero | 118×50 |
| Center | 0 | 126×60 |
| Inside | 1 | 120×51 |
| Outside | 2 | 134×69 |

The colored mask includes active fill and stroke, rejecting isolated codec noise.
Inside stays within the unoutlined bounds to about two pixels; center and outside
expand them. Thick center/inside strokes consume the thin font's fill, including
the red active-word fill. A weight-2 inside control retains readable fill and
colored highlighting. Stroke changes also alter line wrapping and word-page
capacity in this specimen. Inspect legibility and layout with the intended font,
weight and box rather than assuming placement alone preserves them.

In the historical Mac 2026.2.5 UI probe, a native 600×160 Group around the thin inside control matched its root render.
Changing only the child's placement/weight to outside/8 retains those parent
bounds and clips the rounded block background. **Edit → Resize Group → To Visible
Size** changes the parent bounds to 616×176, plus UI bookkeeping, and restores
complete root-equivalent output. Child payload, parent translation, source clocks
and audio remain unchanged.

Use `timeline.py fit-group PROJECT --clip-id GROUP (--canvas | --visible)
--output CANDIDATE` to stage explicit Group bounds. `--canvas` changes only the
two size attributes. `--visible` fits static child rectangles and preserves their
positions, so previously clipped edges may become visible. It accepts an
untrimmed, unity-speed Group whose visual children are source-backed video or
images; audio contributes no bounds. Callouts are refused because their ink can
extend past the definition box. Visible fitting also refuses unsupported
geometry, animation and effects. Apply the candidate through the normal project
workflow and verify the save and render. Images verified natively on Camtasia
Mac 2027.0.2. [Native record](https://github.com/jbaruch/agentic-camtasia/pull/163#issuecomment-7687120389)

Fourteen four-second exports verify 1,680 active-word frames and eight complete
decoded RGB/PCM pairs across native UI/helper parity, root/Group inside parity,
root/resized-Group outside parity and independent reopening. The clipped Group
also reproduces its counterexample after reopening. All audio matches. Highlight
checks use colored fill/stroke masks across six distinct rendered layouts;
inspected contacts retain the expected word states. Native helper saves change
only thumbnail caches; grouping remaps IDs, moves translation onto the Group and
adds unlocked child-lane metadata on reopen. Bundled media, source words/clocks,
reset data and protected originals remain unchanged. Five saved root/Group
candidates each have eight raw upstream schema errors, zero corrected errors
and zero native compatibility errors under the exact-build profile. Remaining
rich-style/RTF work stays pending. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; use explicit width and font size.

## Dynamic-caption underline and strikethrough

Mac 2026.2.5 (2026.136), format 10, saves enabled native **Underline** and
**Strike-through** as integer `1` in their existing rich records; clearing saves
`0`. The caption strikethrough code is separate from ordinary annotation text's
signed-code contract. Use the [caption helper contract](helper.md#caption-json-editing)
to enable or clear these styles on an existing dynamic-caption Callout, including
a selected child inside a native Group. Other builds retain their existing
font/color editing contract. No source words or placeholder text are replaced.

The native specimen's literal placeholder is `ABC`. Its inactive underline and
strikethrough records initially cover bytes 0–1 with value zero. Enabling a style
writes value one over bytes 0–3; the native UI also expands the other inactive
style's range to 0–3. Clearing retains those full ranges with value zero. The
helper changes only the requested decoration. Its underline-only and
strikethrough-only candidates retain the other inactive 0–1 range and match the
native UI's complete rendered output. Existing owner `metadata.default-text`
reset RTF, unrelated rich fields, source words and clocks survive.

The four-second Bebas specimen uses rich size 64, a 600×160 box and eleven
source-bound words. Native exports visibly show underline, strikethrough, both
together and clearing. Lines follow the rendered caption words and active-word
colors, rather than styling the literal placeholder on screen. The helper's
combined-style output also matches after native grouping and reopening; clearing
inside that Group reproduces the undecorated root output. Group bounds and
translation remain independent and unchanged by helper style edits.

Thirteen four-second exports verify all 1,560 active-word frames and nine
complete decoded RGB/PCM pairs: native baseline/clear, three native UI/helper
style pairs, helper/reopen, root/Group both, Group/reopen, root clear/Group clear
and its reopen. Every audio stream matches. Four distinct rendered style states
have inspected word-state contacts, with full-stream equality for counterparts.
Four helper candidates retain their parsed payloads through native saves;
native grouping remaps IDs and moves translation onto the Group, and reopening
adds unlocked child-lane metadata. Bundled media and protected originals remain
unchanged. Five saved candidates each have eight raw upstream schema errors,
zero corrected errors and zero native compatibility errors under the exact-build
profile. Regressions cover independent/combined styles, clear/no-op behavior,
UTF-8 ranges, Group preservation, earlier-build font support, CLI staging and
atomic refusals for ambiguous or unfamiliar targets.

One cold open of the owned Group-construction copy stalled before grouping.
Activity Monitor confirmed the exact editor Not Responding; the sample showed
a blocked preview/window path and a font-layout wait. The preserved input opened
unchanged after recovering only that editor, and subsequent Group renders passed.
This does not establish a cause or permanent stability fix; use the
[native recovery procedure](native-verification.md#serialized-native-work-and-stability).
Other rich-style operations and RTF forms remain completion tasks. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; use explicit width and font size.

## Dynamic-caption bold and italic

Camtasia Mac 2027.0.2 (2027.147), format 10.0, saves rich font properties over
bytes 0–1 of the `ABC` placeholder on a fresh block dynamic caption. `set-display`
edits the existing weight run in place. With Arial, setting weight `400` rendered both
words regular and setting `700` rendered both bold after native save and reopen.

**Per-word weight — NO EFFECT.** A block dynamic caption takes the style for all
words from the rich run at byte 0. Split weight runs survive save and reopen.
The smallest reopening probe is the C/E pair with transcription `Alpha Bravo`.
In C, keep `ABC` and set weight `700` over bytes 0–1 and `400` over 1–3. In E,
set `def.text` to `Alpha Bravo` and weight `400` over bytes 0–6 and `700` over
6–11. After native save and reopen, export both. The decoded video for C
matched the all-bold control, and E matched the all-regular control.

Mac 2026.2.5 (2026.136), format 10, saves Arial **Regular**, **Bold**, **Italic**
and **Bold Italic** through separate existing rich font-weight and italic fields.
The native codes are weight `400`/`700` and italic `0`/`2`; the family remains
`Arial`. Use the [caption helper contract](helper.md#caption-json-editing) for
independent edits, combining styles and restoring Regular on a root caption or
selected native Group child. Font-family coverage still requires native output
verification; this specimen does not establish arbitrary weights or font faces.

The four-second specimen uses eleven actual source-bound words, Arial at rich
size 48, a 600×160 box, black ordinary outline, red/blue active-word styling and
a navy rounded background. All four styles visibly affect the rendered words.
Thirteen exports cover 1,560 active-word frames and nine matching complete
decoded RGB/PCM pairs: native Regular/reset, three native UI/helper style pairs,
helper/reopen, root/Group combined style, Group/reopen, native reset/Group reset
and its reopen. All audio matches. Four distinct style states have inspected
contacts for all eleven words; full-stream equality covers their counterparts.

Native helper saves retain all four candidates' parsed payloads. Native grouping
remaps child IDs and moves vertical translation onto the Group; reopening adds
unlocked child-lane metadata. Style edits retain the independent Group bounds,
source words and clocks, bundled media, unrelated styles and owner reset RTF.
Five saved candidates each have eight raw upstream schema errors, zero corrected
errors and zero native compatibility errors under the exact-build profile.
Regressions cover independent/combined styles, Regular reset, full UTF-8 ranges,
unrelated partial decorations, Group preservation, earlier-build font support,
CLI staging and atomic refusals for ambiguous or unfamiliar targets.

One cold open stalled before editing. Activity Monitor confirmed the owned
editor Not Responding; read-only sampling showed preview/window and font-layout
waits. Its byte-identical preserved input later opened after recovering only
that editor and first saving/closing a native empty project. This single
successful startup sequence establishes no root cause or permanent fix. Follow
the [native recovery procedure](native-verification.md#serialized-native-work-and-stability).
Other rich-style/RTF operations remain completion tasks. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; use explicit width and font size.
