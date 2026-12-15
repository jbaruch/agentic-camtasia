# Release plan

The initial 0.1 scope was frozen on 2026-10-29 and version 0.1.0 was published
on 2026-11-01. On 2026-11-05 the operator requested continued feature shipping,
with a patch or minor release after each feature. The repository is
[jbaruch/agentic-camtasia](https://github.com/jbaruch/agentic-camtasia).

On 2026-11-06 the operator defined the final release as **1.0.0, feature-complete**
across all remaining gaps in this plan, including closed/deferred issue families.
The [feature-completion plan](feature-completion-plan.md) tracks that requirement.
An issue's closed/deferred state alone does not establish 1.0 completion.
On 2026-11-07 the operator explicitly deferred quizzes (called "puzzles"), Snagit
and Audiate. Skip their remaining work, including quiz-specific SCORM session
follow-ups, and exclude it from the 1.0 gate; retain
the other gaps in the completion plan.

On 2026-12-12 the operator limited plugin support to Camtasia Mac 2027
(currently 2027.0.2). Completion evidence uses `native_lua.py`, AppleScript
document commands, `native_roundtrip.py`, and headless `export.py` (CLExporter)
without UI interaction. "Native UI/helper parity" now means parity with a
Lua-authored or Camtasia-saved reference. Earlier release entries describe
historical observations.

On 2026-12-12 the operator also limited delivery to local export: headless MP4
through `export.py`. Smart Player, web-page export, SCORM/LMS packaging and
player checks are out of scope. Other formats come from the local MP4 with local
ffmpeg. Format conversion to older Camtasia formats and native per-format export
variants are out of scope. Rev and Zoom/cloud integrations are out of scope, so
issue #13's remaining work leaves the 1.0 gate. Hotspot remaining work (#9) also
leaves the 1.0 gate because it needs Smart Player to verify; existing hotspot
JSON authoring stays shipped and its player behavior is unverifiable.

## UI-only residuals

Fresh `record.py` captures render recorded cursor events in Camtasia, closing
the last UI-only residual. Smart Player/web export, format conversion and
Rev/Zoom integrations are out of scope as of 2026-12-12. [Completion plan](feature-completion-plan.md#ui-only-residuals)

## Earlier releases

Version 0.66.0 adds staged independent source bundles with explicit source
selection, companion preservation and verified native relocation after earlier
paths are withheld. Physical fonts, installation assets and other internal
resource closure remain pending.

Version 0.65.0 adds independent dynamic-caption bold/italic edits and Regular
reset on Mac 2026.2.5, with native UI/helper and root/Group reopen output. Other
rich-style/RTF operations stay pending. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering.

Version 0.64.0 adds dynamic-caption underline/strikethrough editing and clearing
on Mac 2026.2.5, including native inactive-prefix normalization, independent
style preservation and root/Group reopen output. Remaining rich-style/RTF work stays pending; in the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering.

Version 0.63.4 verifies dynamic-caption outline placement through the existing
annotation route, including thick-stroke legibility limits and a native Group
resize workflow that restores a clipped background. Remaining rich-style/RTF work stays pending. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering.

Version 0.63.3 verifies dynamic-caption box reflow, word pagination and explicit
font fitting through the existing annotation/display routes, including root/Group
save/reopen output. Outline placement and remaining rich-style/RTF work stay pending; in the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering, so retained flags alone do not count.

Version 0.63.2 verifies dynamic-caption alignment through the existing
annotation route, with native controls, partial-style preservation, root/Group
center reset/reopen renders and documented font-dependent vertical shifts.
Wrapping, outline placement, sizing and remaining rich-style/RTF work stay pending.

Version 0.63.1 verifies dynamic-caption line spacing through the existing
annotation route, with visible line-gap changes, native UI/helper parity and
root/Group reset/reopen renders. Other caption layout and RTF tasks remain.

Version 0.63.0 adds dynamic-caption character spacing on Mac 2026.2.5 and
verifies positive ligature shaping through the existing annotation route.
Native UI/helper and root/Group reopen renders match; remaining layout and
RTF operations stay pending in the completion plan.

Version 0.61.0 adds native-template block-transition selection and reversal for
dynamic captions, including None and independent duration preservation. Native
UI/helper and root/Group save/reopen/render checks retain source words and clocks.
Versions 0.59.0 and 0.60.0 add backgrounds, word stroke color and glow.
Other RTF forms and remaining dynamic display controls stay pending.

The source repository and feature backlog are public. ACR 0.2.1 resolves GitHub
installs from versioned package releases.

## Subsequent releases

- Keep native media, vendor resources, machine diagnostics and agent installer
  state local when preparing subsequent updates.
- Ship each feature separately through a reviewed PR and a semver bump in both
  manifests and the Python lockfile's root-package entry.
- Run the deterministic CI gates before tag-triggered ACR publication. Confirm
  the resulting GitHub release assets and an installed-consumer acceptance check.
- Apply the temporary Claude review waiver recorded in `AGENTS.md`; retain the
  current-head Codex policy review.
- Run the existing deterministic gates and a clean installed-consumer acceptance
  check against each release candidate. Counts are observations, not exit criteria.
- Keep the MIT license in the source repository.

## Post-release feature backlog

All fourteen issues are enhancements and explicitly do not block v0.1.

| Issue | Capability |
| --- | --- |
| [#1](https://github.com/jbaruch/agentic-camtasia/issues/1) | Transition preset constructors shipped in 0.2.0. |
| [#2](https://github.com/jbaruch/agentic-camtasia/issues/2) | Native-template constructors in 0.3.0 and LUT resource/range/easing controls in 0.4.0; linear typed-double effect curves in 0.5.0 and nonlinear intervals in 0.13.0; recording/frozen/stitched effect curves in 0.18.0 and native-template construction/lifecycle in 0.19.0; explicit created-cursor point editing in 0.23.0 and standalone recorded-cursor overrides/restoration in 0.24.0; explicit generated/recorded cursor click authoring in 0.25.0; root linked moving recording effect constructors/lifecycle and complete timed-template copying in 0.27.0, plus interval-curve authoring/clearing in 0.28.0; Group-contained linked moving recording construction/lifecycle and timed-template copying in 0.30.0, plus interval-curve authoring/clearing in 0.31.0. Native linked-recording frame-extension parents, unstitched holds and cross-join effect curves are verified through the existing helpers in 0.67.1. Root linked moving recording Motion Paths and their orientation/bypass/removal lifecycle ship in 0.68.0 with preserved system audio. Group-contained linked paths, including nested Groups and preserved ancestor clocks/bounds, ship in 0.69.0. Other point and effect-specific controls remain. |
| [#3](https://github.com/jbaruch/agentic-camtasia/issues/3) | Native-template behavior construction, phase timing/static edits, bypass and removal shipped in 0.6.0; direct moving/frozen recordings and stitched parents in 0.20.0; root linked moving recording mirrors with source/timeline reset preservation in 0.29.0; Group-contained linked moving recording construction, phase editing and lifecycle in 0.33.0; selected native phase-style copying, including activation/None and reset preservation, in 0.34.0. Further linked forms and preset-specific controls retain separate contracts. |
| [#4](https://github.com/jbaruch/agentic-camtasia/issues/4) | Standalone native-template constructors and existing shape/uniform text controls shipped in 0.7.0; static mixed rich-style ranges in 0.21.0; mixed-style substring replacement, insertion and deletion in 0.22.0. Discrete timed rich-style steps and effective-state clearing ship in 0.36.0. Native sizing/ligature switches ship in 0.37.0 and static region strength/color/inversion edits in 0.38.0. Standalone keystroke key/style/visibility edits with explicit geometry ship in 0.39.0; Group-contained keystroke edits and the native Group sizing workflow ship in 0.40.0. Standalone Sketch Motion drawing-time and stroke controls ship in 0.41.0. Group-contained and trimmed/speed-adjusted Sketch Motion controls ship in 0.42.0. Root and Group-contained text wrapping and outline placement, including retained timed rich states, ship in 0.43.0. Continuous text-outline intervals, coupled easing/removal and Group/trim/speed clocks ship in 0.44.0. Continuous remix fill/stroke intervals, combined text/shape outlines and Group/trim/speed clocks ship in 0.45.0. Group-contained discrete rich-style authoring and effective-state clearing ship in 0.46.0, including selected-child trim/speed clocks and retained continuous outlines. Remaining native shape/text controls retain separate contracts. |
| [#5](https://github.com/jbaruch/agentic-camtasia/issues/5) | Closed cue authoring, recognized-word corrections, root clock mapping/retiming and existing dynamic display controls shipped in 0.8.0. Global closed-caption styling ships in 0.47.0; text-only native RTF edits ship in 0.48.0. Group closed clocks ship in 0.49.0; source-word mapping/retiming and parent-clock display bounds ship in 0.50.0. Ordinary-AV stitched parent cues, separate source-word/display clocks and parent retiming ship in 0.51.0. Audio-only stitched clocks, parent cue edits and subframe audio cuts ship in 0.52.0. Root/Group moving recording captions ship in 0.53.0 and same-source moving-recording stitched captions in 0.54.0. Moving/held recording stitch clocks and separate caption layers over silent holds ship in 0.55.0. Mixed/multiple-source caption composition ships in 0.56.0 through native Groups with independent child/source clocks. Nonzero audio-file sample offsets ship in 0.57.0 with separate physical audio and nominal caption clocks. Explicit native Group sequencing for CSML-only caption scenes ships in 0.58.0. Block and active-word background controls ship in 0.59.0; active-word stroke color and glow ship in 0.60.0. Native-template block-transition selection and reversal ship in 0.61.0. Character spacing and positive ligature controls ship in 0.63.0; dynamic line spacing through the existing annotation route ships in 0.63.1 and alignment in 0.63.2. Box reflow, word pagination and explicit font fitting ship in 0.63.3; outline placement with explicit Group sizing ships in 0.63.4. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; explicit width and font size with pagination is the supported route. Underline/strikethrough editing and clearing ship in 0.64.0 with native root/Group output. Bold/italic edits and Regular reset ship in 0.65.0 with native root/Group output. Other rich-style/RTF forms and remaining display controls remain. |
| [#6](https://github.com/jbaruch/agentic-camtasia/issues/6) | Group binding/value edits, linked text/color/media controls and native media replacement/clear shipped in 0.9.0. |
| [#7](https://github.com/jbaruch/agentic-camtasia/issues/7) | Independent native theme duplication, UUID/label restoration and separate logo resources verified/documented in 0.9.1. |
| [#8](https://github.com/jbaruch/agentic-camtasia/issues/8) | Nonlinear intensity intervals shipped in 0.10.0 and moving/frozen/stitched owners in 0.11.0; atomic media/track compositions with Group/root interaction controls in 0.12.0; root linked moving recording mattes with recorded-audio preservation in 0.26.0; Group-contained linked moving recording lifecycle/intensity curves and mixed track controls in 0.32.0. Native linked-recording frame extensions, stitched-parent mattes and unstitched silent holds ship in 0.35.0. On 2027.0.2, silent moving, frozen and stitched recording owners were verified natively from an operator recording ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7709403517)). Linked recordings with audio passed in 0.88.0 on 2027.0.2, format 10.0 ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7713524568), [format addendum](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7721881784)). Further containers and point forms remain. |
| [#9](https://github.com/jbaruch/agentic-camtasia/issues/9) | Standalone frozen-recording and stitched-parent hotspots with marker clocks shipped in 0.14.0. Linked variants, placeholders and additional scene clocks remain, but are out of scope on 2026-12-12 because they need Smart Player to verify. |
| [#10](https://github.com/jbaruch/agentic-camtasia/issues/10) | Standalone frozen-recording and stitched-parent quiz authoring, editing, retiming and owner transfer shipped in 0.15.0. Remaining quiz work is deferred by the operator on 2026-11-07 and excluded from 1.0. |
| [#11](https://github.com/jbaruch/agentic-camtasia/issues/11) | Further quiz-specific SCORM resume and interrupted sessions are deferred with quizzes and excluded from 1.0. |
| [#12](https://github.com/jbaruch/agentic-camtasia/issues/12) | Lottie image inventory/embedding shipped in 0.16.0 and SVG image inspection/byte-preserving PNG embedding in 0.17.0; staged source bundles with native relocation ship in 0.66.0. Physical font inventory and explicitly licensed whole-file handoffs ship in 0.67.0. Relocated Regular/Bold caption export through the handoff matches installed faces on 2027.0.2. Editor-side font activation/recovery and complete render-resource closure remain. |
| [#13](https://github.com/jbaruch/agentic-camtasia/issues/13) | Rev/Zoom/cloud integrations are out of scope on 2026-12-12 and excluded from 1.0. Audiate and Snagit handoffs are deferred by the operator on 2026-11-07 and excluded from 1.0. |
| [#14](https://github.com/jbaruch/agentic-camtasia/issues/14) | Installed Library management and archives are on-disk operations checked against Camtasia's Library code on 2027.0.2 (0.93.0, 0.94.0). Template installation was checked against Camtasia's TemplateManager on the same build. Panel selection is not an agent input. Complete for the path-based scope. |

Use the distributed feature references for workflows verified on Camtasia Mac 2027.
Historical native observations describe their exercised build and specimen;
they do not require retaining test movies or repeating completed matrices.
