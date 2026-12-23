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

There are no UI-only residuals. The [route inventory](ui-route-inventory.md)
records 56 routes, 0 residuals, and 4 out-of-scope entries.

Additional named residuals from the related completion probes:

| Residual | Smallest non-UI probe |
| --- | --- |
| Native matte intensity points | Take one Camtasia-saved 2027 point-form specimen if one becomes available. Roundtrip and compare an intermediate frame with a working positive-duration interval. [#142](https://github.com/jbaruch/agentic-camtasia/pull/142) records rejection of the tested linear point form. |
| Non-solid annotation fill | Obtain one Camtasia-saved non-solid preset and compare a decoded frame with the solid control. [#130](https://github.com/jbaruch/agentic-camtasia/pull/130) records that the tested alternate values saved but rendered as solid. |

## New custom CUBE intake

Inventory row 49 has a headless route. Select a CUBE by filename with
`luts.py set --lut-folder DIR` and pass the same directory to
`export.py --lut-folder DIR`. The foreman probe verified an inverted control
frame through CLExporter. [LUT evidence](../skills/camtasia-project/references/advanced-features.md#color-lut-filters)

## Caption sidecar delivery

The operator approved SRT and WebVTT sidecars for local MP4 delivery on
2026-12-13. [Caption sidecar export](../skills/camtasia-project/references/captions.md#export-explicit-closed-captions)
uses explicit saved cues. Transcript segmentation remains separate.

## Refactoring status (2026-12-13)

The UI-elimination refactoring of existing code and instructions is complete
for every operation with a verified non-UI route. Instructions no longer ask an
agent or the operator to click, drag or type in Camtasia. Native work uses
`native_lua.py` (Camtasia's Lua API), AppleScript document actions in
`native_lua.applescript` (`check`, `empty`, `discard-path`, `adopt`),
`native_roundtrip.py`, and headless `export.py` (CLExporter). Everything else is
JSON through the helpers. The [route inventory](ui-route-inventory.md) is the
record of each formerly UI-driven operation and its replacement.

The 2027.0.2 Lua surface has no Library, archive, template, caption importer,
media clear/replace, placeholder conversion or Group bounds API; the inventory
rows record the probes.

## Backlog triage (2026-12-15)

The 2026-12-13 ranking below is complete. The remaining items, ranked by
usefulness to someone making screen-recording tutorials, most useful first:

| Rank | Item | Tracking | Closing criterion |
| --- | --- | --- | --- |
| 1 | Recorded cursor events in fresh captures | Row 22 | Done. Camtasia renders the recorded cursor after `record.py` corrects the region metadata, verified on a 1920×1080 1x display. |
| 2 | Automatic caption fit and disabled wrapping | #5 | Done. In the 2027.0.2 export probe of a block dynamic caption, `resize-behavior` and `word-wrap` did not change rendering; captions fit through explicit width, font size and pagination. |
| 3 | Relocated Regular/Bold caption fonts | #12 | Done. On 2027.0.2 a relocated `--font-handoff` export of a Regular and a Bold caption matched the installed-face control pixel for pixel, and a font-absent control differed ([font resources](../skills/camtasia-project/references/font-resources.md#headless-export)). |
| 4 | Effects on further owners | #2 | Done. `skills/camtasia-project/scripts/motion_paths.py set-path` on a root linked screen-recording frame extension passed `skills/camtasia-project/scripts/native_roundtrip.py` with no mismatches after reopen, and on Camtasia Mac 2027.0.2 (build 2027.147, macOS 27.2.1, format 10.0) its effect and export matched a Lua-authored reference, with narration PCM unchanged; [record](../skills/camtasia-project/references/motion-path-linked-recordings.md#root-frame-extensions). |
| 5 | Quick Properties and themes | #6, #7 | Done. `apply-theme` now applies a theme color to a bound Callout outline; on 2027.0.2 an animated lower third's exported border matched a direct-stroke reference in all 60 frames. |
| 6 | Other caption rich-style and RTF forms | #5 | Done. `captions.py set-rtf-text` bolds one range of a closed caption's RTF (`{"start":0,"end":6,"bold":true}`); on Camtasia Mac 2027.0.2 (build 2027.147, macOS 27.2.1, format 10.0) only that word rendered bold after reopen and export, with the adjacent italic run, other cue and timing unchanged. The specimen had no word bindings. Per-word weight on a block dynamic caption is a residual (NO EFFECT): the byte-0 rich run styles every word; the smallest reopening probe is the [C/E pair](../skills/camtasia-project/references/captions.md#dynamic-caption-bold-and-italic). |
| 7 | Behaviors on further owners | #3 | Done. `behaviors.py set` lengthens Fade Out on a root linked screen-recording frame extension; on Camtasia Mac 2027.0.2 (build 2027.147, macOS 27.2.1, format 10.0) the two-second Out followed the expected ramp within 0.292 luma levels across the join after reopen. |
| 8 | Matte owners and intensity points | #8 | Done. `skills/camtasia-project/scripts/mattes.py set-media --mode alpha --intensity 1` on a Group-contained linked frame extension rendered the intended mask on every moving and held frame after reopen, on Camtasia Mac 2027.0.2 (build 2027.147, macOS 27.2.1, format 10.0); [record](../skills/camtasia-project/references/matte-recording-owners.md#frame-extensions-of-linked-recordings). |
| 9 | Annotation controls and non-solid fill | #4 | Closed: no concrete need. No 2027 non-solid annotation preset was obtained to verify against; reopen with a real project that needs one. |

The Library family (#14) is complete for the agreed path-based scope. Ranks 1–8
are done, and rank 9 is closed for lack of a concrete need.

## Backlog triage (2026-12-13, complete)

Ranked by usefulness to an agent producing a local MP4, most useful first.
Work proceeds in this order, one patch or minor release per item.

| Rank | Item | IDs | Why this rank | Next step |
| --- | --- | --- | --- | --- |
| 1 | Asset from a timeline selection | 50 | Reusing part of a project is common. | Done: `bundles.py asset --clip-id`. |
| 2 | Convert a clip to a placeholder and refill it | 42 | Turns any finished project into a reusable template. | Done: `media_replacement.py to-placeholder` and `replace`. |
| 3 | Group visible bounds | 32 | Explicit sizes already cover most layouts. | Done: `timeline.py fit-group`. |
| 4 | Repair prompts and recovery after a stall | 3, 14 | AutoSave cleanup (#153, #157) removes the common cause. | Done: `native_health.py` reports blocking dialogs; recovery is documented. |
| 5 | Matte owners and curves | #8 | Existing matte routes cover root and Group owners. | Operator ordered it implemented now on 2026-12-13; feasible owners and curves are in [#170](https://github.com/jbaruch/agentic-camtasia/pull/170). Silent moving, frozen and stitched recording owners passed on 2027.0.2 ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7709403517)). Done: linked recordings with audio passed matte and hold on 2027.0.2 from an operator recording, format 10.0 on macOS 27.2 ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7713524568), [format addendum](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7721881784), [#177](https://github.com/jbaruch/agentic-camtasia/pull/177)). |
| 6 | Template-free block transitions and media clear | 31 | Saved-specimen routes work. | Block transitions done: `set-display` sets None or any of 178 natively verified transition names ([sweep](https://github.com/jbaruch/agentic-camtasia/pull/181#issuecomment-7716313431)). Media clear done: `donor --callout cleared-media` with `media_replacement.py clear` ([record](https://github.com/jbaruch/agentic-camtasia/pull/179#issuecomment-7714758509)). |
| 7 | Caption file intake | 34 | Imported cues are a common hand-off format. | Done: `captions.py set-cues --cues`. |
| 8 | Library archives and installed Library management | 51, 52, 55–57 | Path-based assets cover agent reuse. | Done for 51, 52, 55 and 56, checked against Camtasia's own Library code ([native record](https://github.com/jbaruch/agentic-camtasia/pull/190#issuecomment-7722382591)). Row 57 closes: agents identify assets by path, and the operator dropped panel selection on 2026-12-14. |
| 9 | Template installation | 59 | Project creation from templates ships. | Done: install by folder copy and export by flat ZIP, checked against Camtasia's own `TemplateManager` ([native record](https://github.com/jbaruch/agentic-camtasia/pull/190#issuecomment-7722382591)). |
| 10 | Host setup: Lua permission, licensing, new recordings | 12, 13, 22 | Host actions that agents now handle without the UI. | Done. Lua permission by documented `defaults` writes, licensing through the [launch refresh](../skills/camtasia-project/references/native-verification.md#license-status), and fresh captures with rendered cursor events by `record.py` (capture route #191). |
| 11 | Transcription consent | 33 | Operator-only by policy. | Done: `captions` checks consent first and gives the operator's one-line command (#192). |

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
UI/helper and root/Group reopen output; in the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering. Outline placement and its explicit native Group-resize workflow
ship in 0.63.4. Underline/strikethrough editing and clearing ship in 0.64.0 with
independent style preservation and native root/Group reopen output.

| Status | Remaining gap | Contract and tracking |
| --- | --- | --- |
| Pending | Native linked-recording frame-extension parents, their separate unstitched holds and cross-join effect curves are verified through the existing helpers in 0.67.1. Root linked moving recording Motion Paths, explicit points and orientation/bypass/removal with preserved system audio ship in 0.68.0. Group-contained linked paths, including nested Groups and preserved ancestor clocks/bounds, ship in 0.69.0. Further effect-specific point/resource controls and other container forms remain. | [#2](https://github.com/jbaruch/agentic-camtasia/issues/2), [effects](../skills/camtasia-project/references/advanced-features.md), [cursor paths](../skills/camtasia-project/references/cursors.md). |
| Pending | Group-contained linked moving recording behaviors ship in 0.33.0 and selected native phase-style copying in 0.34.0; further behavior controls and linked owner forms remain. | [#3](https://github.com/jbaruch/agentic-camtasia/issues/3), [behaviors](../skills/camtasia-project/references/behaviors.md), [recording owners](../skills/camtasia-project/references/behavior-recordings.md). |
| Pending | Discrete timed annotation rich styles and effective-state clearing ship in 0.36.0. Native sizing/ligature switches ship in 0.37.0 and static region strength/color/inversion edits in 0.38.0. Standalone keystroke key/style/visibility edits with explicit geometry ship in 0.39.0. Group-contained keystroke edits and native Group sizing ship in 0.40.0. Standalone Sketch Motion drawing-time and stroke controls ship in 0.41.0. Group-contained and trimmed/speed-adjusted Sketch Motion controls ship in 0.42.0. Root and Group-contained text wrapping and outline placement, including retained timed rich states, ship in 0.43.0. Continuous text-outline intervals, coupled easing/removal and Group/trim/speed clocks ship in 0.44.0. Continuous remix fill/stroke intervals, combined text/shape outlines and Group/trim/speed clocks ship in 0.45.0. Group-contained discrete rich-style authoring and effective-state clearing ship in 0.46.0, including selected-child trim/speed clocks and retained continuous outlines. Remaining native shape/text controls still need completion. | [#4](https://github.com/jbaruch/agentic-camtasia/issues/4), [annotation ranges](../skills/camtasia-project/references/annotation-rich-ranges.md), [region controls](../skills/camtasia-project/references/advanced-features.md#static-region-controls), [Group keystrokes](../skills/camtasia-project/references/advanced-features.md#group-contained-keystroke-edits), [text editing](../skills/camtasia-project/references/annotation-text-edits.md). |
| Pending | Global closed-caption styling ships in 0.47.0 and text-only native RTF edits in 0.48.0. Group closed clocks ship in 0.49.0; Group source-word mapping/retiming and parent-clock display bounds ship in 0.50.0. Ordinary-AV stitched parent cues, separate source-word/display clocks and parent retiming ship in 0.51.0. Audio-only stitched clocks, parent cue edits and subframe audio cuts ship in 0.52.0. Root/Group moving recording captions ship in 0.53.0 and same-source moving-recording stitched captions in 0.54.0. Moving/held recording stitch clocks and separate caption layers over silent holds ship in 0.55.0. Mixed/multiple-source caption composition ships in 0.56.0 through native Groups with independent child/source clocks. Nonzero audio-file sample offsets ship in 0.57.0 with separate physical audio and nominal caption clocks. Explicit native Group sequencing for CSML-only caption scenes ships in 0.58.0. Block and active-word backgrounds ship in 0.59.0 with native root/Group preservation and rendering; active-word stroke color and glow ship in 0.60.0 with native UI/helper and root/Group comparisons. Native-template block-transition selection and reversal ship in 0.61.0. Character spacing and positive native ligature shaping ship in 0.63.0; line spacing through the existing annotation route ships in 0.63.1, and alignment with font-dependent vertical placement in 0.63.2. Box reflow, word pagination and explicit font fitting ship in 0.63.3; outline placement with explicit native Group sizing ships in 0.63.4. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; explicit width and font size with pagination is the supported route. Underline/strikethrough editing and clearing ship in 0.64.0 with native root/Group output. Bold/italic edits and Regular reset ship in 0.65.0 with native root/Group output. Other rich-style/RTF forms and remaining dynamic display controls still need completion. | [#5](https://github.com/jbaruch/agentic-camtasia/issues/5), [captions](../skills/camtasia-project/references/captions.md). |
| Pending | Additional themed/animated Quick Property controls and theme/resource combinations. | [#6](https://github.com/jbaruch/agentic-camtasia/issues/6), [#7](https://github.com/jbaruch/agentic-camtasia/issues/7), [Quick Properties](../skills/camtasia-project/references/quick-properties.md), [theme duplication](../skills/camtasia-project/references/theme-duplication.md). |
| Pending | Group-contained linked moving recording mattes ship in 0.32.0; native linked-recording stitched parents and unstitched silent holds ship in 0.35.0, including the trimmed-frame picture limitation. Further container forms and any working native point-intensity representation remain. | [#8](https://github.com/jbaruch/agentic-camtasia/issues/8), [recording mattes](../skills/camtasia-project/references/matte-recording-owners.md), [composition](../skills/camtasia-project/references/matte-composition.md). |
| Out of scope | Linked/placeholder hotspot owners and additional scene/marker clocks. Needs Smart Player to verify; excluded from 1.0 on 2026-12-12. Existing hotspot JSON authoring stays shipped; player behavior is unverifiable. | [#9](https://github.com/jbaruch/agentic-camtasia/issues/9), [hotspot owners](../skills/camtasia-project/references/hotspot-recording-owners.md). |
| Deferred | Linked/audio/placeholder quiz owners, additional scene clocks and feedback destinations. Operator deferred quizzes on 2026-11-07; skip this work for 1.0. | [#10](https://github.com/jbaruch/agentic-camtasia/issues/10), [quiz owners](../skills/camtasia-project/references/quiz-recording-owners.md). |
| Deferred | Remaining quiz-specific SCORM edition resume and interrupted/rejected-save/restart/cancel paths. Skip with the operator's quiz deferral. | [#11](https://github.com/jbaruch/agentic-camtasia/issues/11), [SCORM runtime](../skills/camtasia-project/references/advanced-features.md#suspending-and-resuming-a-quiz-session). |
| Pending | Staged source-bundle packing with explicit selection, independent media copies, companion preservation and native relocation ships in 0.66.0. Physical font inventory and explicitly licensed whole-file handoffs ship in 0.67.0; relocated Regular/Bold caption export through `--font-handoff` matches installed faces on 2027.0.2. Editor-side font activation/recovery, mixed weights inside one caption display, complete font closure, internal/installation resources and other transport guarantees remain pending. | [#12](https://github.com/jbaruch/agentic-camtasia/issues/12), [media](../skills/camtasia-project/references/media.md), [Lottie](../skills/camtasia-project/references/lottie.md), [SVG](../skills/camtasia-project/references/svg-images.md). |
| Out of scope | Rev/Zoom/cloud integrations, excluded on 2026-12-12. The local-MP4 Rev import, populated Effects tab and saved-project rerender verified on 2026.2.5 in 0.62.0 stay as historical evidence. | [#13](https://github.com/jbaruch/agentic-camtasia/issues/13), [integrations](../skills/camtasia-project/references/advanced-features.md#companion-apps-and-connected-imports). |
| Deferred | Audiate and Snagit companion handoffs. Operator deferred both on 2026-11-07; skip this work for 1.0. | [#13](https://github.com/jbaruch/agentic-camtasia/issues/13), [integrations](../skills/camtasia-project/references/advanced-features.md#companion-apps-and-connected-imports). |
| Done | Installed Library create, rename, copy, move, single-asset delete and archive intake are on-disk operations; Camtasia writes metadata for newly installed agent-built assets at launch. Archive import, drag outcomes and whole-Library removal were checked against Camtasia's own Library code. Panel selection is not an agent input (operator decision 2026-12-14). | [#14](https://github.com/jbaruch/agentic-camtasia/issues/14), [Library](../skills/camtasia-project/references/library.md). |

## Caption completion tasks

The caption family remains pending. Its next concrete operations are:

- Outline
  placement ships in 0.63.4 with native output, thick-stroke legibility limits and
  an explicit native Group resize that restores its clipped background.
  Box-driven reflow, word pagination and explicit font fitting through
  the existing annotation/display routes ship in 0.63.3 with native UI/helper and
  root/Group reopen parity. In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; explicit width and font size with pagination is the supported route.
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
