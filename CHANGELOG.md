# Changelog

## 1.0.0 — 2026-12-24

- docs(plan): make the ranked backlog the 1.0 scope (#210)
- build(deps): Bump actions/setup-python from 5.6.0 to 7.1.0 (#18)
- build(deps): Bump astral-sh/setup-uv from d0d8abe699bfb85fec6de9f7adb5ae17292296ff to d0cc045d04ccac9d8b7881df0226f9e82c39688e (#19)
- build(deps): Bump actions/checkout from 4.4.0 to 7.0.1 (#20)
- fix(record): refuse recorders from unsupported Camtasia builds (#211)
- test: cover ranked closing owners and native frame and inventory output (#212)
- docs: correct routes and evidence flagged by the 1.0 audit (#213)
- build(deps): bump fonttools to 4.69.1 (#214)
- ci: bump setup-uv to v10.4.2 (#215)
- docs: fix a stale captions anchor and the theme coverage row (#216)

## 0.96.0 — 2026-12-23

- docs(captions): close automatic fit and no-wrap on 2027 evidence (#198)
- docs(fonts): record relocated Regular/Bold caption export on 2027 (#199)
- feat(themes): apply theme colors to bound callout outlines (#200)
- feat(behaviors): lengthen Fade on recordings that hold their last frame (#201)
- fix(captions): apply rich font settings to 2027 block captions (#202)
- feat(captions): bold a range of closed-caption text (#203)
- chore(rules): refresh generated coding-policy rules (#204)
- docs(plan): close matte and annotation backlog ranks (#205)
- fix(native): skip static position readback on Motion Path owners (#206)
- docs(plan): close the Motion Path backlog rank (#208)

## 0.95.0 — 2026-12-15

- docs(plan): rank the remaining backlog and close the Library family (#195)
- fix(record): render the recorded cursor in captures (#196)

## 0.94.0 — 2026-12-15

- docs(plan): mark linked audio recordings verified (#189)
- docs(library): close archive, drag and template rows natively (#190)
- feat(record): record a screen region without the UI (#191)
- feat(captions): stop early when transcription consent is missing (#192)
- docs(inventory): close licensing, consent and selection rows (#193)

## 0.93.0 — 2026-12-14

- docs(library): manage installed Libraries on disk (#187)

## 0.92.0 — 2026-12-14

- feat(native): apply SmartFocus without the UI (#185)

## 0.91.0 — 2026-12-14

- docs(native): record verified Lua permission bootstrap (#183)

## 0.90.0 — 2026-12-14

- feat(captions): set any native block-transition name (#181)

## 0.89.0 — 2026-12-14

- feat(media): clear bound media without a saved template (#179)

## 0.88.0 — 2026-12-14

- feat(native): hold linked screen recordings (#177)
- feat(native): retire owned AutoSave snapshots after every native edit (#176)

## 0.87.0 — 2026-12-14

- feat(native): accept silent screen recordings in import, hold and stitch (#174)

## 0.86.0 — 2026-12-14

- feat(captions): set block transition names directly (#172)

## 0.85.0 — 2026-12-14

- docs(scope): record residual decisions and recorder probe (#169)
- feat(mattes): extend matte owners and curves (#170)

## 0.84.0 — 2026-12-14

- feat(captions): import cues from SRT or WebVTT (#167)

## 0.83.0 — 2026-12-14

- docs(plan): record Lua probes, refactoring status and backlog triage (#160)
- feat(bundles): build an asset from selected clips (#161)
- feat(media): convert a clip to a placeholder (#162)
- feat(groups): size a Group to canvas or visible bounds (#163)
- fix(native-lua): group native still images (#164)
- feat(native): report blocking Camtasia dialogs (#165)

## 0.82.0 — 2026-12-14

### Added

- `bundles.py asset` builds an editable Library asset from a closed project
  and copies its local media. Assets from an in-project selection remain a
  residual (#154).
- `bundles.py template` stages an installed template or `.camtemplate`, and
  `native_lua.applescript adopt` saves that staged copy as an editable
  Camtasia Mac 2027.0.2 project. The operator-approved Project Safety
  exception covers only staged copies (#156).

### Fixed

- AutoSave cleanup also accepts snapshot sources written relative to the saved
  document, so a repeated `library-insert` no longer leaves its own snapshot
  (#157).
- The 2027.0.2 schema profile accepts the `sourceEffect` that Camtasia saves on
  image clips (#158).

## 0.81.0 — 2026-12-13

### Added

- `export.py --lut-folder` and `luts.py set --lut-folder` render a custom CUBE
  from a folder through CLExporter. Export refuses an unresolved LUT source
  (#147).
- `timeline.py sync` measures a clip's audio offset against a reference clip
  and stages the aligned start (#149).
- `native_lua.py stitch`, `group` and `import` join adjacent same-source clips,
  group existing clips and place fresh SVG or Lottie media through Camtasia's
  Lua API (#150).
- `timeline.py ungroup` and `unstitch` lift a neutral Group's or stitch's
  children onto root lanes and refuse state they cannot preserve (#148).
- `native_lua.applescript discard-path` closes one owned document by path,
  leaving other documents open (#151).

### Changed

- `native_lua.py hold` accepts stretched clips. Unstretched, stretched and
  linked A/V holds have native 2027.0.2 evidence (#152).

### Fixed

- AutoSave cleanup after `import` and `library-insert` matches snapshot sources
  by resolved path. It previously kept the editor's own snapshot, which stalled
  the next open (#153).

## 0.80.0 — 2026-12-13

### Added

- `cursor_paths.py set-path` edits a cursor path that `native_lua.py construct
  --effect CursorPath` adds to a root video. Agents can direct attention in
  ordinary video without a UI-created path (#139).
- `behaviors.py copy-phase` and `set` support behaviors on a linked A/V stitch's
  parent on its virtual clock, leaving children and audio unchanged (#143).
- `quick_properties.py apply-theme` applies a `.tsctheme` file's colors and
  fonts to a Group's mapped Quick Properties and records `AppliedThemeId`.
  Camtasia does not re-resolve themes on load. Logo mappings stay a residual
  (#141).
- `docs/ui-route-inventory.md` re-verifies all 60 formerly UI-driven
  operations: 31 non-UI routes, 25 named residuals with probes, 4 out of
  scope (#145).

### Changed

- Matte intensity point frames, including at time zero, are refused on
  2027.0.2, matching a native parse rejection. Roundtrip readback counts
  `MediaMatte` intensity curves the way Camtasia does (#142).
- The captions reference records 2027.0.2 box-reflow evidence for the existing
  `def.width` route (#144).

## 0.79.0 — 2026-12-13

### Added

- `native_lua.py audio-split --mode separate|remove` separates a linked clip's
  audio onto its own lane with identical timing, or removes it, verifying the
  selected entry was the one changed (#133).
- `native_lua.py place --kind placeholder|group` places a placeholder or an
  empty Group on a lane. A placeholder must match the native shape (canvas
  size, empty ident, no source). Unreplaced placeholders render as Camtasia's
  "Drag and drop media" card in exports (#135).
- `native_lua.py hold` holds a top-level video frame for a set time on a higher
  lane without rippling or interrupting the audio (#136).
- The Library reference documents moving an owned asset to its parent or root
  by path, with collision handling and verification (#134).

### Fixed

- Native edit commands validate the project before building their Lua, so
  malformed input yields a JSON refusal instead of a traceback (#137).

## 0.78.0 — 2026-12-13

### Added

- `native_lua.py donor` creates a scratch project carrying a native-default
  effect, behavior, transition or callout for the JSON helpers'
  `--template-project`, without touching the target. Failed sessions close only
  the verified scratch document (#126).
- `captions.py sidecar` writes SRT or WebVTT files from explicit closed-caption
  cues on the same clock and range as `export.py`'s local MP4 (#128).
- `native_lua.py library-insert` inserts a staged Library `.assetproj` by path as
  a Group, stages the asset's relative media into the target bundle, and removes
  only the Camtasia AutoSave snapshot its own session created, under the
  operator's recorded authorization (#129).

### Changed

- The dynamic-caption workflow (block and scrolling) is verified headlessly on
  Mac 2027.0.2. Hosts need the operator's one-time transcription consent (#127).
- AGENTS.md records the 2026-12-13 scope decisions. Non-solid callout fill
  styles are a named residual (#130).

## 0.77.0 — 2026-12-13

### Added

- `native_lua.py ripple` removes a frame-aligned range from one track or the
  whole scene-0 timeline and shifts later media; `--stitch` joins same-source
  survivors into `StitchedMedia`. Audio-only scopes accept whole-tick cuts (#119).
- `native_lua.py audio-range` silences, sets or restores audio volume over a
  range on one track with a required positive ramp placed outside the range.
  It reports the saved volume keyframes (#121).
- `bundles.py stage` embeds PNGs referenced by absolute paths or local `file:`
  URIs inside SVG sources, bound to the reviewed hashes via
  `--expected-svg-sha256`. `export.py` refuses to render when such a PNG is
  missing (#123).

### Changed

- `project.py apply` and `native_roundtrip.py` refuse projects not saved by
  Camtasia Mac 2027.0.2 (format 10.0) before any backup or replacement.
  Read-only `inspect`, `validate` and `diff` still accept older projects with
  structural checks only. Format-9-only validators were removed (#120).
- Shared test fixtures now target 2027.0.2, and the 2026 upgrade suite is
  retired (#117).
- Caption and effect helpers no longer carry pre-2027 build branches; write
  admission now guarantees the supported format (#125).
- Skill references no longer contain UI procedures or obsolete compatibility,
  conversion, Smart Player and SCORM guidance. Remaining UI-only operations
  are named residuals with their smallest non-UI probes (#122).

## 0.76.0 — 2026-12-13

### Added

- `native_lua.py` adds `split`, `trim` and `stretch` for scene-0 top-level
  clips. Split lands on a whole project frame; trim and stretch report Lua
  timing and compare the saved candidate ID-insensitively (#115).
- `native_roundtrip.py` reads back the loaded clips (lane, start, duration,
  geometry, effect and animation counts) and fails on a mismatch. `--schema`
  also audits the saved candidate against the exact-build profile (#114).
- `export.py --font-handoff` renders with a verified font handoff's staged
  folders after checking font bytes and the project hash (#116).

## 0.75.0 — 2026-12-12

### Added

- Pass `--font-folder` once per staged font directory to `export.py` to render
  with those fonts without installing them (#111).
- Use `project.py diff --ignore-ids` to compare top-level clips when Camtasia
  renumbers IDs and moves external media into the project bundle (#112).

### Changed

- Consecutive native commands now proceed when Camtasia keeps regular media
  files open under the bundle’s `media/` directory after closing a document (#113).

- Headless export now rejects missing referenced media and missing or dangling
  timeline source IDs before rendering. Missing files for unused sources no
  longer block export (#111).

- Support only Camtasia Mac 2027.0.2 and drop UI clicking. Native Lua and
  roundtrip commands require a single matching editor (build 2027.147) and
  a Mac project saved by 2027.0.2 in format 10.0. Refusals protect open
  documents and direct recovery to the retained roundtrip backup.
- Limit delivery to local export: headless MP4 through `export.py`. Smart
  Player, web-page export, SCORM/LMS packaging and player checks are out of
  scope; other formats come from the local MP4 with local ffmpeg. Transparent
  WebM is out of scope because an MP4 carries no alpha channel.
- Exclude format conversion, native per-format export variants and Rev/Zoom/cloud
  integrations from 1.0. Hotspot remaining work (#9) also leaves the gate because
  it needs Smart Player to verify; existing hotspot JSON authoring stays shipped.

## 0.74.0 — 2026-12-11

### Added

- `native_lua.py` drives Camtasia Mac 2027's in-app Lua API through its bundled
  CamtasiaMCP server, on the running editor with agentic workflows enabled.
  - `construct` adds any effect, behavior or transition by its native name, with
    Camtasia's defaults, to a Camtasia-saved candidate. No template project is
    needed.
  - `captions` adds a native dynamic-caption display for a clip's transcription.
  - `readback` compares Camtasia's loaded view of every top-level clip (timing,
    translation, scale, crop, effect and animation counts) with the JSON.
  - `inventory` lists the build's effects with parameter limits and defaults,
    plus its behaviors, transitions by category, canned animations and caption
    styles.
  - `frame` renders one composited PNG.
- A Glow effect, a Fade transition, scale and fade behaviors and a block
  dynamic caption were each constructed on a Mac 2027.0.2 project. Each passed
  readback and rendered through `export.py`. A frame matched the exported video.
- The [native Lua reference](skills/camtasia-project/references/native-lua.md)
  records how to enable the API, its sandbox and object model, and observed
  behavior.

## 0.73.1 — 2026-12-10

### Fixed

- `timeline.py add-source` stores a fractional video frame rate as an exact
  rational string (`"30000/1001"`) instead of a float. Camtasia Mac 2027.0.2's
  exporter aborted while reading a 29.97 fps source written as
  `29.97002997002997`; the rational string loads and renders.

## 0.73.0 — 2026-12-10

### Added

- `captions.py set-transcription` stores externally recognized words on an
  audio source as native zero-duration transcription points, so dynamic captions
  can use a stronger recognizer than the bundled tiny Whisper model. Words need
  strictly increasing whole-tick onsets inside the stream; existing
  transcription is replaced only with `replace: true`. Whisper words on a Mac
  2027.0.2 project rendered at their onsets and survived native save/reopen.

## 0.72.0 — 2026-12-10

### Added

- `timeline.py` authors timelines: `add-source` describes AV, audio-only and
  PNG/JPEG files through ffprobe in native shape (AV streams share the audio
  sample rate as editRate); `copy-source` reuses a source and its transcription
  from another project with a rebased path; `place` sets canvas/loudness and adds
  VMFile, AMFile and IMFile clips with rational timing, crop, scale and position,
  appending lanes as needed and refusing overlaps or out-of-range media.
- A Mac 2027.0.2 project authored only through these commands validates,
  renders through `export.py` and round-trips natively; the native save changes
  only measured loudness/peak, IDs, the duration label and thumbnail. Rendered
  probes record scale, translation and crop units in the format map.

## 0.71.0 — 2026-12-10

### Added

- `export.py` renders a saved format-10 project to MP4 through the verified
  app's bundled `CLExporter`, without the editor window. Canvas or explicit
  output size, rational start/duration in project ticks and a timeout are
  supported; the project's own loudness target applies. Output paths must be
  new; a partial sibling is published only after exit code 0 or 3, the
  production summary and a nonempty file. Stand-in exporter tests cover
  settings, arguments, refusals, timeouts and cleanup. Native 2027.0.2 runs
  render full, ranged and resized MP4s.

## 0.70.0 — 2026-12-10

### Added

- Mac 2027.0.2 (build 2027.147, format 10) joins the ordinary format-10 gates,
  the native save/reopen adapter, LUT/transition resource discovery and a
  `mac-2027.0.2` schema profile reusing the 2026.2.5 corrections. The
  2026.2.5-only caption kerning, decoration and font-style edits admit 2027.0.2
  on the operator's single-build instruction; deferred quiz helpers do not.
- A helper-authored vertical project with AV, PNG, transcription and
  dynamic-caption content opens, saves and reopens natively; first-save
  normalizations and the stable second save are recorded in the version guide.
  The installed app's 148 transitions and 32 LUTs read successfully, and a
  rendered export keeps the layout, word timing and −14 LUFS target.

## 0.69.1 — 2026-12-10

### Fixed

- The native health preflight no longer refuses every operation on macOS 27,
  whose `launchctl` status reports `last exit reason` instead of
  `last exit code`. A missing exit field, a zero code, or a pressured
  `OS_REASON_JETSAM` idle exit on a service that declares
  `supports pressured exit` counts as healthy; other reasons still refuse.
  The report includes the observed exit reason and service properties.

## 0.69.0 — 2026-11-08

### Added

- Group-contained linked moving recordings now support Motion Path construction,
  explicit points, Auto Orient, bypass and removal, including nested Groups.
  Child source clocks remain independent of parent placement; Group bounds,
  geometry, bindings, recorded audio and cursor payloads survive. The helper
  preserves existing clipping; Group creation and sizing remain explicit native
  operations. Other containing forms retain separate contracts.
- Ten complete native/helper comparisons and two fresh-process 176-second
  exports verify the workflow on Mac 2026.2.5. All 5,280 decoded frames and complete
  PCM streams match between exports. Sixty inspected frames, 60 paired samples,
  176 audio-channel windows and nineteen schema audits retain the expected
  movement, orientation, restored bare states and recorded-audio interval.
- Five regressions cover single/nested construction, selector aliases, lifecycle
  preservation, exact child point clocks, guarded refusals and exclusive CLI
  staging. First native save changes only 154 clip IDs; independent reopen/save
  is byte-identical. Actual stdlib CLI candidates match the rendered payloads
  and repeat as no-ops.

## 0.68.0 — 2026-11-08

### Added

- Root linked moving recordings now support Motion Path construction, explicit
  point editing, Auto Orient, bypass and removal. Matching wrapper/video effects
  retain stable tokens and source-position clocks while recorded audio, cursor
  data, geometry and sources survive. The shared recording-owner guard rejects
  unfamiliar containers, missing audio bindings and conflicting visual clocks.
- Native Mac 2026.2.5 controls verify eight lifecycle operations, including
  orientation changes while bypassed. Two fresh-process 144-second exports match
  all 4,320 decoded frames and complete PCM streams. Sixty inspected frames,
  48 paired samples, 144 audio-channel windows and thirteen schema audits cover
  this workflow. Native reopen/save is byte-identical after the first save.
- Six regressions cover native construction, selector aliases, typed rotation
  coupling, audio token allocation, owner/mirror refusals and exclusive CLI
  staging. Other linked owner/container forms and remaining effect-specific
  point/resource controls remain pending for feature-complete 1.0.

## 0.67.1 — 2026-11-08

### Added

- Verified the existing effect helpers on native linked-recording frame extensions
  in Mac 2026.2.5: one direct stitched-parent effect, full/half intensity, bypass,
  removal and separate unstitched held-owner construction. Native and helper
  payloads retain moving audio, virtual holds, negative cursor times and reset
  history; no linked frozen wrapper or recording constructor is inferred.
- A native Spring intensity interval crosses the moving/held join with matching
  helper authoring and complete timed-template copying. Clearing retains the
  visual interval; native reopen regenerates a constant curve without extending
  recorded audio. Two fresh-process 128-second exports match all 3840 frames and
  complete PCM streams. Sixty-two inspected frames, 56 paired samples, 128 audio
  windows and thirteen exact-build schema audits verify the scoped workflow.
- Nine regressions protect parent ownership, child/audio/cursor preservation,
  source-position versus held-local clocks, timed-template requirements, clearing,
  independent geometry and exclusive CLI staging. Effects and recording curves
  reject a hidden held child within a stitch; select its parent or a standalone
  unstitched hold. Further effect-specific
  point/resource controls and other container forms remain pending for 1.0.

## 0.67.0 — 2026-11-08

### Added

- Explicit physical font inspection and separate licensed handoffs. The optional
  FontTools parser inventories real face names, styles, weights, embedding flags,
  collections and variable instances. Closed-project staging copies selected
  complete files and copyright/license notices with independent bytes and a
  versioned manifest; verification rechecks the complete tree and physical identities.
  No font is installed, activated, modified or subsetted.
- A real Regular/Bold Averia Libre handoff retains both original fonts and OFL
  notice, repeats as a no-op and verifies after relocation with original paths
  unavailable. Native 2026.2.5 renders the font-absent control while preserving
  its requested font names, demonstrating that a saved declaration does not
  prove effective font resolution. Font-present activation/recovery comparisons
  and complete render-resource closure remain pending for 1.0.
- Seventeen regression tests cover physical/variable/collection metadata, explicit
  rights and face selections, stable hashes, independent copies, output aliases,
  failure cleanup, manifest tampering, duplicate versions and optional parser
  handling. The optional parser is pinned and Python dependency renewal is
  scheduled through Dependabot alongside the existing action updates.

## 0.66.0 — 2026-11-08

### Added

- A source-bundle helper inspects link/content identity and stages a complete
  closed `.cmproj` with explicitly selected local source files. External paths
  become relative, basename collisions stay isolated by source ID, companion
  bytes/modes and empty directories survive, and file copies break hard links.
  Stale inputs, active ownership, aliases, differing occupied outputs, bundle
  symlinks/special files and physical fonts/application resources refuse.
- Native relocation on Mac 2026.2.5 verifies a moving recording/microphone plus
  WAV caption composition. A fresh editor resolves both regular copied sources
  inside the relocated bundle while earlier disposable paths are absent. Three
  exports match all 720 frames and complete audio; save/reopen, companion hashes
  and two exact-build schema audits pass. Seventeen regression tests cover copies,
  preservation, explicit selection, races/failures, links, no-ops and CLI use.
- Native saving of the externally symlinked TREC control refuses without changing
  its project; the independent regular-file bundle saves and renders. Font,
  installation/internal resources and other transport closure remain pending
  for feature-complete 1.0.

## 0.65.0 — 2026-11-08

### Added

- Dynamic-caption `set-display` supports independent bold/italic fields and
  Regular reset on Mac 2026.2.5. Native integer weight 400/700 and italic 0/2
  retain the font family, unrelated partial styles, reset RTF, source words,
  clocks and ancestor geometry. Missing, partial or unfamiliar targets refuse.
- Thirteen native exports verify 1,560 active-word frames and nine matching
  complete RGB/PCM pairs across native UI/helper styles, Regular reset and
  root/Group save/reopen paths. All audio matches; five exact-build schema
  audits pass. Six regression tests cover style independence, reset, UTF-8
  ranges, preservation, version limits, atomic refusals and CLI staging.
- One confirmed unresponsive cold open recovered with the owned input unchanged.
  Initializing a disposable empty project in the new editor preceded a successful
  open; the guide records this single result without claiming a permanent fix.
  Remaining rich-style/RTF tasks, automatic fitting and disabling wrapping stay
  pending for feature-complete 1.0.

## 0.64.0 — 2026-11-07

### Added

- Dynamic-caption `set-display` supports existing underline/strikethrough flags
  on Mac 2026.2.5, using native integer 0/1 codes. Enabling an observed inactive
  prefix expands only the requested style to full-placeholder coverage. Clearing
  retains native full ranges; unrelated partial styles, reset RTF, source words,
  clocks and ancestor geometry survive. Ambiguous or unfamiliar targets refuse.
- Thirteen native exports verify 1,560 active-word frames and nine identical
  complete RGB/PCM pairs across independent/combined styles, clearing, native
  UI/helper parity and root/Group save/reopen paths. All audio matches; five
  exact-build schema audits pass. Six regression tests cover preservation,
  normalization, no-ops, UTF-8 coverage, atomic refusals and CLI staging.
- One confirmed unresponsive cold open recovered with the owned input unchanged;
  the guide records its preview/font-layout wait without inferring a cause or
  permanent fix. Remaining rich-style/RTF tasks, automatic fitting and disabling
  wrapping remain pending for feature-complete 1.0.

## 0.63.4 — 2026-11-07

### Added

- Verified dynamic-caption center/inside/outside outline placement through the
  existing annotation route on Mac 2026.2.5. Measured glyph bounds distinguish
  placement; thick center/inside strokes can consume fill, while a thinner inside
  control retains it. Outline changes can also alter wrapping and word pagination.
- Verified the explicit native Group-resize workflow after an outside outline
  clips a rounded caption background. Resize Group → To Visible Size expands
  600×160 to 616×176 and restores root-equivalent output without changing child
  content, translation, source words or clocks. Helpers preserve independent
  parent bounds and owner reset RTF.
- Fourteen native exports verify 1,680 active-word frames, eight identical complete
  RGB/PCM pairs and unchanged audio across all outputs. Five exact-build schema
  audits pass. Root/Group regressions cover placement, weight, restoration and
  independent highlight/reset/style preservation. Automatic fitting, disabling
  wrapping and remaining rich-style/RTF tasks stay pending for 1.0.

## 0.63.3 — 2026-11-07

### Added

- Verified dynamic-caption box reflow, word pagination and explicit font fitting
  through the existing annotation/display routes on Mac 2026.2.5. Native width
  and height control one-line pages versus simultaneous wrapped lines; an
  explicit size reduction fits previously clipped glyphs. Root/Group edits retain
  partial styles, reset data, source words, clocks and independent parent bounds.
- Fifteen native exports cover 1,800 decoded frames, ten identical complete
  RGB/PCM pairs and 1,560 highlight frames across thirteen unclipped outputs.
  All audio matches; four exact-build schema audits pass. The guide records
  native save metadata changes and two recovered text-layout hangs without
  inferring a general cause or geometry restriction.
- Native auto-fit on/off and a no-wrap flag leave output unchanged in the measured
  block-caption controls. Automatic fitting, disabling wrapping, outline placement
  and remaining rich-style/RTF operations stay pending for feature-complete 1.0.

## 0.63.2 — 2026-11-07

### Added

- Verified dynamic-caption alignment through the existing annotation definition
  route on Mac 2026.2.5. Horizontal choices visibly move text; top→bottom shifts
  the measured glyph bounds by 2 pixels with Bebas and 28 with Hoefler Text in
  the exercised specimen. The guide records this font-dependent vertical behavior
  without promising alignment against the full background box's edges.
- Fourteen native exports verify 1,680 highlight frames and six complete decoded
  RGB/PCM pairs across UI/helper parity and root/Group center reset/reopen paths.
  All audio matches. Helper edits retain partial rich ranges and owner reset RTF;
  regression fixtures now place reset metadata on its observed native owner.
  Other caption layout, rich-style and RTF completion tasks remain pending.

## 0.63.1 — 2026-11-07

### Added

- Verified dynamic-caption line spacing through the existing annotation definition
  route on Mac 2026.2.5. Native V Spacing 0→1.5 visibly increases the gap between
  wrapped lines; helper edits preserve styles, source words, clocks and reset data.
- Eight native exports verify 960 highlight frames and six complete decoded
  RGB/PCM pairs across UI/helper parity, root/Group reopen and zero reset paths.
  All audio matches; four exact-build schema audits pass. Existing regression
  tests now cover line spacing, retained static descriptors and atomic refusals.
  Alignment, wrapping, sizing, outline placement and remaining RTF work stay pending.

## 0.63.0 — 2026-11-07

### Added

- Dynamic-caption `set-display` accepts existing full-placeholder `rich.kerning`
  on Mac 2026.2.5. Native signed spacing units, partial unrelated rich ranges,
  source words and clocks survive; ambiguous or animated target properties refuse.
- Eleven native movies verify 1,320 highlight frames and eight identical complete
  decoded video/audio pairs across UI/helper parity and root/Group reopen paths.
  Hoefler Text controls demonstrate joined ligature glyphs through the existing
  annotation route; spacing 0→0.1 spreads letters and changes line breaks.
  Every audio stream matches. Remaining layout and RTF completion work stays pending.

## 0.62.0 — 2026-11-07

### Added

- Mac 2026.2.5 (2026.136) format-10 support, with a separate exact-build schema
  profile and native `Border` correction found through local MP4 Rev import.
  Project helpers retain earlier-build support and same-build template copying;
  resource lookup and the native adapter check the actual app version/build pair.
  Deferred quiz work stays on its existing contract.
- Upgrade verification covers nine native movies, five identical complete decoded
  video/audio pairs, 120 fitted-caption highlight frames and sample-identical
  reopened AI Noise Removal output. Caption RGB output differs from 2026.2.4;
  the version guide records measured differences, unchanged visible layout in the
  inspected controls, Rev's working Effects tab and processor behavior. Preset
  resources remain unchanged; new noise-removal model files expose no new observed
  selector. Broader native matrices, camera/step-image fixes and remaining Rev,
  Zoom/cloud and caption gaps retain their separate completion work.

## 0.61.0 — 2026-11-07

### Added

- `copy-block-transition` selects a dynamic-caption transition from a saved
  native caption template, copying only its existing bare name. Native None
  clears that name while retaining duration and reversal. `set-display` adds
  independent existing reverse-flag edits; source words, rich ranges, reset
  metadata, source media and clocks survive.
- Ten native movies cover 1,200 decoded frames and six identical complete
  video/audio comparisons, including native UI/helper parity, root/Group
  save/reopen and None/baseline parity. Isolated selection, reversal and duration
  controls change the initial text movement. The native probe does not establish
  transitions at every sentence boundary or every installed caption transition.
  Both reopened project JSON files are byte-identical; other caption work remains
  pending for 1.0.

## 0.60.0 — 2026-11-07

### Added

- `set-display` edits existing active-word stroke RGBA and glow radius without
  changing ordinary text outlines, stroke width, highlight activation, source
  words or clocks. Missing, animated or unfamiliar parameter forms refuse.
- Ten native movies verify 1,200 highlight frames, isolated RGB/opacity/glow
  changes and four identical decoded video/audio comparisons covering native
  UI/helper parity and root/Group save/reopen. Every movie retains identical
  audio; both reopened project JSON files are byte-identical. Other caption
  operations remain pending in the feature-complete 1.0 plan.

## 0.59.0 — 2026-11-07

### Added

- `set-display` edits existing block and active-word caption background RGBA,
  corner radius, word padding/scale and movement time. Saved units and static
  parameter representations survive; source words, rich ranges and clocks stay
  unchanged. Native UI Scale 20% uses 0.2 in the helper.
- Nine native movies verify 1,080 highlight frames and five identical decoded
  video/audio comparisons, including UI/helper parity, transparent backgrounds
  and root/Group save/reopen. Independent controls isolate each background;
  every movie retains identical audio. Other caption gaps remain pending.

### Changed

- The operator deferred quizzes and their SCORM session follow-ups, Snagit and
  Audiate from the feature-complete 1.0 gate. Their remaining work is skipped;
  Rev/Zoom/cloud imports and other active backlog families remain in scope.

## 0.58.0 — 2026-11-07

### Added

- `sequence-scenes` stages CSML-only caption scenes as native Groups with
  explicit durations, preserved local clocks and copied lane controls. This
  retains both scenes on Mac 2026.2.4, whose native save drops later raw scene
  entries. Project/schema auditing now guards that demonstrated loss.
- Seven native candidates cover all 1,831 cue/highlight frames: scene handoffs,
  blank padding/end scenes, an exact frame gap, copied mute controls, a third
  standalone-caption scene and global cue edits with selected-child retiming.
  Six same-process reopen pairs repeat decoded video/audio and saved bytes;
  eighteen movies total 4,682 frames. Native Group hierarchies can change audio
  at the scene join. Other RTF forms and display controls remain pending for 1.0.

## 0.57.0 — 2026-11-07

### Added

- Caption mapping, cue edits and retiming retain nonzero native audio-file
  sample offsets on audio, linked recordings, Groups and moving/held stitches.
  Physical source skips leave native cue/highlight clocks unchanged; inspection
  and mapping expose that distinction, and bounds include the skipped samples.
- Seven primary native movies verify all 1,230 cue/highlight frames. Four
  same-process reopen pairs repeat decoded RGB/PCM and saved bytes; thirteen
  movies total 74 seconds and 2,220 frames. Sample-sized WAV controls and an
  independent native recording control verify physical speech advancement.
  Multiscene clocks, other RTF forms and remaining display controls stay pending.

## 0.56.0 — 2026-11-07

### Added

- Mixed/multiple-source caption sequences use the verified native Group workflow.
  Independent source/stream IDs retain each voice’s recognized onsets, cue edits
  and child trims through common Group speed/cropping. The source mismatch
  diagnostic now directs callers to that workflow. Native stitching stays under
  its same-source contract; both exercised cross-file selections disable it.
- Eight primary native exports cover all 1,710 cue/highlight frames, including
  source handoffs and exact pause masks. Separate recording/WAV and two-audio
  Groups preserve each source; a WAV-only word/cue correction and trim retain the
  recording’s complete data. Three same-process reopen pairs repeat decoded
  video/audio; the eleven exports total 78 seconds and 2,340 frames. Other
  caption gaps remain pending for feature-complete 1.0.

## 0.55.0 — 2026-11-07

### Added

- Same-source moving/held recording stitches support parent closed cues,
  source/display word clocks and parent retiming at root or inside Groups.
  Silent frozen children preserve native frame/cursor data, introduce no word
  onset, and retain the last word across the hold. Final moving-child highlight
  projection remains separate from nominal speech timing.
- Native trailing/middle holds, Group crops, source trims, speed changes and
  parent-authored hold notes have exact frame controls. A separate Caption layer
  renders notes over a standalone silent hold without inventing an audio owner.
  All 3,600 primary cue/highlight frames match their maps; fourteen hold windows
  contain only zero decoded PCM samples. Four same-process reopen pairs repeat
  complete decoded video/audio and saved project bytes; the eighteen exports
  total 152 seconds and 4,560 frames. Other caption gaps remain pending for
  feature-complete 1.0.

## 0.54.0 — 2026-11-07

### Added

- Same-source moving-recording stitched parents support closed-cue mapping,
  cue/text edits, source/display word clocks and parent retiming at root or
  inside Groups. Native extended trailing-child windows and source-skip word
  holds remain intact, with explicit internal source/audio provenance.
- Nineteen native exports cover 123 seconds and 3,690 frames; all 3,210 primary
  caption and highlight frames match their maps. Three same-process reopen
  pairs reproduce complete decoded video/audio and byte-identical saved
  projects. Removing closed cues preserves highlight states, with small mask
  pixel differences documented separately. Recording holds and the remaining
  caption gaps stay pending for feature-complete 1.0.

## 0.53.0 — 2026-11-07

### Added

- Root and Group-contained linked moving recordings support closed-cue and
  recognized-word mapping, cue/text edits and clean mirrored retiming. The
  verified caption clock preserves recorded speech onsets independently of the
  recording stream's 44100 edit rate; source and cursor data remain intact.
- Eleven native exports cover 75 seconds and 2,250 frames. All 1,650 primary
  caption/highlight states match their maps, and three independent reopen pairs
  reproduce complete decoded video/audio. Root and Group unit video matches;
  cross-layout audio sample identity is not promised. Recording holds/stitches,
  source offsets and multiscene clocks remain pending for feature-complete 1.0.

## 0.52.0 — 2026-11-07

### Added

- Ordinary same-source audio-only stitched parents support closed-cue mapping,
  text/cue edits, recognized-word clocks and parent retiming, including Group
  ancestry. Internal audio/source IDs remain explicit, source skips retain joined
  holds, and audio cuts preserve exact subframe ticks independently of displays.
- The exact Mac 2026.2.4 profile admits native ordinary-audio closed points while
  retaining other parameter and recording-type checks. The shared stitch guard
  distinguishes homogeneous audio/AV children from mixed, recording or held forms.
- Fifteen native exports cover all 3,270 closed-cue and word-presence states;
  3,255 highlights match projected clocks, with fifteen observed one-frame delays
  at exact word boundaries retained as explicit native limits. Three independent
  reopen pairs reproduce complete decoded streams. Common-Group speed preserves
  uniform highlights; alternate native audio layouts can still differ in samples.

## 0.51.0 — 2026-11-07

### Added

- Ordinary same-source linked-AV stitched parents support closed-cue mapping,
  text/cue editing and parent retiming, including Group ancestry. Virtual stitch
  composition preserves word holds across source skips and retains child/source
  provenance without changing internal clips or recognition.
- Stitched mapping returns separate `words` and `displayWords`. Native parent
  speed applies an additional final-child highlight projection; the latter map
  reports observed display timing, including projected future onsets, while
  source words retain the nominal speech clock. A unit-speed stitch inside a
  sped common audio/display Group provides the verified uniform-clock alternative.
- The exact Mac 2026.2.4 schema profile admits native parent-owned caption points
  without relaxing other parameter checks. Captioned stitches require the shared
  ordinary-AV predicate; unverified layouts remain audit failures. Timeline cues
  must fit the selected clip's visible window, including trimmed root owners.
  Twenty-six native exports pass all
  4,758 frames for closed cues and highlights; six reopened/fresh-process pairs
  repeat complete decoded streams. Recording and other stitch forms remain tracked.

## 0.50.0 — 2026-11-06

### Added

- Default caption mapping includes recognized source words through Group clocks.
  A selected audio-source trim omits earlier onsets; parent cropping carries an
  already active word hold. Exact rational gaps, signed offsets and linked mirrors
  retain their own source and parent-clock roles. Closed-only mapping stays separate.
- Inspection exposes logical audio uses, physical IDs, source selection and
  container clocks even when recognized media has no closed-cue parameter.
- Group source retiming accepts actual transcription without closed cues.
  Dynamic display bounds accept explicit parent-clock start/duration, including
  signed placement, while retaining every ancestor and unrelated rich/style data.
- Nineteen native exports verify all fifteen spoken words, gap clearing, nested
  trims/speed, display bounds and independent source/display ownership. All 3,960
  mapped highlight/gap and bound-window frames pass; four reopened pairs have
  identical decoded streams. An assembled root display over grouped audio remains
  blank, establishing a measured binding limit rather than missing recognition.
- Signed audio placement reproduces the equivalent Group-trim picture but changes
  decoded samples around the opening. The measured boundary difference is documented;
  source/clock preservation does not imply identity between alternate audio layouts.

## 0.49.0 — 2026-11-06

### Added

- Closed-caption `map --closed-only` composes and crops Group clocks without
  including unverified Group source-word mappings. Plain cue authoring accepts
  source-media or visible global timeline seconds. Explicit parent-clock retiming
  changes the selected child and linked mirrors while retaining ancestor payloads.
- Twenty-six native exports verify trimmed/speed-adjusted Groups, three-level
  ancestry, signed container-relative starts, both closed-caption forms, authored
  cues and retiming. All 4,665 cue/clear frames pass; four reopened pairs reproduce complete decoded streams.
  Same-layout audio survives caption edits. Native grouping has separately
  documented audio-boundary differences from flat controls.

### Fixed

- The Mac 2026.2.4 auditor accepts omitted Caption metadata only under Group-only
  ancestry, as observed in native saves. Root metadata stays required, present
  values require objects and source documents remain unchanged.

## 0.48.0 — 2026-11-06

### Added

- Caption `rtf-text` decodes native text-only Cocoa RTF cues and `set-rtf-text`
  stages occurrence-specific substring replacement, insertion and deletion.
  Original Unicode code-point ranges retain existing formatting controls, groups,
  untouched text, point timings, global style and opaque project data.
- Explicit refusals keep embedded content, unsupported RTF representations and
  stale text outside the editor. Native rendering limits remain visible: the
  original native rich accent boundary adds a replacement glyph; the emoji
  renders as a missing glyph in both the native expected control and helper output.
- Nine eight-second native exports verify audio-owned and standalone captions,
  three byte-identical project reopens, complete cue clearing and cross-style
  edits. Three repeat pairs match complete decoded video/audio; edited outputs
  match independent native rich or previously verified plain-text controls.
- Deletions retain lexical separators between RTF tokens. A focused follow-up
  verifies the reported paragraph-token boundary, later chunks after retained
  style controls and complete clearing in both owner forms: five more native
  exports match an independent control, with two byte-identical reopens.

## 0.47.0 — 2026-11-06

### Added

- Caption `set-style` stages edits to existing global closed-caption font, size
  and foreground/background RGBA settings. Other global attributes, cue/RTF
  bodies, clocks, source words and dynamic displays survive. Inspection exposes
  the saved global settings. The native background-opacity control uses the
  background color's alpha byte; the legacy opacity scalar stays unchanged.
- Six native operation comparisons, four literal candidates and ten native
  exports verify both caption-owner forms, native styling parity, saved reloads,
  cue boundaries and audio preservation. Three independent repeat pairs and
  all native/helper combined-style outputs have identical decoded streams.
- The native foreground-alpha limit is explicit: zero removes glyph fill while
  leaving a readable black outline. RGBA inputs retain native saved units without
  promising linear blending or physical font/resource closure.
- Caption top-level and subcommand help now use the versioned JSON owner
  envelope with a help string. Help exits successfully without reading a project;
  syntax errors retain their JSON stderr and exit-code contract.

## 0.46.0 — 2026-11-06

### Added

- Timed rich-style authoring and effective-state clearing support remix text
  descendants with Group-only ancestors. Selected-child clocks retain trims and
  speed, complete UTF-8 rich states, independent geometry/outline intervals and
  every parent payload. Parent cropping does not expand the Group.
- Ten complete-state comparisons and two decoded-identical 160-second native
  exports verify three Group levels, native child trims/speed, parent clocks,
  cropped points and cleared states. All 568 sampled rich states and 320 tone
  windows match their controls. Three pre-endpoint continuous-geometry samples
  show the documented native phase variation; rich boundaries remain correct.

### Fixed

- Validation refuses the reproduced Mac 2026.2.4 positive-in-point 0.5× Group
  reload shrinkage. The existing 2× Group growth guard stays in force. Neither
  guard changes parent timing or infers behavior at unexercised speeds.

## 0.45.0 — 2026-11-06

### Added

- Animation schema 2 accepts existing remix fill/stroke RGB/opacity and shape
  stroke-width targets on root or Group-contained Callouts, including trimmed/
  speed-adjusted children and combined text/shape/glyph outlines. Coupled easing
  and removal retain initial scalars, other intervals, rich states, sizing flags,
  metadata and all ancestor payload. Fill/stroke opacity stays distinct from
  text-outline alpha; native values retain their supplied precision.
- Eleven whole-document native/helper comparisons and two decoded-identical
  168-second exports verify all five easings, palette changes, native removals,
  three Group levels and speech-bubble scale reconstruction. All 168 phase
  frames, ten full-size views, 152 paired samples and 168 audio-channel windows
  retain the exercised behavior. Seventeen profile/hazard checks pass with the
  existing raw-schema speech-bubble enum omission; no new correction is needed.

## 0.44.0 — 2026-11-06

### Added

- Animation schema 2 authors continuous text-outline width/RGBA targets on
  existing remix text Callouts, independently or with geometry. Root and
  Group-only descendants retain source clocks through trims and speed changes.
  Initial values, rich points, metadata and all ancestor payload survive.
- Easing and removal now handle coupled outline definition curves alongside
  geometry. This fixes orphaned outline animation left by marker removal.
  Unknown nested definition coupling and absent-marker orphans refuse edits;
  inspection exposes direct definition curves, including discrete rich states.
- Seven native operation comparisons and two decoded-identical 120-second
  exports verify creation, compound edits, all five easings, return intervals,
  native removals and trimmed 2× text through three Group levels. All 120 phase
  frames, five full-size views, 95 paired samples and 120 audio-channel windows
  retain the exercised behavior. Fourteen raw/profile/hazard checks pass.

## 0.43.0 — 2026-11-06

### Added

- Existing remix text definitions accept native wrapping flags and center/inside/
  outside outline placement on root or Group-contained Callouts. Static typed
  descriptors, complete text/rich states, fonts, geometry, bindings and all
  ancestor payload survive. Unknown containers, missing fields, boolean flags
  and animated/default-less parameter flattening remain refused. Wrapping off
  preserves hard newlines and can clip long fixed-box lines; thick center/inside
  outlines can consume glyph fill.
- Sixteen independently prepared candidates and two decoded-identical 136-second
  native exports verify all placements, wrapped/clipped lines, explicit newlines,
  Groups and retained timed rich font changes. All 136 phase frames, 56 paired
  root/Group samples, twelve full-size views and 272 audio-channel windows retain
  the exercised behavior. Independent glyph masks establish outline placement;
  wrapped size 44→32 text reflows from three lines to two. Thirty-eight raw/
  profile/hazard checks pass without a correction.

## 0.42.0 — 2026-11-06

### Added

- Sketch Motion drawing-time and stroke edits support trimmed/speed-adjusted
  Callouts beneath Group-only ancestor chains or on root lanes. Missing drawing
  companions can be recreated using the observed native shape; stroke-only
  edits preserve their absence. Drawing time follows the selected clip's local
  timeline while source clocks, all ancestor payload, SVG and Fade remain intact.
- Six whole-document comparisons and two independent 264-second native exports
  verify trimmed 2× and slowed nested children, typed stroke fields, color
  bindings and preserved parent cropping. Complete decoded RGB/PCM repeat
  identically; 308 inspected phase frames, 105 paired native/helper/root samples,
  twelve full-size views and 616 audio-channel windows retain the exercised
  behavior. Native UI time rounding, static-descriptor serialization and Group
  duration limits are documented. Twenty-two profile/hazard checks pass with
  the two known raw-schema omissions.

## 0.41.0 — 2026-11-06

### Added

- Existing standalone Sketch Motion annotations accept rational drawing time and
  native stroke thickness/RGB edits. Timing changes the drawing modifier while
  retaining the definition's DrawTime value, SVG, geometry, reset metadata and
  ending Fade. Inspection exposes the actual drawing modifier. Unverified owner
  clocks and unfamiliar modifier shapes remain refused.
- Seven whole-document native comparisons and two independent 120-second exports
  verify slower/instant/full-duration drawing, yellow/orange strokes, thickness
  and zero thickness. Complete decoded video/audio repeat exactly; 180 sampled
  and inspected phase frames, 84 native/helper pairs, eight full-size views and
  360 channel-specific audio windows retain the exercised behavior. Sixteen
  schema/profile/hazard checks pass with the two known raw-schema omissions.
  A full-duration draw still overlaps its independent ending Fade.

## 0.40.0 — 2026-11-06

### Added

- Static keystroke definition edits now accept existing children beneath
  Group-only ancestor chains. Child fields change while Group bounds, transforms,
  clocks, tracks, effects and metadata remain intact. Other containers remain
  refused. Native Resize Group → To Canvas Size is verified independently:
  parent bounds can crop a wider chord even when its child width is correct.
- Five definition comparisons plus a measured resize-workflow comparison and
  two independent 128-second exports verify single/two-level Groups, translated
  placement, style, modifier names and background visibility. Complete decoded
  video/audio repeat exactly; 192 sampled phase frames, 84 paired comparisons,
  96 inspected contact-sheet frames, ten full-size views and 192 audio-channel
  windows retain native/helper and independent-root parity. Twenty profile/hazard
  checks retain only the known raw-schema MacKey omission. The key-capture save
  stall and verified recovery are documented without treating the failure as a
  format rejection or a permanent editor fix.

## 0.39.0 — 2026-11-06

### Added

- Existing standalone MacKey annotations accept literal native key strings,
  style and background/modifier-name flags through definition edits. Explicit
  geometry can accompany key/style changes; omitted width, display labels,
  metadata, source and audio remain unchanged. Raw strings do not synthesize
  recorded keyboard events or infer native chord parsing and layout.
- Four whole-document comparisons and two independent 96-second native exports
  verify complete chords, Traditional keycaps, modifier names and background
  removal. Both complete decoded video/audio repeat exactly; 144 sampled phase
  frames, 48 paired samples, 72 inspected contact-sheet frames, eight full-size
  views and 144 audio-channel windows retain the exercised behavior. Two stale-
  width diagnostics omit the final key after save/reopen, documenting the need
  for matching native geometry. Fourteen profile/hazard checks retain only the
  known raw-schema MacKey omission, without a new correction.

## 0.38.0 — 2026-11-06

### Added

- Annotation definition edits expose existing static Blur/Pixelate/Spotlight
  strength, Blur inversion and Highlighter inversion/legacy RGB fields. Values
  use saved native units; existing spelling, static typed descriptors, geometry,
  reset metadata and audio survive. Missing fields, cross-kind controls and
  animated/default-less parameter flattening remain refused.
- Seven whole-document native comparisons and a 152-second save/reopen sequence
  verify strength, color, opacity and inversion against independent controls.
  Across 228 sampled phase frames, 84 paired samples, 133 inspected contact-sheet
  frames, seven full-size views and 228 audio-channel windows, the controls retain
  native/helper parity. Repeat PCM matches; repeat RGB differs on 279 frames with
  maximum frame mean difference 0.908 byte levels. Twenty profile/hazard checks
  pass with only the three known missing raw-schema kind identifiers. Native UI
  floating aliases are documented without quantizing helper inputs or claiming
  sufficient obscuration for arbitrary content.

## 0.37.0 — 2026-11-06

### Added

- Annotation definition edits accept native `resize-behavior` choices and the
  numeric `enable-ligatures` flag while preserving rich styles, including timed
  states, geometry and reset metadata. Native fitted font size remains distinct
  from its saved rich value; fixed sizing can clip text to retained bounds.
- Six whole-document native comparisons and a 128-second save/reopen sequence
  verify native/helper parity and retained timed styles/movement. Across 192
  measured phase frames, 84 paired samples, 128 inspected contact-sheet frames
  and 192 audio-channel windows, controls retain their expected states. Repeat
  PCM matches; repeat RGB has measured differences up to 0.848 mean byte levels.
  The Georgia controls establish ligature flag parity without demonstrating a
  visible glyph substitution. Twenty-three schema/profile/hazard checks pass
  without a new correction.

## 0.36.0 — 2026-11-06

### Added

- Annotation `set-rich-steps` authors cumulative discrete rich-style changes
  with whole-property or Unicode range edits on root remix text. Exact source
  clocks preserve trim/speed. `clear-rich-steps` keeps the complete style active
  at a chosen visible time while retaining text, geometry, intervals and fonts.
  Existing static text-edit commands continue to refuse timed rich payloads.
- Native save/readback and an 88-second reopen/export pair verify size, color,
  bold range, underline, clearing and independent movement. Complete decoded
  video/audio repeats exactly; 187 sampled frames, 68 paired samples, 88 inspected
  contact-sheet frames and 132 audio-channel windows retain the contract.
  Thirteen raw-schema/profile/hazard checks pass without a correction. Native
  Auto Animate text-size edits remain static; accepted timed rich frames switch
  discretely at their endpoint rather than interpolating font size.

## 0.35.0 — 2026-11-06

### Added

- Verified native linked-recording frame extensions and unstitching: a stitched
  parent contains the moving video/audio pair and a silent standalone hold.
  Existing matte commands edit one parent effect, preserve descendants and audio,
  and support cross-boundary intensity curves and unstitched held-root edits.
  Ten fixed regression tests retain the native shape, clocks and preservation.
- Five whole-document native comparisons and a 144-second save/reopen sequence
  verify lifecycle and curve readback, with 234 sampled frames, 91 paired samples,
  126 inspected contact-sheet frames and 252 audio-channel windows. Repeat PCM
  matches; repeat RGB has small measured differences (maximum mean 0.722 byte
  levels), explicitly documented alongside the native trimmed-frame picture
  limitation. Seventeen schema/profile/hazard checks need no new correction.

## 0.34.0 — 2026-11-06

### Added

- `behaviors.py copy-phase` replaces a selected entry, middle or exit phase
  from a matching saved native behavior, including activating or clearing a
  None phase. Style, timing, parameters and native integer point frames copy
  together. Other phases, effect identity/bypass, owner clocks, reset companions
  and unrelated payload remain unchanged; no style defaults or retiming are
  inferred.
- Five whole-document native comparisons and a 96-second save/reopen sequence
  verify Grow, Pulsate, Shrink, None and reset preservation. Repeat exports match
  complete decoded video/audio, with 180 sampled phase frames, 75 paired samples,
  96 visually inspected frames and 120 audio-channel windows. All fifteen raw
  schema/profile/hazard checks pass; the second native save is byte-identical.

## 0.33.0 — 2026-11-06

### Added

- Native-template behavior construction, phase timing/static edits, bypass and
  removal on linked moving recordings inside Groups, including nested Groups.
  Matching wrapper/video mirrors preserve source/timeline reset distinctions,
  recorded audio, child clocks, ancestor geometry and unrelated payload.
- Five whole-document native comparisons and a 72-second save/reopen sequence
  verify the extension. Complete repeat exports match decoded video/audio,
  with 132 measured phase frames, 55 paired samples and 120 audio-channel windows.
  The independent native save is byte-identical.

## 0.32.0 — 2026-11-06

### Added

- Media Matte construction, static edits, intensity intervals, clearing, bypass
  and removal on linked moving recordings inside Groups, including nested
  Groups. Matching wrapper/video mirrors preserve recorded audio, child clocks,
  parent geometry and unrelated animations. Atomic media/Group-track edits keep
  their controls independent.
- Native lifecycle controls and reused native curve templates pass a 144-second
  save/reopen comparison with identical decoded repeat exports, 216 measured
  phase frames, 99 paired comparisons and 240 audio-channel windows. Save
  normalization stabilizes after regenerating constant intensity companions.

## 0.31.0 — 2026-11-06

### Added

- Typed-double effect interval authoring and clearing on linked moving
  recordings inside Groups, including nested Groups. Wrapper/video mirrors keep
  the child's source clock, stable identities, recorded audio and reset data.
  Nonlinear effect easing preserves independent geometry, parent timing and
  existing Group clipping; clearing retains the unrelated movement.
- Reused native template controls, direct native property readback and a
  78-second save/reopen comparison verify the extension. Complete repeat exports
  match decoded video/audio, with 117 inspected phase frames, 45 paired samples
  and 130 audio-channel windows. Native constant-frame reconstruction stabilizes
  on the third save.

## 0.30.0 — 2026-11-06

### Added

- Native-template visual-effect construction, static editing, bypass and removal
  on linked moving recordings inside Groups, including nested Groups. Matching
  wrapper/video mirrors retain complete child-source clocks, stable identities,
  reset metadata and recorded audio; ancestor geometry and timing stay intact.
  Complete timed templates copy without retiming or importing parent state.
- Native lifecycle comparisons, an 84-second independent control with identical
  decoded repeat exports, 126 inspected phase frames and 140 audio-channel
  windows verify the Group extension. Other feature helpers retain their
  separate Group ownership contracts.

## 0.29.0 — 2026-11-06

### Added

- Native-template behavior construction, phase timing/static editing, bypass and
  removal on root linked moving recordings. Matching wrapper/video mirrors
  preserve stable identities, recorded audio, source processing and complete
  trim/speed clocks. First phase-duration edits keep native source durations
  distinct from timeline reset ticks; existing reset companions survive.
- Five native lifecycle comparisons and an eleven-cell, 44-second save/reopen
  control verify construction and editing against native Fade. Repeat exports
  match complete decoded video/audio, with 99 inspected phase frames and measured
  background/recorded-audio tones. Behavior CLI help now emits versioned JSON.

## 0.28.0 — 2026-11-06

### Added

- Typed-double visual-effect interval authoring and clearing on root linked
  moving recordings. Wrapper/video mirrors retain exact trim/speed clocks,
  stable identities, recorded stereo audio, source processing, reset data and
  unrelated geometry. Nonlinear effect easing preserves matching shared visual
  intervals; further linked variants and point forms retain separate contracts.
- Native Spring and independent linear-position controls, a 27-second comparison
  with identical complete decoded repeat exports, measured geometry, phase-frame
  inspection and preserved background/system-audio tones. Effect-curve CLI help
  now emits versioned JSON.

## 0.27.0 — 2026-11-06

### Added

- Native-template visual-effect construction, static editing, bypass and removal
  on root linked moving recordings. Matching wrapper/video mirrors retain stable
  identities, recorded stereo audio, cursor/geometry state, source processing and
  reset metadata. Complete animated templates copy with matching owner clocks;
  behavior and effect-curve authoring keep their separate ownership contracts.
- Five native lifecycle replays and a 42-second save/reopen comparison verify
  static and timed template copies against native controls. Repeat exports match
  complete decoded picture/audio, with inspected phase frames and measured
  background/system-audio tones. Effect CLI help now emits versioned JSON.

## 0.26.0 — 2026-11-06

### Added

- Media Matte construction, static edits, intensity curves, clearing, bypass
  and removal on root linked moving recordings. Native wrapper/video mirrors
  share stable tokens and exact trim/speed clocks; recorded stereo audio,
  source data, cursor settings and unrelated visual state survive. Ambiguous
  clocks or audio bindings refuse; further linked owner forms remain separate.
- Native linked animation and lifecycle controls, a 36-second save/reopen
  comparison with identical complete decoded repeat exports, inspected masks
  and independently measured background/system-audio tones. The matte CLI's
  help now emits structured JSON with its existing owner and schema version.

## 0.25.0 — 2026-11-06

### Added

- A dedicated cursor click helper authors complete explicit left/right lists on
  existing video cursor paths and replaces authored recording click edits.
  Exact trim/speed clocks, linked mirrors, same-time metadata, captured deletion
  entries, cursor geometry, source data and audio survive. Empty lists clear the
  selected authored events; captured TREC clicks retain their separate ownership.
- Twelve complete native replays cover insertion, button replacement, removal,
  clearing and visible trim-start events on trimmed 2× video and recordings.
  Two fresh-process 78-second exports repeat all decoded picture/audio; independent
  controls retain original captured clicks and show authored green/yellow targets.

## 0.24.0 — 2026-11-06

### Added

- Explicit recorded-cursor path creation, replacement and restoration on standalone
  moving recordings. Native source-clock edits preserve captured clicks, cursor
  styling, smoothing, media geometry, sources and independent audio; restoring
  removes only the complete override and returns to the original TREC path.
- Six complete native edit replays cover creation, movement, insertion, deletion,
  one-point hold and restoration on a trimmed 2× recording. Two fresh-process
  42-second exports verify persistence and decoded picture/audio repeatability.
- Cursor helper reports now use schema version 2, retaining the version-one
  fields and adding the physical recording override inventory. Input point
  specifications remain version 1; created-path commands retain their contract.

## 0.23.0 — 2026-11-06

### Added

- A dedicated created-cursor path editor replaces explicit native video point
  lists, preserving linked mirrors, tokens, images, click events, smoothing,
  media transforms, source selection and audio. Point timing uses exact source
  ticks with trim and inverse-speed mapping; Bézier handles remain explicit.
- Native movement, easing/angle, trimmed 2× timing, insertion/deletion, separated
  video and one-point hold controls match complete helper replays. Two independent
  54-second exports repeat complete decoded picture/audio. Recorded overrides
  and other owners retain separate contracts.

## 0.22.0 — 2026-11-06

### Added

- Annotation schema version 3 supports mixed-style substring replacement,
  insertion and deletion with original code-point coordinates, exact expected
  text and explicit style anchors. Independent native property partitions and
  opaque payloads survive UTF-8 offset changes and adjacent-run merging.
- Complete deletion preserves the native null frame. Reinsertion into that
  saved empty frame requires explicit style properties; default font objects
  and cached caret styles are not inferred. Existing versions retain their contracts.
- Native edit replays and two fresh-process exports cover seven helper/native
  pairs, including compound edits, cross-style replacement and empty/reinserted text.

## 0.21.0 — 2026-11-06

### Added

- Annotation styling with schema version 2 over Unicode code-point ranges, compiled
  to native UTF-8 byte boundaries. Independent mixed property partitions retain
  opaque style data, default fonts, other annotation fields, sources and audio.
- Cross-boundary color edits, partial emphasis resets and whole-property edits
  preserve unrelated styles. Version one retains its uniform-text contract;
  changed mixed-style text and animated attribute maps remain refused.
- Native range replays and independent rendered controls cover accented text,
  emphasis, colors, underline boundaries and different sizes across a line break.

## 0.20.0 — 2026-11-06

### Added

- Native-template behavior construction, phase timing/static edits, bypass and
  removal on direct moving recordings, freeze frames and stitched parents.
  Complete native intervals preserve source in-points, held frames, cursor data,
  child clocks and captured reset companions without inferred retiming.
- Native Fade lifecycle comparisons and independent phase/render controls cover
  one- versus three-second entry timing and persistence across the stitched hold.
  Linked recording mirrors retain their separate verification requirement.

## 0.19.0 — 2026-11-06

### Added

- Native-template visual-effect construction, static edits, bypass and removal
  on direct moving recordings, freeze frames and stitched parents. Complete
  payloads and captured reset companions preserve recipient cursors, child
  clocks, source selection and audio; timed templates require matching clocks.
- Native lifecycle and rendering controls include complete frozen-interval
  copying and native interval reconstruction. General Motion Path edits/removal
  now route to its dedicated rotation-preserving helper.

## 0.18.0 — 2026-11-06

### Added

- Animated typed visual-effect parameters on existing moving recordings, freeze
  frames and stitched parents. Native source-position and frozen local clocks
  retain selected frames, cursor data, child timing and virtual holds.
- Exact native curve replays and independent retimed Sepia controls verify
  Spring easing, clearing and geometry preservation across the moving/held join.
  Linked recording mirrors and new constructors keep separate contracts.

## 0.17.0 — 2026-11-06

### Added

- SVG image-reference inspection and explicit PNG embedding into a separate
  candidate. Selected reference value bytes change while surrounding XML,
  namespace prefixes, formatting, numeric text and geometry remain intact.
  Hash-bound image selection, alias/collision protection and dynamic/active
  reference refusals preserve original inputs.
- Native XLink and plain `href` controls compare embedded and linked SVGs with
  a direct PNG before and after actual bundle relocation. Image gating remains
  distinct from fonts, stylesheets, other references and full render closure.

## 0.16.0 — 2026-11-06

### Added

- Lottie image inventory and explicit PNG embedding into a separate candidate.
  Image identities, physical dimensions and byte hashes remain distinct from
  Camtasia source IDs and clocks. Stored resource paths are never followed;
  original inputs, geometry, layers, colors, fonts and unfamiliar data survive.
- Native present/relocated save-and-render pairs compare the helper-produced
  image with an absolute-path image and direct PNG. Embedded images survive
  with the original location absent; linked images disappear. Font/glyph
  coverage, other render resources and general project packing remain outside
  this image-only feature.

## 0.15.0 — 2026-11-05

### Added

- Quiz authoring, editing, exact-XML pin/unpin, retiming and removal on existing
  standalone frozen recordings and stitched parents. Frozen points use a
  local-zero clock independently of source-frame selection; stitched points
  retain source positions, trims and inverse speed. Hidden stitched children
  and linked variants remain refused.
- Independent native pin/unpin captures and a six-quiz runtime sequence for
  authored, unpinned and explicitly retimed points. Fresh native saves retain
  exact XML and repeat byte-for-byte; removed points remain absent from export.

## 0.14.0 — 2026-11-05

### Added

- Hotspot construction, action edits and removal on existing standalone frozen
  recordings and stitched parents. Held markers use a local-zero clock while
  retaining source-frame selection; stitched markers retain trim/source timing
  and inverse speed. Hidden stitched children and linked variants are refused.
- Independent native constructor and marker captures, plus repeatable web-player
  controls for Continue, Time, URL and Marker on both new owner forms. Fresh
  reopening preserves the accepted marker identities and complete decoded AV.
  A failed synthetic forward-reference roundtrip is documented separately;
  cached seek success alone does not prove retained Marker ownership.

## 0.13.0 — 2026-11-05

### Added

- Version-2 typed-double visual-effect curves with per-segment exponential,
  bounce and spring easing. Version-1 linear inputs retain their contract.
  Explicit effect-frame easing preserves matching known visual intervals and
  unrelated geometry, linked effect tokens/mirrors, audio and source clocks.
- Native Sepia easing captures and independent rendered controls for trimmed
  2× linked AV, a 2× Group, mixed curves, clearing, bypass, geometry and audio.
  Spring overshoot and constant-frame reconstruction remain explicit.

## 0.12.0 — 2026-11-05

### Added

- Atomic composition staging for explicit media and root/Group track matte edits.
  Linked aliases and duplicate physical targets are refused; any failed edit
  leaves the source and candidate path untouched. Existing intensity curves,
  linked visual identities, audio and unrelated payload keep their contracts.
- Native comparison controls for media-only, track-only, combined alpha, mixed
  inversion, bypass, half intensity and clearing, with independent blue/background
  references and a separate root-scope case.

## 0.11.0 — 2026-11-05

### Added

- Media matte construction, controls, intensity curves and lifecycle edits on
  existing moving/frozen screen recordings and stitched parents. Frozen
  intensity uses its local-zero animation clock while preserving source-frame
  selection; moving/stitched owners retain source-position timing.
- Native constructor captures and independent render controls for trim/speed,
  cursor/child preservation, curve clearing, bypass and removal. Linked recording
  wrappers remain refused until their native mirrors are established.

## 0.10.0 — 2026-11-05

### Added

- Version-2 matte intensity curves with per-segment exponential, bounce and
  spring easing. Linear version-1 inputs retain their contract. Exact source
  clocks, linked visual mirrors, audio and unrelated animation payload survive.
- A native guard for the reproduced positive-time linear matte point form that
  passes the community schema but fails Mac 2026.2.4 project opening.
- Native save/reopen/render evidence for nonlinear curves, trimmed 2× linked AV
  and a 2× Group retaining an independent linear geometry curve.

## 0.9.1 — 2026-11-05

### Fixed

- Native theme duplication guidance now preserves the source UUID and label.
  The observed Duplicate operation gives the entered name to the original UUID;
  a temporary name and two native renames retain the intended source/copy roles.
- Independent copied-logo ownership and duplicate-only color/font edits now have
  native filesystem, applied-project and render evidence. Source theme/resource
  bytes remain unchanged; concrete project styling and bundled logos survive
  fresh-process reopening after the disposable themes are removed.

## 0.9.0 — 2026-11-05

### Added

- Group Quick Property inspection, guarded binding labels/order/visibility,
  native text/color values and link/unlink operations. Unknown entry descriptors
  and uniform rich-text styles survive; text ranges follow UTF-8 bytes.
- Native-template AV/image replacement and transparent clearing. Source starts
  reset, finite AV use clamps to both selected streams, fitting retains the
  original box, and longer replacement restores remembered duration. AV gain
  survives AV replacement; restoring audio after image/clear creates unity gain.
- Stable bound root IDs, fresh children across the full ID namespace on type
  changes, source-bin preservation and refusal of unsupported coupled processing.
  Theme application remains a native operation; changing mappings under an
  active theme requires its resource contract.

## 0.8.0 — 2026-11-05

### Added

- Closed and source-backed dynamic caption editing through
  `skills/camtasia-project/scripts/captions.py`. Native audio-owned captions,
  imported `Caption` clips, recognized source words and modifier-bearing displays
  retain their separate ownership and payloads.
- Plain cue authoring with explicit media/timeline clocks, gaps and a final clear;
  occurrence-specific text corrections preserve native point timing and opaque
  fields. Recognized word edits retain source onsets and `%GAP` pause markers.
- Exact root trim/inverse-speed/offset mapping and retiming, with mirrored AV
  clocks and source-stream bounds. Closed cues carry into a trim; dynamic words
  whose onsets were trimmed away are omitted, matching native output.
- Existing dynamic display bounds, numeric controls and rich font/color edits
  preserve its placeholder, native style identity and partial rich ranges.
  Recognition remains an actual native/external transcription step; RTF values,
  nested clocks and nonzero audio source-file offsets require separate contracts.

## 0.7.0 — 2026-11-05

### Added

- Annotation construction from caller-owned standalone native templates via
  `annotations.py`, retaining complete definitions, native style identifiers,
  clocks, animations and drawing modifiers. One-sided Fade references receive
  the new clip ID; destination lane state stays intact.
- Existing static shape/text controls and uniform rich-text edits with UTF-8
  byte-range updates, native signed style codes, default-font preservation and
  declared-font inventory. Mixed/partial/animated runs refuse unsupported edits.
- Exclusive candidate staging and explicit build, canvas, clock, ID, clean-template
  and dependency checks. Vendor presets, SVG definitions and fonts remain local.

## 0.6.0 — 2026-11-05

### Added

- Native-template behavior construction and existing phase editing through
  `behaviors.py`. Explicit phase timing keeps project ticks distinct from loop
  seconds, while preserving the outer interval, names, dimensionless values,
  descriptors, reset metadata, linked mirrors, stable tokens and unchanged audio.
- Behavior bypass/removal with exclusive, idempotent candidate staging. Constructor
  clock/layout checks, separate outer/phase name restrictions and the reproduced
  static-double zero-point hazard guard prevent unsupported synthesis.
- Native entry-duration reset companions and preservation of valid default-less
  integer direction points. Animated/structured parameter patches and inactive
  phase replacement remain outside the scalar phase-edit contract.

## 0.5.0 — 2026-11-05

### Added

- Linear interval curves on existing native visual-effect double parameters via
  `effect_curves.py`, with explicit initial values, rational clip-relative times,
  exact trimmed/retimed source positions and gap holds. Linked wrapper/video
  mirrors change together; descriptors, bounds, reset metadata, stable tokens,
  other curves, audio and resources remain intact.
- Explicit curve clearing retains visual intervals and other parameters. Native
  saves may collapse a cleared constant to a scalar; subsequent curve authoring
  requires a native typed descriptor. Unknown/point parameter representations,
  conflicting owner clocks and shared interval easing are refused.

- Exact-build format-10 schema correction admits the natively observed Sepia
  identifier, retaining all other effect constraints.

## 0.4.0 — 2026-11-05

### Added

- Color LUT editing through `luts.py`: select existing installed/imported CUBE
  filenames, set intensity, all 13 observed channel/range choices, bypass and
  project-clock ease-in/out. Linked visual mirrors change together; audio,
  tokens, original preset/reset metadata and unrelated controls survive.
- Read-only resource discovery and selected-file SHA-256/CUBE audits. Conflicting
  filename/case aliases refuse instead of guessing native lookup precedence.
  Resource files remain in their native lookup locations and are never copied
  into the plugin or project by this helper.
- Typed/bare native double handling without flattening keyframes, preservation
  of zero-duration ease records, and refusal of ambiguous shared edge timing.
  Native output evidence is reused from the established LUT controls; new
  combinations and destinations still require project-specific verification.

## 0.3.0 — 2026-11-05

### Added

- Visual-effect construction from a same-build saved project through
  `effects.py add`. Copies the complete selected native payload, preserves
  wrapper/video mirror differences and reset companions, appends without
  changing existing order. Linked construction allocates a fresh stable effect
  token across the destination's visual and audio instances; direct owners
  preserve native metadata without allocating linked identities.
- Construction retains resource selectors, keyframes, edge modifiers and opaque
  fields. Timed payloads require matching complete owner clocks; retiming,
  resource replacement and new animated-control authoring remain separate work.
  Conflicting reset defaults, mismatched builds/owners and ambiguous token
  bindings refuse without changing either input.
- Generated-fixture coverage for constructor preservation, linked audio,
  template selection, clocks, tokens and exclusive candidate staging.

## 0.2.0 — 2026-11-05

### Added

- Transition preset discovery and construction from the matching local Mac
  2026.2.4 installation. Reads all 148 installed definitions without distributing
  vendor metadata or evaluating shader code; supports double, boolean and RGB
  defaults and the observed metadata-only trailing decimal syntax.
- Same-build native transition template cloning for built-in presets and saved
  customized transitions. Preserves complete attributes and opaque payloads while
  remapping root clip endpoints and duration to the destination project clock.
- Generated-fixture coverage for parser boundaries, build matching, omitted
  controls, resource/payload preservation, linked AV identities and exclusive
  candidate staging. Existing Fade and edit/remove commands remain available.

## 0.1.0 — 2026-10-29

### Added

- ACR package for Claude Code, Codex and Cursor, with four Camtasia rules, two
  skills and a read-only session context hook.
- Project inspection, partial structural validation, native hazard checks,
  source-file manifests, preservation checks and guarded candidate application
  with backups and stale-baseline protection.
- Native Mac 2025.0.3/format-9 and 2026.2.4/format-10 compatibility profiles,
  with raw community-schema discrepancies reported separately.
- Animation interval authoring, easing, empty markers and removal; explicit
  Motion Path geometry, orientation and lifecycle editing on the verified owners.
- Static editing of existing visual effects; supported media/track matte
  construction, intensity curves, bypass and removal.
- Root-track Fade construction, displayed-duration conversion, existing
  transition control editing and removal.
- Supported hotspot and quiz/survey authoring, feedback, retiming and owner
  transfer, with preserved native identities and clock mappings.
- A backed-up native save/reopen adapter and read-only process health preflight.
- Native format and output references covering annotations, behaviors, audio,
  captions, recorded cursors/clicks, Quick Properties, themes, Library packages,
  Lottie/SVG resources, video formats and Smart Player/SCORM delivery.
- Deterministic generated-fixture tests and package checks. The initial code
  gate passes 360 tests and validates 41 clean ACR distribution files.

### Scope

- Feature contracts retain their exercised build, owner and resource boundaries.
  Save acceptance, schema validity and rendered behavior are separate results.
- No vendor assets, community source code, private production media or historical
  test archives are distributed.
- Known feature gaps are tracked in GitHub issues #1–#14 and do not block the
  initial package. New capabilities follow actual project needs.
