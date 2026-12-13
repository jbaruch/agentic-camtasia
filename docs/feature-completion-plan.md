# Feature-complete 1.0

The operator's 2026-11-06 instruction makes 1.0.0 the final release after all
remaining release-plan gaps are complete. Scope includes closed/deferred issue
families and the [Mac coverage follow-ups](mac-feature-coverage.md#known-follow-ups).
Continue a patch/minor release after each feature. Keep 1.0.0 unpublished until
the completion audit below passes.

On 2026-11-07 the operator deferred quizzes (called "puzzles"), Snagit and
Audiate. Their remaining work, including quiz-specific SCORM session follow-ups,
is excluded from 1.0 and must be skipped until requested again. Existing shipped
support remains documented.

On 2026-12-12 the operator limited support and completion evidence to Camtasia
Mac 2027 (currently 2027.0.2). Produce evidence without UI interaction using
`native_lua.py`, AppleScript document commands, `native_roundtrip.py`, and
headless `export.py` (CLExporter). "Native UI/helper parity" now means parity
with a Lua-authored or Camtasia-saved reference. Earlier release entries
describe historical observations.

## UI-only residuals

These operations stay pending outside the 1.0 gate unless a non-UI route is
verified. Start with the smallest probe below.

| Residual | Smallest probe |
| --- | --- |
| Library drag gestures | For the file outcome, stage one disposable `.assetproj` and probe Lua `createGroupFromAssetProj`. Modifier and multi-selection gestures remain pending. |
| Template packages | Give one known-good `.camtemplate` to LaunchServices with the matching editor and check for a usable import through AppleScript document state or the resulting template files. |
| Licensing | Inspect the bundled licensing support tool for a documented noninteractive status command without changing license state. |
| New TREC recordings | Inspect the bundled Recorder's command-line options for an unattended capture route that can produce a short scratch TREC with event data. |
| Cursor Path Creator | Probe whether a Lua or AppleScript document command can add a `CursorPath` effect to a disposable `ScreenVMFile`; `cursor_paths.py` edits only existing effects. |
| Library asset lifecycle | With the editor closed, stage one complete owned `.asset` under a fresh Library name. Restart and probe Lua `createGroupFromAssetProj`. For archive intake, repeat with one uniquely named `.libzip` and inspect its companions and IDs. |
| Theme application for duplication. Theme application has no verified non-UI route. | Investigate the `run_camtasia_lua` surface and look for a Lua or AppleScript call that applies a `.tsctheme` file to an open document. |
| Blocking document prompts | Withhold one scratch source, then check whether AppleScript document inspection and Lua readback return or time out. Compare the headless export result. Preserve the backup and record any unresolved prompt. |
| Lua permission bootstrap | In a clean disposable macOS profile, write the script permission preference and run one read-only Lua call with a timeout. |
| Frame extension and unstitch | Probe `media:createExtendedFrame` on one short scratch clip and inspect the saved parent and hold. For unstitching, inspect the command inventory for `UnstitchMediaCmd` and compare one saved scratch parent. |
| SVG/Lottie native import | Probe `P:canLoadSource` on one self-contained file of each type. If accepted, use `P:createMedia` and compare saved source tracks and headless frames. |
| Placeholder creation | Probe `P:createPlaceholder` on one scratch clip and compare the saved owner, dimensions and timing. |
| Template-free caption transition and media clearing | Probe the `mediaAsCallout` transition setters on one caption and the `setQuickProperty*` family on one bound media property. Compare each save with a same-build specimen. |

## Backlog candidate

Caption SRT/VTT export is derivable from project JSON (`captionData` and
`AMFile.parameters.captions` points). It falls outside local-MP4 delivery.
`captions.py` has no sidecar export command.

## Out of scope

The operator excluded these on 2026-12-12. They do not block 1.0, and no probe
is run for them:

- Smart Player, web-page export, SCORM/LMS packaging and player checks. Delivery
  is a local MP4 from headless `export.py`; other formats come from that MP4 with
  local ffmpeg.
- Project format conversion to older Camtasia formats and native per-format
  export variants.
- Rev and Zoom/cloud integrations, including Rev/Zoom sign-in.
- Hotspot family remaining work (#9): it needs Smart Player to function or verify.
  Existing hotspot JSON authoring stays shipped; hotspot player behavior is
  unverifiable.

## Remaining capability families

Each row remains incomplete until its named gaps have concrete implementation
or an exercised native workflow, with the applicable verification evidence.
References define existing support and preserve the remaining limitations.
Closed historical issues retain their original scope; this checklist tracks the
additional 1.0 work independently of those issue states.

Linked moving recording captions ship in 0.53.0, moving-recording stitches in
0.54.0 and moving/held captions in 0.55.0. Mixed/multiple-source caption
composition ships in 0.56.0 through native Groups, including independent child
and source edits with common speed/cropping. The caption row remains pending
for other RTF forms and display controls. Block and active-word backgrounds
ship in 0.59.0; active-word stroke color and glow ship in 0.60.0. Explicit caption-scene sequencing
ships in 0.58.0; interactive scene destinations retain their separate rows. Nonzero audio-file
sample offsets ship in 0.57.0 with distinct physical and nominal caption clocks.
Saved block-transition selection, None and reversal ship in 0.61.0 with native
UI/helper and root/Group save/reopen/render comparisons. Character spacing ships
in 0.63.0 with positive ligature shaping and root/Group rendering evidence.
Line spacing through the existing annotation route ships in 0.63.1 with visible
line-gap changes, native UI/helper parity and root/Group reset/reopen checks.
Alignment through that route ships in 0.63.2 with root/Group persistence and
font-dependent vertical placement documented against native controls.
Box reflow, word pagination and explicit font fitting ship in 0.63.3 with native
UI/helper and root/Group reopen output; automatic fitting and disabling wrapping
remain unfinished. Outline placement and its explicit native Group-resize workflow
ship in 0.63.4. Underline/strikethrough editing and clearing ship in 0.64.0 with
independent style preservation and native root/Group reopen output.

| Status | Remaining gap | Contract and tracking |
| --- | --- | --- |
| Pending | Native linked-recording frame-extension parents, their separate unstitched holds and cross-join effect curves are verified through the existing helpers in 0.67.1. Root linked moving recording Motion Paths, explicit points and orientation/bypass/removal with preserved system audio ship in 0.68.0. Group-contained linked paths, including nested Groups and preserved ancestor clocks/bounds, ship in 0.69.0. Further effect-specific point/resource controls and other container forms remain. | [#2](https://github.com/jbaruch/agentic-camtasia/issues/2), [effects](../skills/camtasia-project/references/advanced-features.md), [cursor paths](../skills/camtasia-project/references/cursors.md). |
| Pending | Group-contained linked moving recording behaviors ship in 0.33.0 and selected native phase-style copying in 0.34.0; further behavior controls and linked owner forms remain. | [#3](https://github.com/jbaruch/agentic-camtasia/issues/3), [behaviors](../skills/camtasia-project/references/behaviors.md), [recording owners](../skills/camtasia-project/references/behavior-recordings.md). |
| Pending | Discrete timed annotation rich styles and effective-state clearing ship in 0.36.0. Native sizing/ligature switches ship in 0.37.0 and static region strength/color/inversion edits in 0.38.0. Standalone keystroke key/style/visibility edits with explicit geometry ship in 0.39.0. Group-contained keystroke edits and native Group sizing ship in 0.40.0. Standalone Sketch Motion drawing-time and stroke controls ship in 0.41.0. Group-contained and trimmed/speed-adjusted Sketch Motion controls ship in 0.42.0. Root and Group-contained text wrapping and outline placement, including retained timed rich states, ship in 0.43.0. Continuous text-outline intervals, coupled easing/removal and Group/trim/speed clocks ship in 0.44.0. Continuous remix fill/stroke intervals, combined text/shape outlines and Group/trim/speed clocks ship in 0.45.0. Group-contained discrete rich-style authoring and effective-state clearing ship in 0.46.0, including selected-child trim/speed clocks and retained continuous outlines. Remaining native shape/text controls still need completion. | [#4](https://github.com/jbaruch/agentic-camtasia/issues/4), [annotation ranges](../skills/camtasia-project/references/annotation-rich-ranges.md), [region controls](../skills/camtasia-project/references/advanced-features.md#static-region-controls), [Group keystrokes](../skills/camtasia-project/references/advanced-features.md#group-contained-keystroke-edits), [text editing](../skills/camtasia-project/references/annotation-text-edits.md). |
| Pending | Global closed-caption styling ships in 0.47.0 and text-only native RTF edits in 0.48.0. Group closed clocks ship in 0.49.0; Group source-word mapping/retiming and parent-clock display bounds ship in 0.50.0. Ordinary-AV stitched parent cues, separate source-word/display clocks and parent retiming ship in 0.51.0. Audio-only stitched clocks, parent cue edits and subframe audio cuts ship in 0.52.0. Root/Group moving recording captions ship in 0.53.0 and same-source moving-recording stitched captions in 0.54.0. Moving/held recording stitch clocks and separate caption layers over silent holds ship in 0.55.0. Mixed/multiple-source caption composition ships in 0.56.0 through native Groups with independent child/source clocks. Nonzero audio-file sample offsets ship in 0.57.0 with separate physical audio and nominal caption clocks. Explicit native Group sequencing for CSML-only caption scenes ships in 0.58.0. Block and active-word backgrounds ship in 0.59.0 with native root/Group preservation and rendering; active-word stroke color and glow ship in 0.60.0 with native UI/helper and root/Group comparisons. Native-template block-transition selection and reversal ship in 0.61.0. Character spacing and positive native ligature shaping ship in 0.63.0; line spacing through the existing annotation route ships in 0.63.1, and alignment with font-dependent vertical placement in 0.63.2. Box reflow, word pagination and explicit font fitting ship in 0.63.3; outline placement with explicit native Group sizing ships in 0.63.4. Automatic fitting and disabling wrapping remain unfinished. Underline/strikethrough editing and clearing ship in 0.64.0 with native root/Group output. Bold/italic edits and Regular reset ship in 0.65.0 with native root/Group output. Other rich-style/RTF forms and remaining dynamic display controls still need completion. | [#5](https://github.com/jbaruch/agentic-camtasia/issues/5), [captions](../skills/camtasia-project/references/captions.md). |
| Pending | Additional themed/animated Quick Property controls and theme/resource combinations. | [#6](https://github.com/jbaruch/agentic-camtasia/issues/6), [#7](https://github.com/jbaruch/agentic-camtasia/issues/7), [Quick Properties](../skills/camtasia-project/references/quick-properties.md), [theme duplication](../skills/camtasia-project/references/theme-duplication.md). |
| Pending | Group-contained linked moving recording mattes ship in 0.32.0; native linked-recording stitched parents and unstitched silent holds ship in 0.35.0, including the trimmed-frame picture limitation. Further container forms and any working native point-intensity representation remain. | [#8](https://github.com/jbaruch/agentic-camtasia/issues/8), [recording mattes](../skills/camtasia-project/references/matte-recording-owners.md), [composition](../skills/camtasia-project/references/matte-composition.md). |
| Out of scope | Linked/placeholder hotspot owners and additional scene/marker clocks. Needs Smart Player to verify; excluded from 1.0 on 2026-12-12. Existing hotspot JSON authoring stays shipped; player behavior is unverifiable. | [#9](https://github.com/jbaruch/agentic-camtasia/issues/9), [hotspot owners](../skills/camtasia-project/references/hotspot-recording-owners.md). |
| Deferred | Linked/audio/placeholder quiz owners, additional scene clocks and feedback destinations. Operator deferred quizzes on 2026-11-07; skip this work for 1.0. | [#10](https://github.com/jbaruch/agentic-camtasia/issues/10), [quiz owners](../skills/camtasia-project/references/quiz-recording-owners.md). |
| Deferred | Remaining quiz-specific SCORM edition resume and interrupted/rejected-save/restart/cancel paths. Skip with the operator's quiz deferral. | [#11](https://github.com/jbaruch/agentic-camtasia/issues/11), [SCORM runtime](../skills/camtasia-project/references/advanced-features.md#suspending-and-resuming-a-quiz-session). |
| Pending | Staged source-bundle packing with explicit selection, independent media copies, companion preservation and native relocation ships in 0.66.0. Physical font inventory and explicitly licensed whole-file handoffs ship in 0.67.0; native font-present activation/recovery, complete font closure, internal/installation resources and other transport guarantees remain pending. | [#12](https://github.com/jbaruch/agentic-camtasia/issues/12), [media](../skills/camtasia-project/references/media.md), [Lottie](../skills/camtasia-project/references/lottie.md), [SVG](../skills/camtasia-project/references/svg-images.md). |
| Out of scope | Rev/Zoom/cloud integrations, excluded on 2026-12-12. The local-MP4 Rev import, populated Effects tab and saved-project rerender verified on 2026.2.5 in 0.62.0 stay as historical evidence. | [#13](https://github.com/jbaruch/agentic-camtasia/issues/13), [integrations](../skills/camtasia-project/references/advanced-features.md#companion-apps-and-connected-imports). |
| Deferred | Audiate and Snagit companion handoffs. Operator deferred both on 2026-11-07; skip this work for 1.0. | [#13](https://github.com/jbaruch/agentic-camtasia/issues/13), [integrations](../skills/camtasia-project/references/advanced-features.md#companion-apps-and-connected-imports). |
| Pending | Remaining Library lifecycle operations, including permanent deletion and root/ancestor return. Modifier and multi-selection drag gestures are UI-only residuals. | [#14](https://github.com/jbaruch/agentic-camtasia/issues/14), [Library](../skills/camtasia-project/references/library.md). |

## Caption completion tasks

The caption family remains pending. Its next concrete operations are:

- Complete automatic dynamic-caption fitting and disabling wrapping. Outline
  placement ships in 0.63.4 with native output, thick-stroke legibility limits and
  an explicit native Group resize that restores its clipped background.
  Box-driven reflow, word pagination and explicit font fitting through
  the existing annotation/display routes ship in 0.63.3 with native UI/helper and
  root/Group reopen parity. The measured auto-fit and no-wrap flags leave output
  unchanged; their saved values do not complete those operations.
  Reuse that route where native results hold. The 0.63.0 spacing batch establishes
  positive ligature shaping and character spacing. Alignment through the existing
  route ships in 0.63.2 with native controls, font-dependent vertical shifts,
  partial-style preservation and root/Group center reset/reopen comparisons.
- Complete remaining rich-style operations. Underline/strikethrough editing and
  clearing ship in 0.64.0, including native inactive-prefix normalization and
  independent style preservation. Bold/italic edits and Regular reset ship in
  0.65.0 with native UI/helper and root/Group reopen output. Line spacing through
  the existing annotation route ships in 0.63.1 with native UI/helper and root/Group reset/reopen
  output checks. The native placeholder has partial rich ranges; uniform
  annotation-rich edits refuse that specimen.
  The spacing helper preserves those unrelated ranges. Retain word binding and
  ranges when establishing each remaining operation.
- Inventory the other RTF representations against the existing caption-text
  contract, obtain concrete native/imported specimens and implement or exercise
  their remaining operations. Text-only Cocoa RTF support in 0.48.0 does not
  establish complex document content or every imported representation.

Keep unknown operations pending during this inventory. The
[caption reference](../skills/camtasia-project/references/captions.md) records
existing native observations and verification limits.

## Completion audit

- Expand each remaining family into the concrete operations its source contract
  identifies; keep unknown or unimplemented capabilities pending.
- Reuse Camtasia Mac 2027 evidence. Verify each new representation or operation
  on the target 2027 build without repeating completed setting matrices.
- Retain deterministic coverage for shipped code and native save/reopen plus
  rendering, player or resource-closure checks appropriate to each operation.
- Verify required companion applications, licenses and accounts for supported
  non-UI handoffs. Record any unavailable non-UI operation and its probe.
- Keep destructive native operations subject to action-time confirmation and
  independently verified recovery under their existing contracts.
- Record completion evidence and the published patch/minor release for each gap.
  A guard, an unsupported/unknown label, a closed issue or a passing narrow test
  alone does not complete a capability.
- Before 1.0.0, audit every active row against the current source, native evidence and
  actual published/installed behavior. Require all in-scope work to be complete,
  current-head policy approval, passing CI and fresh installed-consumer checks.
- Retain explicit deferrals and UI-only residuals as pending exclusions.
- Publish and verify 1.0.0 only after that audit passes. Preserve its source-bound
  tag, publisher and retrievable-asset checks through final cleanup.
