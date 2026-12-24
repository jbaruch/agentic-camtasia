# Feature-complete 1.0

The operator's 2026-11-06 instruction makes 1.0.0 the final, feature-complete
release. On 2026-12-24 the operator fixed that scope as the ranked backlog below
([capability completion](#capability-completion)); other variants are on request.
Continue a patch/minor release after each feature. The completion audit below
passed on 2026-12-24 at `6b9d51e`. Its two advisories were fixed in #216, and
1.0.0 was released after that.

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
records 51 routes, 5 residuals with non-UI probes, and 4 out-of-scope entries.
Those probes fall outside the final ranked feature scope.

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
| 1 | Recorded cursor events in fresh captures | Row 22 | Done. Camtasia renders the recorded cursor after `record.py` corrects the region metadata, verified on a 1920×1080 1x display, macOS 27.2.1 (26B131), format 10.0. [Inside/outside cursor comparison](https://github.com/jbaruch/agentic-camtasia/pull/196#issuecomment-7726448364) |
| 2 | Automatic caption fit and disabled wrapping | #5 | Done. In the 2027.0.2 export probe of a block dynamic caption on macOS 27.2.1 (26B131), format 10.0, `resize-behavior` and `word-wrap` did not change rendering; captions fit through explicit width, font size and pagination. |
| 3 | Relocated Regular/Bold caption fonts | #12 | Done. On 2027.0.2, macOS 27.2.1 (26B131), format 10.0, a relocated `--font-handoff` export of a Regular and a Bold caption matched the installed-face control pixel for pixel, and a font-absent control differed ([font resources](../skills/camtasia-project/references/font-resources.md#headless-export)). |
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
| 5 | Matte owners and curves | #8 | Existing matte routes cover root and Group owners. | Operator ordered it implemented now on 2026-12-13; the matte owner and curve comparison ran on macOS 27.2.1, format 10.0 ([native record](https://github.com/jbaruch/agentic-camtasia/pull/170#issuecomment-7689238170)). Silent moving, frozen and stitched recording owners passed on 2027.0.2, format 10.0 ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7709403517)). Done: linked recordings with audio passed matte and hold on 2027.0.2 from an operator recording, format 10.0 on macOS 27.2 ([record](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7713524568), [format addendum](https://github.com/jbaruch/agentic-camtasia/issues/8#issuecomment-7721881784), [#177](https://github.com/jbaruch/agentic-camtasia/pull/177)). |
| 6 | Template-free block transitions and media clear | 31 | Saved-specimen routes work. | Block transitions done: `set-display` sets None or any of 178 natively verified transition names ([sweep](https://github.com/jbaruch/agentic-camtasia/pull/181#issuecomment-7716313431)). Media clear done: `donor --callout cleared-media` with `media_replacement.py clear` ([record, macOS 27.2](https://github.com/jbaruch/agentic-camtasia/pull/179#issuecomment-7714758509)). |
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

## Capability completion

On 2026-12-24 the operator made the 2026-12-15 backlog above the final 1.0
feature scope. Ranks 1–8 are done. Rank 9 is closed for lack of a concrete need.
Library work (#14) is complete for path-based use. Quizzes, SCORM quiz sessions,
Audiate and Snagit stay deferred, and hotspot player behavior and Rev/Zoom stay
out of scope.

Further controls, owners, caption representations and resource combinations
are on request. Keep documented native limitations and their smallest probes in
the feature references.

## Completion audit

- Audit the ranked cases above against their closing criteria.
- Reuse Camtasia Mac 2027 evidence. Verify each new representation or operation
  on the target 2027 build without repeating completed setting matrices.
- Retain deterministic coverage for shipped code and native save/reopen plus
  rendering or resource-closure checks appropriate to each operation.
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
