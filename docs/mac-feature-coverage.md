# Mac feature coverage

This summary distinguishes reusable JSON editing from broader native feature
knowledge. Version 0.1 has shipped. Continued work follows the
[release plan](release-plan.md); the 1.0 scope is the ranked backlog in the
[completion plan](feature-completion-plan.md#capability-completion).

## Current coverage

Native verification uses Camtasia Mac 2027.0.2, build 2027.147, format 10.0
and command-only checks. Earlier-build and UI observations linked here are
non-executable historical evidence.

| Family | Reusable editing or documented native support |
| --- | --- |
| Projects and sources | Inspection, IDs/references, partial validation, exact numeric handling, source manifests, candidate staging, guarded writes and backups. |
| Animation | Visual intervals, easing, removal and empty markers; explicit Motion Path points, orientation, bypass and removal on verified visual owners, including frozen/stitched forms and root linked moving recordings (0.68.0) and Group-contained linked recordings (0.69.0), with preserved system audio and ancestor clocks/bounds. |
| Transitions | Root-track Fade construction and existing scalar/duration/removal editing. Native references cover all 179 current palette presets, one/shared edges, short clips, source skips, gaps, retiming and preroll. |
| Effects and mattes | Native-template visual effect creation, static edits and typed effect curves on ordinary and moving/frozen/stitched recording owners; LUT resource/range/easing controls; supported track/media mattes including moving/frozen recordings and stitched parents, modes, linear/nonlinear intensity curves and lifecycle. Linked recording frame extensions retain direct parent effects/curves and separate silent holds. Native references cover current visual, LUT and gesture families. |
| Annotations and behaviors | Native specimens for all 134 annotation entries and thirteen behaviors. Annotation template construction preserves clocks, drawing modifiers and one-sided Fades; root or Group-contained Sketch Motion drawing-time/thickness/RGB controls include trimmed/speed-adjusted clips; existing shape controls, text wrapping/outline placement, continuous text-outline width/RGBA and remix fill/stroke intervals with coupled geometry/easing/removal, Unicode text, static mixed rich-style ranges and styled substring edits are editable. Behavior template construction, phase timing/static edits, bypass and removal include direct moving/frozen recordings and stitched parents; [recording controls](../skills/camtasia-project/references/behavior-recordings.md) retain native clock origins. |
| Captions and audio | Explicit caption-scene sequencing, closed cue/RTF/global-style editing, recognized-word edits, supported root/Group/stitched clocks, retained audio-file sample offsets and existing dynamic display controls. Native interchange and current audio processing, alignment, fades, ducking and outputs remain separately documented. |
| Cursors and input | Explicit generated cursor point editing on root ordinary/linked video and complete path overrides/restoration on standalone moving recordings, including trimmed 2× clocks and static holds. Explicit left/right authored clicks support generated paths and standalone recordings. Smoothing, click presets, keystroke styles and Window Spotlight retain separate source clocks and output controls. |
| Hotspots | JSON action editing and observed single-scene nested/retimed marker clocks, with a Group reload-drift guard. Earlier browser click/seek tests are historical. Hotspot player behavior is unverifiable within local MP4 delivery. |
| Quizzes and surveys | JSON question/answer/feedback editing, supported owner transfers, and four question/survey kinds. Quiz work is deferred. SCORM outputs and fourth-edition session resume are historical evidence. |
| Quick Properties and themes | Reusable Group binding, text/color and media replacement/clear helpers, and resource/package contracts. `apply-theme` applying a theme color to a bound Callout outline is verified on 2027.0.2; native theme duplication is a historical UI observation. |
| Library and resources | Staged independent source bundles with native relocation verification; filesystem inspection and hard-link safeguards. Archive intake, sorting and copy/move observations are historical. Lottie/SVG image inspection and explicit PNG embedding with native relocation checks; fonts and other dependency limits remain explicit. |
| Delivery | Local MP4 through headless `export.py`. WebM, GIF, MOV and audio outputs are ffmpeg from local MP4 (not native exports). Smart Player, web-page export, SCORM/LMS packages and player checks are out of scope; transparent WebM is out of scope because MP4 has no alpha. See [delivery](../skills/camtasia-project/references/delivery.md). |

Individual helpers retain their named Mac build, format and owner restrictions.
The [feature map](../skills/camtasia-project/references/features.md) and linked
references define each supported representation; the
[helper contract](../skills/camtasia-project/references/helper.md) defines commands.

## Known follow-ups

The operator's quiz, Snagit and Audiate deferrals in the
[completion plan](feature-completion-plan.md) are excluded from the 1.0 gate.
The follow-ups below are outside the 1.0 scope and are done on request; they
include those deferred capabilities for reference.

- Further effect/behavior controls, further animated annotation styles, other caption RTF forms/display controls and additional themed/animated Quick Property controls.
- Additional requested Library lifecycle operations and theme resource combinations.
- Further owner/container/scene clocks in matte, hotspot and quiz editing.
- Further requested SCORM interrupted-session and resume behavior.
- Dependency closure beyond source-bin files, including physical fonts and internal assets.
- Companion-app and connected-import work follows the deferrals and exclusions in the completion plan.

See [issues #1–#14](https://github.com/jbaruch/agentic-camtasia/issues) for concrete
acceptance criteria and [the release scope](release-plan.md) for maintenance
priority. Completed native matrices are reused; new setting combinations are
checked as requested rather than treated as an open-ended release gate.
