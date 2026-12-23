# Project helper contract

`scripts/project.py` requires Python 3.11+. All output is JSON; errors also
produce stderr diagnostics. Success exits 0, operational/validation failure 1,
and argument errors 2. No `project.py` command launches Camtasia, edits media, or exports video;
[headless export](#headless-export) renders through the app's bundled exporter;
[native Lua authoring](#native-lua-authoring) drives the running editor.

Run helpers and transformation scripts that import them with Python's `-B`
option, or set `PYTHONDONTWRITEBYTECODE=1`. ACR v1 includes every regular file
inside a declared skill directory; local installs do not use Git ignore patterns
to omit bytecode. Keep generated files outside the installed skill tree.

Transformation scripts can use `load(path)` to obtain the parsed document and
original bytes, then `encode_document(document)` to obtain candidate UTF-8
bytes. The encoder preserves the observed native loudness decimal that exceeds
binary64 range; its accepted location/build contract is owned by
`scripts/project.py` — `native_float` and `nonfinite_errors`. Ordinary JSON
constants such as NaN and Infinity remain errors. The native numeric
observation is described in [the format map](project-format.md).
Do not pass that loaded decimal through an ordinary float or replace it with
an infinity. Encoding does not validate media, apply a candidate, or save in
the editor. `apply` still validates and writes the supplied candidate bytes.

| Command | Inputs | Output / side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle directory or UTF-8 JSON file | Hash, format/client identity, canvas, clocks, recursive clip/effect inventory, observed asset references, structural report. Read-only. |
| `source-manifest PROJECT [--media-root DIR]` | Bundle or JSON candidate, optional destination directory | Versioned project/source hashes, original references, resolved file paths, availability, bundle-relative containment, unresolved logical assets, and limits. Read-only; missing or unchecked sources exit 1. |
| `validate PROJECT [--media-root DIR] [--contiguous-track S:T]` | JSON candidate, optional destination directory | `ok`, `errors`, `warnings`, `limits`. Read-only. Media resolves from the project document's parent unless overridden. |
| `diff BEFORE AFTER [--limit N]` | Two bundles or JSON files | Change count, JSON pointers, bounded before/after previews, truncation flag. Read-only. Array changes are positional, not a semantic ID diff. |
| `diff BEFORE AFTER --ignore-ids [--limit N]` | Two bundles or JSON files with matching positive edit rates | Read-only comparison of top-level clips across Camtasia saves that renumber IDs. |
| `apply TARGET CANDIDATE --expected-sha256 HASH [--preserve-track S:T] [--contiguous-track S:T]` | Existing target, staged full JSON candidate, inspection hash | Validates destination references; checks unchanged identity, selected preserved data, live ownership, and baseline; writes backup and atomic replacement. |

Apply requires the target and candidate to identify Camtasia Mac 2027.0.2
and project format 10.0. The matching application is build 2027.147.
For pre-2027 projects, inspect, validate, and diff provide structural reads
and comparisons. Inspect reports the saved identity. A successful read or
validation leaves the project unsupported for writing. Apply reports that
refusal and exits 1 before any backup or replacement. The project owner must
open and save the project in Camtasia Mac 2027.0.2 before using apply.

### Comparing clips across ID renumbering

`diff --ignore-ids` compares top-level clips across Camtasia saves. When a stored
path changes, metadata-only matching is limited to an external source relocated
into the output bundle's `media/` directory. Other stored path changes report a
source change. For the comparison logic, see
`skills/camtasia-project/scripts/project.py` — `source_fingerprint`,
`same_clip_source` and `clip_differences`.
Linked AV requires resolvable video and audio sources. Reports show the
stored source paths.

Stdout contains `count`, `changes` and `truncated`. Each change includes
`path`, a JSON pointer to the clip, and `change` with value `added`,
`removed` or `changed`. The applicable `before` and `after` objects contain
`identity` (start and duration as rational tick strings, `_type`, and
`sources`), `geometry`, `effects`, `behaviors` and `visualAnimations`.
`--limit` caps the number of returned entries. `count` gives the total.
A change in clip identity reports a removal and an addition. The geometry
input accepts bare numbers and descriptors with a numeric `defaultValue`,
including keyframed descriptors.

The comparison covers Group wrappers. Group descendants, other nested
clip data, keyframes, effect settings, source in-points and media contents
are outside its scope. Exit 0 means comparison completed, including when
it finds changes. Unreadable inputs, invalid JSON, malformed compared fields,
unresolvable source IDs, ambiguous relocations or incompatible edit rates
exit 1 with a diagnostic on stderr and `{"ok": false, "error": "..."}`
on stdout. Invalid arguments,
including a nonpositive `--limit`, exit 2.

### Track selectors and guarded apply

`S:T` means scene-array position and track-array position, both zero-based.
It does not mean clip `trackNumber` or the displayed lane label. Selectors repeat.
`--contiguous-track` checks a declared lane from time zero; intentional gaps or
layered overlaps must not use this option. It does not assert that other lanes
end at the same time.

`--preserve-track` compares the entire selected track, its corresponding
`timeline.trackAttributes` entry, every referenced source-bin entry, and the
project's audio output/normalization settings. Timeline gain and legacy mix
attenuation are protected too. Source comparison includes transcription and
opaque metadata. Use it for unchanged narration during visual
work; caption edits on that same source require a more specific task-level
comparison instead. The helper does not choose narration automatically.

The backup is a content-addressed `project.before-<sha256>.tscproj` beside the
target. An identical candidate is a no-op, even on a rerun with the original
hash. A different candidate with a stale hash is refused. Existing backups are
never overwritten with different data. Permissions on the replaced JSON are
retained. No bundle companion or media file is replaced.

On macOS, nonempty recovery markers and Camtasia handles with the same
filesystem identity as the target project JSON prevent a write, including
handles reported with different filename casing. Within a `.cmproj` bundle,
only handles on regular files whose resolved paths lie below the bundle's
`media/` directory are allowed. Camtasia can cache those handles after document
closure. Handles on other bundle entries block writes, including other JSON
files, recovery companions, `audiate/`, `bookmarks.plist`, and secondary
projects. Inspection failures also block writes. An empty recovery marker alone
is inconclusive. Preserve recovery markers for Camtasia to process and keep the
project closed throughout the operation.
Stop, change nothing and record unresolved handles as residuals; no non-UI route closes another person's work.

For Lottie sources, `allSourcesBundled` covers the JSON itself. The
[native Lottie dependency cases](lottie.md#internal-images-glyphs-and-project-relocation)
retain twelve valid primary sources while linked image content is absent or
font references render fallback text. Inspect and verify internal dependencies.

For SVG sources, `allSourcesBundled` covers the SVG file itself. The
[native dependency probe](media.md#svg-image-and-font-dependencies) passes that
source-only check while linked PNG content is absent. Inspect internal image/font
references and verify the rendered result with original locations unavailable.
Other platforms can stage and validate JSON. Use `native_roundtrip.py` on
macOS for native saves.

Validation is deliberately partial. It checks core shape, positive dimensions
and clocks, parseable rational timing, IDs, local source existence, and
track-local transition references. Native hazard checks, including duplicate
sibling track indices, scene-lane collisions, geometry warnings and Group
reopen drift, apply only to supported Camtasia Mac 2027.0.2 format 10.0
projects.
It preserves unfamiliar fields and warns
on unknown clip types. Nonlocal/foreign-platform paths are reported as
unchecked. It does not certify source-stream bounds, local clock mapping,
keyframes, codecs, fonts, opaque effects, rendering, or interactive output.
No official complete schema is bundled or claimed.

Inspection's `assetReferences` exposes the logical selectors recognized by
`scripts/project.py` — `ASSET_PARAMETERS`. Each entry has its JSON pointer,
effect name, parameter name, unchanged reference value, and resolution status.
Wrapper/child mirrors remain separate. These selectors can name installation
assets rather than files beneath the project. The helper does not resolve them
as source-bin media or certify fonts, models, asset availability, or complete
dependency closure; verify their resolution in the destination editor.

`source-manifest` writes no files and never retrieves remote media. Its stdout
schema is owned by `scripts/project.py` — `source_manifest`. A caller may retain
that JSON as a snapshot, with its `schema_version`, owner, and project/source
hashes. Recompute it before delivery; a prior manifest authorizes no edit.
`--media-root` resolves candidate media against the intended destination, as in
validation. Absolute references can be available without being bundle-relative.
The report separates source-bin file closure from unresolved native dependencies;
it does not certify an archive, symlink transport, fonts, models, bookmarks,
installation assets, or native playback. Compare destination hashes and perform
the native package reopen/render checks described in [media](media.md).

## Font resource handoff

Use `scripts/font_resources.py` to inventory saved font declarations and explicitly
selected physical fonts, stage a separate licensed font handoff, or verify its
current bytes. The module docstring, `FONTTOOLS_REQUIREMENT`, `font_faces`,
`spec_records`, `stage_handoff` and `verify_handoff` own the parser dependency,
accepted formats, selection checks, manifest schema and publication contract.

For installed consumers, run the optional parser in an isolated environment with
the dependency named by `FONTTOOLS_REQUIREMENT`. In this repository, the `fonts`
extra installs that same dependency. Core project inspection needs no font parser.

| Command | Required inputs | Output / side effects |
| --- | --- | --- |
| `inspect PROJECT [--font FILE ...]` | Saved project; optional selected physical font files | Read-only project hash, font declarations, unresolved RTF paths and physical face/file metadata. |
| `stage PROJECT --expected-sha256 HASH --spec SPEC --output DIRECTORY` | Closed project and inspection hash; explicit versioned font/license selections and redistribution confirmation | Independent complete font files and copyright/license notices, plus `font-handoff.json`, in a separate new directory. Original project and resources remain unchanged. Identical output is a no-op. |
| `verify DIRECTORY` | Staged handoff | Rechecks the manifest, complete file inventory, hashes, independent regular files and physical face identities. Reports absolute `fontFolders` for headless export. Read-only. |

Spec schema 1 carries `redistribution_confirmed`, `fonts` and `licenses`.
Font selections provide `path`, `sha256`, `postscript_names` and `license_id`;
license selections provide `id`, `path` and `sha256`. Relative input paths resolve
beside the spec. Confirm rights for the complete unmodified files and every face
they contain before staging. Embedding metadata does not grant redistribution rights.

Stdout is schema 1, owner `camtasia-font-resources`, with `ok`, physical hashes
and `nativeVerified: false`; inspection/staging also retain unresolved declaration
limits and `completeFontClosure: false`. Exit codes are 0 success, 1 input/I/O or
dependency refusal and 2 CLI syntax, with JSON errors on stderr. Staging never
installs or activates fonts. Deliver and activate only the explicitly authorized
resources, then verify the target editor using the [font workflow](font-resources.md).

## Timeline authoring

For audio-based placement, see [`timeline.py sync`](audio.md#audio-based-media-alignment).

`skills/camtasia-project/scripts/timeline.py` adds file sources, copies a source
(with its transcription) from another project, sets the canvas and loudness
target, and places VMFile, AMFile and IMFile clips with timing, crop, scale and
position. Its module docstring, `source_entry`, `copy_source`, `new_clip` and
`place` own the spec, native defaults and refusal rules.

```bash
python3 -B "{camtasia_skill_root}/scripts/timeline.py" add-source "<project>" --media "<talk.mp4>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/timeline.py" copy-source "<project>" --from "<master project>" --source-id 1 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/timeline.py" place "<project>" --spec "<layout.json>" --output "<candidate.json>"
```

`add-source` needs `ffprobe`. A native save of an authored Mac 2027.0.2 project
changed only measured loudness/peak, renumbered IDs (sources from 1), the
duration label and thumbnail; read IDs again after a native save.
Geometry units are recorded in [the format map](project-format.md#geometry-and-animation).

### Ungroup and unstitch

```bash
python3 -B "{camtasia_skill_root}/scripts/timeline.py" ungroup "<project>" --clip-id 10 --output "<candidate.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/timeline.py" unstitch "<project>" --clip-id 12 --output "<candidate.tscproj>"
```

Both commands stage a candidate and report the retained child IDs in
`clipIds`. They move each child's start to the parent start plus its local
start, including the mirrored starts of linked A/V. Source clocks, effects,
animations and IDs on the children are preserved.

Ungroup uses the Group's root lane for its lowest occupied child lane and
inserts one lane immediately above it for each additional occupied child lane,
in child lane order. Unstitch keeps all contiguous segments on the original
lane. Both require the children to fit entirely within the parent and reach
its end. A stitched final segment extending beyond the visible parent is
refused as a right trim.

Select a top-level parent with scalar 1 and zero in-point. Remove parent
effects, behaviors, animation, transitions and non-neutral rendering
parameters first. Ungroup requires automatic Group sizing and refuses unmapped
Group attributes. Unstitch refuses unmapped stitched-parent attributes,
such as a hotspot. Both refuse non-neutral parent metadata, such as an applied theme. Both commands refuse unmapped parent keys.
Nested Groups and stitches, empty Groups and conflicting linked clocks are
refused. Ungroup also refuses non-default controls or metadata and
unknown keys on child lanes. The same lane restrictions apply to the root lane
when lifting multiple occupied child lanes.

Use the [validate, diff and apply workflow](#track-selectors-and-guarded-apply)
and verify the saved candidate against the original with a native roundtrip and
decoded video and audio comparisons. The JSON command reports
`nativeVerified: false`.

## Headless export

`skills/camtasia-project/scripts/export.py` renders a saved format-10 project to
MP4 through the verified app's bundled exporter, without the editor window.
Its module docstring, `settings`, `search_arguments`, `SUCCESS_CODES` and
`export` own the inputs, defaults, success detection and refusal rules.

```bash
python3 -B "{camtasia_skill_root}/scripts/export.py" "<project>" --output "<new.mp4>" [--font-handoff PATH] [--font-folder DIR ...] [--lut-folder DIR ...] [--start 12.5 --duration 30] [--width 1080 --height 1920]
```

Pass a saved format-10.0 project, the exact 2027 app via `--app` if it
differs from the default, and a new output path. Run `project.py validate`
for structural checks and compare the effect names from `project.py inspect`
with [`native_lua.py inventory`](#native-lua-authoring) before export.
The renderer silently drops unknown effect identifiers.

Use `--font-handoff` to [verify and render a staged handoff](font-resources.md#headless-export).
Combine it with repeatable `--font-folder` options for additional directories.
The export JSON reports the original additional font directories in `fontFolders`.

Preflight rejects missing or dangling timeline source IDs and missing
referenced files, including the supported absolute PNG dependencies of timeline
SVGs described in [bundles](bundles.md). Unreadable timeline SVGs also refuse.
Missing files for unused sources do not block export. Relative source paths
resolve from the project JSON's parent.

The wrapper publishes the temporary MP4 only after checking the exporter
status, production summary, stderr and nonempty output. See the
[export procedure](native-verification.md#native-adapter-procedure) for the
stdout and exit contract. `renderVerified` is always false. Decode the movie
and inspect frames, captions and audio before delivery. Native observations
are in [delivery](delivery.md#headless-mp4-export).

## Native Lua authoring

`skills/camtasia-project/scripts/native_lua.py` runs Camtasia's in-app Lua API
against one document: `construct` adds an effect, behavior or transition by
native name to a copy of the project without a template project. `split`,
`trim` and `stretch` edit the timing of a scene-0 top-level clip. `captions`
adds a native dynamic-caption display. `readback` compares Camtasia's loaded
view of every top-level clip with the JSON; `inventory` lists the build's
effects (with parameter limits and defaults), behaviors, transitions, canned
animations and caption styles; `frame` renders one PNG. Its module docstring,
`session`, `EDIT_OPS` and `READ_OPS` own the inputs, preconditions and refusal rules.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" construct "<project.tscproj>" --clip-id 6 --behavior fade --output "<candidate.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" construct "<project.tscproj>" --clip-id 6 --transition Fade --side right --duration 1/2 --output "<candidate.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" split "<project.tscproj>" --clip-id 6 --at 2 --output "<split.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" trim "<project.tscproj>" --clip-id 6 --start 1/2 --end 1 --output "<trimmed.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" stretch "<project.tscproj>" --clip-id 6 --factor 3/2 --output "<stretched.tscproj>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" readback "<project>"
python3 -B "{camtasia_skill_root}/scripts/native_lua.py" frame "<project>" --time 2.5 --output "<new.png>"
```

Use Camtasia Mac 2027.0.2 (build 2027.147, project format 10.0) on macOS
as the sole editor with agentic workflows enabled and no open
documents. Follow the [native Lua setup](native-lua.md#enabling-it).
Its three `defaults` writes, including
`ScriptExecutionPermission -int 2`, enable Lua from a cleared state without a
Script Execution Request; that section records the evidence. If a **Script
Execution Request** appears anyway, stop and record a residual. The agent must neither click the request nor ask someone
to click it. The operator may independently enable **Always allow script execution**
once as initial setup. Edit commands save and validate a new candidate. Pass a
`.tscproj` file and choose a new `.tscproj` beside it. Read IDs again
after the save. Their JSON report includes the candidate path and
hash, native result and validation. The
[Lua verification procedure](native-verification.md#native-adapter-procedure)
documents readback and frame outputs, exits and recovery. Preflight failure
removes the new copy. Once opening starts, a failure leaves the candidate in
place. Stop and [observe the operation](native-verification.md#serialized-native-work-and-stability)
before taking further action.
See the [timing edit contract](native-lua.md#timing-edits) for cut-specific
inputs and report fields.

## Source bundle staging

Use `scripts/bundles.py` — module contract, `inspect_bundle` and `stage_bundle` —
for complete-bundle copies and explicit source-bin file pulls. Stdout schema 1
owner `camtasia-bundles` reports live project/source/companion hashes, link kinds,
copy results and unresolved dependency limits. Reports are snapshots, not write
authority. The module contract owns selection, ownership, output collision,
link, resource and refusal behavior. Follow the [native relocation evidence](bundles.md)
for target-editor resolution and rendered checks.

```bash
python3 -B "{camtasia_skill_root}/scripts/bundles.py" inspect "<saved.cmproj>"
python3 -B "{camtasia_skill_root}/scripts/bundles.py" stage "<saved.cmproj>" --expected-sha256 "<inspected hash>" --copy-source 1 --copy-source 2 --output "<new.cmproj>"
```

Use the inspection's `projectSha256` for `--expected-sha256`. Select the actual
inspected source IDs after reviewing their reported SVG PNG dependencies. When
`svgDependenciesSha256` is non-null, also pass that value from the same inspection
as `--expected-svg-sha256`. If staging reports a mismatch, inspect and review the
dependencies again before retrying. The destination parent must exist.
Successful staging returns `nativeVerified: false`. Run the structural helper
and matching-editor save/reopen/relocation/export checks before delivery.

An editable Library `.assetproj` is a different document type from a full
`.tscproj`; do not apply the full-project helper/schema to it. The
[native Library contract](library.md) records its observed root fields, archive
companions, source-copy and insertion behavior. A successful source manifest
does not certify font packaging or identical audio at grouped asset endpoints.
Native Library/folder copies can hard-link asset JSON, thumbnails and media.
Matching hashes and separate directories do not establish independent files;
follow the Library contract before editing installed resources.

For full upstream-schema checks and the tested compatibility profile, use
`scripts/schema_audit.py` per [native verification](native-verification.md).
For backed-up editor save/reopen checks, use `scripts/native_roundtrip.py`.
Its structured result separates native save acceptance from rendered support.
The result identifies the selected editor and includes before/after native health,
structural validation and Lua `readback` with clip count and mismatches.
Pass `--schema` with the pinned schema to audit the saved JSON against the
exact-build profile. Without it, `schemaAudit` is null.
Use `open -a` for the matching build. If other documents are open, stop, change nothing and record the
open-documents state as a residual. Follow
the [native verification procedure](native-verification.md#serialized-native-work-and-stability)
and [adapter contract](native-verification.md#native-adapter-procedure) for
editor selection, inputs, outputs, exits, side effects and recovery.

## Transition JSON editing

A timeline transition donor for `--template-project` can come from [`native_lua.py donor --transition`](native-lua.md#native-donor-projects).

Use `scripts/transitions.py` to inspect root-track transitions, discover local
presets, construct transitions, patch an existing transition or remove it. Its module docstring and
`scripts/transition_presets.py` own the input/output contract, native defaults, duration
conversion and fit checks. Select endpoints by root clip ID, using wrapper IDs
for linked AV. Read [native transition evidence](transitions.md) for boundary
clocks, preroll behavior and rendering limits.

```bash
python3 -B "{camtasia_skill_root}/scripts/transitions.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" presets "<project>" --app "<matching-Camtasia.app>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" add "<project>" --app "<matching-Camtasia.app>" --name SnapShot --left-id 5 --right-id 8 --duration 1 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" add "<project>" --template-project "<same-build-project>" --template-index 0 --right-id 5 --duration 1 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" add-fade "<project>" --left-id 5 --right-id 8 --duration 1 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" set "<project>" --left-id 5 --right-id 8 --spec "<transition-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/transitions.py" remove "<project>" --left-id 5 --right-id 8 --output "<candidate.json>"
```

Omit one endpoint flag for an edge transition. A schema-version-one spec supplies
`duration` in displayed timeline seconds and/or `attributes` with existing scalar
controls in raw native units. For example,
`{"schema_version":1,"duration":2,"attributes":{"useVisualPreRoll":false}}`.
Inspection returns physical paths and native payloads. Edits return candidate
hashes, `changed`, `written` and `nativeVerified: false`; they stage a separate
file and preserve the original. Follow the ordinary diff/validate/apply and
native save/reopen/export workflow. Unknown combinations still require rendered
verification, including source-handle availability and audio behavior.

`presets` is read-only and returns internal names, English labels, definition
paths and complete scalar defaults; choose `--name` from that output. Installation
resources are read locally and shader code is neither executed nor copied. For
built-in presets without definition files, `inspect` a saved same-build project
and choose its zero-based transition inventory index with `--template-index`.
That route preserves the complete saved transition, including opaque fields and
custom attributes, while replacing endpoints and duration for the destination.
Neither route copies external resources. Keep any template resource dependencies
available and verify the candidate with `native_roundtrip.py` and `export.py`.

## Caption JSON editing

The [native donor command](native-lua.md#native-donor-projects) creates timeline transitions. `copy-block-transition` requires a saved dynamic-caption display as its template.

Use `skills/camtasia-project/scripts/captions.py` for plain closed cues, existing
plain and native RTF caption text, recognized source-word corrections, root or Group clock mapping/retiming,
global closed-caption style, explicit caption-scene sequencing, saved block-transition
selection and existing dynamic display controls.
Its module docstring, `RATE`, `root_clock`,
`point_frames`, `correction_edits`, `audio_offset`, `capacity`, `map_captions`, `mapped_holds`, `sequence_scenes`, `copy_block_transition` and `set_display`
own the clock, source, value, preservation and refusal contracts.
`DISPLAY_NUMBERS` and `set_display` own existing dynamic numeric controls,
including [block and word backgrounds](captions.md#dynamic-caption-backgrounds),
their saved units, range checks and preservation rules.
`CLOSED_STYLE_FIELDS`, `CLOSED_FONTS`, `closed_style_value` and `set_style` in
that script own global style inputs, field validation and preservation. Read
[captions](captions.md) before selecting an owner or parameter clock.
The same script's `rtf_characters`, `replace_rtf`, `correct_rtf`, `RTF_FORMAT`
and `RTF_CHARACTERS` own RTF parsing, supported controls, coordinates, style
inheritance and refusal rules. Use that contract for text-only native RTF;
a replacement `{"start":S,"end":E,"bold":true}` bolds that range (verified on 2027.0.2 for closed captions);
general document conversion and embedded content require another editor.

```bash
python3 -B "{camtasia_skill_root}/scripts/captions.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" map "<project>" --clip-id 3
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-cues "<project>" --clip-id 3 --spec "<cues.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-cues "<project>" --clip-id 3 --cues "<captions.srt>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-text "<project>" --clip-id 3 --spec "<corrections.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" rtf-text "<project>" --clip-id 3
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-rtf-text "<project>" --clip-id 3 --spec "<rtf-edits.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" correct-words "<project>" --source-id 1 --source-track 1 --spec "<word-corrections.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-transcription "<project>" --source-id 1 --source-track 1 --spec "<words.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" retime "<project>" --clip-id 3 --spec "<clock.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-display "<project>" --clip-id 6 --spec "<display.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" copy-block-transition "<project>" --clip-id 6 --template-project "<native-caption-project>" --template-clip-id 9 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" set-style "<project>" --spec "<style.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/captions.py" sequence-scenes "<project>" --spec "<scenes.json>" --output "<candidate.json>"
```

For [native dynamic-caption underline and strikethrough](captions.md#dynamic-caption-underline-and-strikethrough),
use `set-display` with `{"schema_version":1,"rich":{"underline":1,"strikethrough":1}}`.
Use zero to clear either decoration. Select the caption child inside a Group;
source words, other styles, reset data, clocks and ancestor geometry survive.
The script contract above owns build, value, range-normalization and refusal rules.

For [native dynamic-caption bold and italic](captions.md#dynamic-caption-bold-and-italic),
use `set-display` with `{"schema_version":1,"rich":{"fontWeight":700,"fontItalic":2}}`.
Use weight `400` and italic `0` to restore Regular; either field can be edited
independently. Camtasia 2027.0.2 block captions accept weight edits on the saved
`ABC` prefix run, which styles the whole display.
Select the caption child inside a Group. The script contract above owns the
existing-target requirements and refusal rules.

Inspection returns separate `closed`, `transcriptions`, `audioUses` and `displays` arrays
with physical paths and saved payloads, plus the global `captionAttributes`
object or null when absent. Select clip/source IDs and source-track
indices from inspection. `audioUses` supplies logical owner/physical audio IDs,
source selection, raw `sourceFileOffset`, raw clocks and nearest-first containers
without counting linked audio twice. Nonzero supported offsets add mapping
`audioFileOffsets`; the script anchors above own units and bounds. See the
[source-offset evidence](captions.md#audio-source-file-offsets) before using
nominal caption/word timing for a speech cut. This inventory does not certify an unfamiliar owner clock.
Native Add Caption/import supplies the closed parameter;
word correction requires actual saved recognition/transcription. Read the script
anchors above for supported builds, clocks, selectors, controls and refusals.
Top-level and subcommand help return a JSON envelope containing a help string.

Every edit spec has `schema_version: 1`. Closed cue authoring supplies `clock`
and `cues` containing start/end seconds and text, for example:
`{"schema_version":1,"clock":"media","cues":[{"start":0,"end":4,"text":"First café"}]}`.
An empty cue array clears captions. Authoring preserves global styles and enables
captions. Use the text-correction route when retaining opaque per-point data.

Use `--cues` in place of `--spec` to replace cues from a UTF-8 `.srt` or
`.vtt` file. Times use the global timeline clock and must fit the selected
clip's visible window on exact media ticks. Line breaks within cues survive.
The importer refuses cue markup, positioning, WebVTT NOTE/STYLE/REGION blocks,
invalid timestamps, empty cue text, and overlapping or unordered cues. A
zero-cue sidecar clears the selected clip's cues. Full-timeline sidecars can
round-trip at their exported millisecond precision when all cues fit one clip.
A partial sidecar starts at zero for the exported range. Align those times
with the destination timeline before importing.

Both correction commands take
`{"schema_version":1,"edits":[{"index":7,"expected":"useful","text":"HELPFUL"}]}`.
Indices identify existing occurrences. Corrections preserve point timing and
unrelated data; source-word edits affect every use of that source. Unsupported
RTF/styled values and stale occurrence selections produce input errors in those
plain-text commands. Use the separate RTF commands for supported native RTF cues.

`rtf-text` returns `cues` with existing point `index` and decoded visible `text`.
The RTF edit spec supplies the complete expected text and occurrence-specific
substring replacements, for example:
`{"schema_version":1,"edits":[{"index":0,"expected":"First café","replacements":[{"start":6,"end":10,"text":"COFFEE"}]}]}`.
Read the RTF anchors above before selecting ranges or relying on style inheritance.
Edits retain existing formatting controls, groups, untouched text, opaque point
fields, timings, global style and unrelated project data. They stage JSON only;
use `native_roundtrip.py` and inspect the MP4 from `export.py` for glyphs and layout.

Clock edits take
`{"schema_version":1,"start":1,"duration":3,"media_start":2,"scalar":"1/2"}`.
Start/duration/trim inputs use seconds; scalar is inverse speed. Retiming changes
owner clocks and retains source cue/word points. Timeline cue authoring requires
each complete cue inside the selected clip's visible window, including root trims.
Media-clock cues can remain outside that current visible window. Mapping returns source indices,
exact timeline ticks and rational seconds; empty mapped results are valid.

To map only closed cues, use `map --closed-only`. The same script's
`closed_clock`, `closed_interval`, `closed_source_tick`, `set_cues` and `retime`
own ancestry, cropping, inverse authoring and immediate-parent clock selection.
This mode returns `scope: "closed"` and ancestor IDs without source words.
Group-child retiming requires `"clock":"parent"` in the clock spec. Read
[Group closed-caption verification](captions.md#group-contained-closed-caption-clocks)
for native scope and audio-boundary limits. Default mapping also includes actual
recognized source words through Group ancestors. Its source-trim eligibility and
parent-crop behavior are verified in [Group source-word clocks](captions.md#group-source-word-and-dynamic-display-clocks).
`caption_context`, `placement_ticks` and `caption_lane_fit` in
`skills/camtasia-project/scripts/captions.py` own shared Group ancestry, signed
placement and lane/transition validation. Source retiming accepts recognized
Group audio without requiring a separate closed-cue parameter.

[Linked moving recording caption clocks](captions.md#linked-moving-recording-caption-clocks)
extend these commands to root and Group-contained recording wrappers/audio.
`validate_caption_clock` owns their selection and mirror checks. Recording
source data and cursor metadata survive timing edits. The same commands support
[moving recording stitched parents](captions.md#linked-moving-recording-stitched-captions).
[Recording holds](captions.md#moving-and-held-recording-captions) preserve silent
joins and parent cue ownership. Standalone frozen pictures use separate Caption
media for closed cues.

For [caption scenes](captions.md#sequencing-caption-scenes), stage
`sequence-scenes` before native opening. The spec has `schema_version: 1` and
`durations`, one rational-seconds value per stored scene in order, for example
`{"schema_version":1,"durations":[4,4]}`. The helper stages one timeline of native
scene Groups, preserving local clips, sources and lane controls. Read the script
contract above for supported scene fields, frame alignment and refusal cases.
Inspect the candidate's new Group/audio paths before global cue edits, parent-clock
retiming or display-bound edits. Original root lanes become Group children;
choose preservation selectors for the actual staged structure. This does not
rewrite marker/quiz/hotspot destination clocks. Keep the full bundle companions
and apply only to a saved, closed copy through the guarded project workflow.

For [mixed-source sequences](captions.md#mixed-source-caption-compositions), use a
native Group and map/edit its inspected caption children. `inspect` reports each
logical audio use with its physical audio ID and source/stream selection. Native
stitching remains under its same-source contract.

For same-source ordinary AV/audio or moving recording stitches, select the
`StitchedMedia` parent. Its closed parameter
supports text/cue edits, mapping and parent retiming. The same script's
`stitched_children` and `stitched_word_holds` own internal validation and virtual
word composition, including the measured native display-speed projection.
Stitched mapping returns `words` for nominal source-word timing and
`displayWords` for visible native highlights. Use `words` for speech cuts;
`displayWords` can differ at parent speed and can include projected onsets beyond
the consumed audio window. Both arrays retain original source indices/times and
add `stitchTime`, `sourceClipId`, `audioClipId`, `sourceId` and `sourceTrack`.
These distinguish a child's source onset from its position inside the parent.
Parent retiming retains every child; Group descendants still require an explicit
parent clock. Read [stitched caption verification](captions.md#ordinary-av-stitched-caption-clocks)
for native ownership, source skips, display-speed limits and the Group alternative.
[Audio-only stitch verification](captions.md#audio-only-stitched-caption-clocks)
adds plain audio children and exact subframe audio cuts. Their source and audio
clip IDs coincide; AV stitches retain separate logical and physical IDs. Native
frame-boundary delays remain distinct from the returned exact clock ticks.

A display spec supplies independent start/duration seconds, `definition` and/or
`rich` changes, for example:
`{"schema_version":1,"start":1,"duration":3,"definition":{"dynamic-caption-new-paragraph-for-each-sentence":1},"rich":{"fgColor":"(255,255,255,255)"}}`.
Select existing control names from the script's display contract. The native
placeholder, other rich ranges, default fonts and style IDs remain unchanged.
Group display bounds require `"clock":"parent"`; start/duration use the
immediate parent's clock and retain all ancestors. Source-word mapping does not
infer the independent display's binding or visibility. Read the Group verification
above before placing a display across container boundaries.
Verify physical fonts, fitting and actual word highlighting on the rendering host.

For native [character spacing and ligatures](captions.md#dynamic-caption-character-spacing-and-ligatures),
a display spec can supply `{"schema_version":1,"rich":{"kerning":"1/10"}}`.
`set_display` in `skills/camtasia-project/scripts/captions.py` checks full-placeholder
coverage. Preserve the saved units and confirm the resulting letter gaps,
line breaks and highlight timing in decoded frames from `export.py`.

A global style spec supplies a nonempty `style` object, for example:
`{"schema_version":1,"style":{"fontName":"Trebuchet MS","fontSize":48,"foregroundColor":[255,128,64,255],"backgroundColor":[32,48,96,128]}}`.
This project-wide edit takes no clip selector. It retains omitted style fields,
other global attributes, cue/RTF bodies, source transcription and independent
dynamic displays. It edits existing settings without constructing defaults.
Read the style anchors above for accepted fields, values and native scope, and
the [native global-style verification](captions.md#global-closed-caption-styling)
for opacity ownership, persistent glyph outlines and rendered-color limits.

Staging returns hashes, inventory, `changed`, `written` and
`nativeVerified: false`. Original projects and media remain unchanged. Follow
project validate/diff/apply and native save/reopen/export checks. Inspect actual
cue boundaries, clearing and highlighted words. MP4 uses burned-in text.
Smart Player CC delivery is out of scope.

## Annotation JSON editing

A callout donor for `--template-project` can come from [`native_lua.py donor --callout`](native-lua.md#native-donor-projects).

Use `skills/camtasia-project/scripts/annotations.py` for construction from a standalone native Callout,
Unicode text/rich properties, per-range styling, substring edits, timed rich-style
steps and existing static shape/text/region fields.
Its module docstring, `KINDS`, `NUMBERS`, `ENUMS`, `REGION_PARAMETERS`,
`KEYSTROKE_PARAMETERS`, `TEXT_LAYOUT_PARAMETERS`, `SKETCH_PARAMETERS`, `sketch_target`, `RICH_TYPES`, `static_runs`,
`uniform_runs`, `edit_rich_ranges`, `edit_text`, `EMPTY_STYLE_REQUIRED`,
`rich_step_frames`, `rich_source_time`, `set_rich_steps`, `clear_rich_steps` and
`add_annotation` own the build, selector,
value and preservation contracts.
Read [annotation definitions](advanced-features.md#text-callout-presets) and
[rich typography](quick-properties.md#text-and-rich-font-runs) before editing.

```bash
python3 -B "{camtasia_skill_root}/scripts/annotations.py" inspect "<template-project>"
python3 -B "{camtasia_skill_root}/scripts/annotations.py" add "<project>" --track 0:2 --new-clip-id 40 --template-project "<native-template>" --template-clip-id 7 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/annotations.py" set "<project>" --clip-id 40 --spec "<annotation-spec.json>" --output "<candidate.json>"
```

Construction uses an existing empty root lane in a single-scene destination.
Match the template's build, canvas and edit rate. Capture the Callout alone on
a root lane without lane parameters, effects, source references, hotspots, markers or
quizzes. The complete clip keeps its existing clock and modifiers; standalone
one-sided Fade companions remap to the requested fresh ID. Destination lane
parameters and visibility remain unchanged. No retiming or external resources
are copied. Add supported effects afterward with their dedicated helpers.

A schema-version-one edit spec supplies `text`, `rich` and/or `definition`:

```json
{"schema_version":1,"text":"Build → Buy","rich":{"fontSize":48,"fgColor":"(60,20,180,255)"},"definition":{"width":400,"horizontal-alignment":"left"}}
```

Name only existing fields and rich properties. Text changes without rich data
retain default fonts. Existing rich data must consist of one static frame of
unique full-string properties; replacement updates every end to the new UTF-8
byte length. Empty text has zero-byte ranges. Mixed, partial, unknown or animated
runs remain outside version 1. Native signed codes, value types,
opaque style IDs and default fonts survive. Shape/style identifiers are not
editable substitutes for full preset definitions. Numeric definition edits
retain static typed descriptors and refuse animated parameters.

The same route edits [native dynamic-caption alignment](captions.md#dynamic-caption-alignment):
`{"schema_version":1,"definition":{"horizontal-alignment":"right","vertical-alignment":"bottom"}}`.
Inspect the rendered position in the actual font; the native evidence records
font-dependent vertical shifts and preserves the independent caption box.

For [dynamic-caption reflow and explicit fitting](captions.md#dynamic-caption-box-reflow-and-explicit-fitting),
stage `{"schema_version":1,"definition":{"width":240,"height":160}}` with
this annotation route. Set an explicit font size through the
[dynamic display route](#caption-json-editing), for example
`{"schema_version":1,"rich":{"fontSize":32}}`. Native output verifies box-driven
wrapping, page capacity and explicit fitting, including a selected Group child.
In the 2027.0.2 export probe of a block dynamic caption, the native auto-fit and no-wrap flags did not change rendering; fit with explicit width and font size, then inspect complete rendered text and active-word highlights after changing layout.

Dynamic captions use this definition route for
[native line spacing](captions.md#dynamic-caption-line-spacing), for example
`{"schema_version":1,"definition":{"line-spacing":"3/2"}}`.
The annotation contract above owns accepted values and parameter forms. Verify
line gaps, complete text and word highlights in decoded frames from `export.py`.

Definition edits also expose the existing native text-layout switches:

```json
{"schema_version":1,"definition":{"resize-behavior":"resizeCallout","enable-ligatures":0}}
```

The helper contract above owns sizing choices and numeric flag values. Layout
edits preserve static or timed rich states and independent geometry. Read the
[native layout controls](annotation-rich-ranges.md#text-layout-switches) for
fitted versus saved font size, retained-box clipping and the observed ligature
limit. No font dependency or automatic full-text fitting guarantee is inferred.

Existing root or Group-contained remix text annotations also accept wrapping
and outline placement:

```json
{"schema_version":1,"definition":{"word-wrap":0,"text-stroke-alignment":2}}
```

The helper contract above owns choices, numeric flag types, owner restrictions
and static-parameter refusals. Read [wrapping and outline placement](annotation-rich-ranges.md#wrapping-and-outline-placement)
for resource-backed fields, retained hard newlines, fixed-box clipping, stroke
coverage and timed-rich/Group output comparisons. Layout edits preserve text,
rich states, fonts, geometry and ancestor payload.

The same definition route has [dynamic-caption outline checks](captions.md#dynamic-caption-outline-placement),
for example `{"schema_version":1,"definition":{"text-stroke-alignment":1,"text-stroke-width":2}}`.
Thick inside/center strokes can consume glyph fill and change caption reflow.
After increasing an outside outline in a Group, inspect parent clipping and use
the documented native resize workflow when its independent bounds are too small.

Existing region annotations also accept static definition edits, for example:

```json
{"schema_version":1,"definition":{"intensity":0.4,"blur-invert":1}}
```

The helper contract above owns the kind-specific fields, raw saved units and
refusals. Read the [native region controls](advanced-features.md#static-region-controls)
for UI precision, inversion, strength and color observations. Stage the candidate,
reopen it and inspect the requested region in native output.

Existing root or Group-contained keystroke callouts accept literal saved key strings and
native style/background/modifier-name fields. For an exercised compound edit:

```json
{"schema_version":1,"definition":{"keys":"⇧ ⌘ K","keyStyle":2,"width":192,"showKeyHint":1}}
```

The helper contract above owns choices, types and refusals. Read the
[native keystroke edits](advanced-features.md#static-keystroke-edits) before
changing keys or style; matching geometry is part of the requested layout.
Read [Group-contained editing](advanced-features.md#group-contained-keystroke-edits)
for ancestor preservation, native Group sizing and the independent composite control.
Inspect the complete chord in native output. Recorded keyboard events retain
their separate [recording-effect contract](cursors.md#recorded-keystrokes-and-active-windows).

Existing standalone or Group-contained Sketch Motion callouts accept `draw_time` in rational seconds
and definition stroke edits:

```json
{"schema_version":1,"draw_time":"5/2","definition":{"borderWidth":7,"borderColorRed":1,"borderColorGreen":"128/255","borderColorBlue":0}}
```

Inspection includes the saved `leftEdgeMods` separately from the definition.
The helper contract above owns supported clocks, modifier shape, native units
and refusals, including trimmed/speed-adjusted clips and creation of a trimmed-off
drawing companion. Read [Sketch Motion controls](advanced-features.md#sketch-motion-drawing-and-stroke-controls)
for the effective drawing duration, native reset/precision observations and
independent output checks. Read [Group and clip clocks](advanced-features.md#sketch-motion-group-and-clip-clocks)
for the selected child's local timing, native UI rounding and parent cropping.
Inspect drawing and ending Fade in the complete composite.

Version 2 adds `rich_ranges`, with `start`, exclusive `end` and `rich` changes
for each selected range. Offsets count Unicode code points in the resulting
text. For example, styling `café` in `Alpha café`:

```json
{"schema_version":2,"rich_ranges":[{"start":6,"end":10,"rich":{"fontWeight":700}}]}
```

Version 2 can edit existing mixed styles and apply a whole-property `rich`
change while retaining other partitions. Its exact range, replacement and
refusal contracts remain in the helper above. Read the independent
[native range controls](annotation-rich-ranges.md) before using mixed styles.

Version 3 adds `text_edits` for mixed-style substring replacement, insertion and
deletion. Each selection uses original Unicode code-point bounds, an exact
`expected` substring and replacement `text`. Nonempty replacements select an
original character's properties with `style_from`:

```json
{"schema_version":3,"text_edits":[{"start":6,"end":10,"expected":"café","text":"résumé","style_from":6}]}
```

Read the helper's original-coordinate, overlap, explicit empty-frame `text_style`
and post-edit range contracts before combining edits. Read the independent
[native text-edit controls](annotation-text-edits.md), including complete deletion
and reinsertion after reopening. Default font objects do not establish typing style.

Timed styles use separate commands and their own schema-1 spec:

| Command | Required inputs | Output and side effects |
| --- | --- | --- |
| `set-rich-steps PROJECT --clip-id ID --spec SPEC --output CANDIDATE` | Root or Group-contained remix annotation, optional initial rich/range changes, ordered timed steps | Separate candidate; replaces the complete rich-state sequence with cumulative discrete style points. Text, geometry, visual intervals, default fonts and all ancestor payload survive. |
| `clear-rich-steps PROJECT --clip-id ID --at SECONDS --output CANDIDATE` | Timed annotation and visible clip-relative selection time | Separate candidate; retains the complete effective style as one static zero-time frame. Independent movement and intervals survive. |

```json
{"schema_version":1,"initial":{"rich":{"fontSize":32}},"steps":[{"at":1,"rich":{"fontSize":64}},{"at":2,"rich_ranges":[{"start":2,"end":6,"rich":{"fontWeight":700}}]}]}
```

The helper contract above owns clock conversion, timing/order, existing-frame
validation and replacement behavior. These are discrete style changes. Read the
[native timed-style verification](annotation-rich-ranges.md#timed-rich-style-steps)
for Auto Animate's static result and the rendered source-clock controls.
The [Group verification](annotation-rich-ranges.md#group-contained-rich-style-steps)
covers child-local timing, parent cropping and independent continuous outlines.

Inspection reports declared fonts with `fontFilesVerified: false`. Resolve actual
fonts and glyph coverage on the rendering host. Staging reports hashes,
`changed`, `written` and `nativeVerified: false`. Follow ordinary project
validate/diff/apply, native save/reopen and output checks; inspect text fitting,
contrast, drawing/Fade phases and audio. A stored size can render smaller with
native auto-resize. Neither installed font names nor a valid candidate proves
cross-host dependency closure.

## Behavior JSON editing

A callout-owner behavior donor for `--template-project` can come from [`native_lua.py donor --behavior`](native-lua.md#native-donor-projects).

Use `skills/camtasia-project/scripts/behaviors.py` to construct a behavior from a
saved native template, edit existing phase timing/static parameters, bypass it,
or remove it. Its module docstring, `OWNERS`, `NAMES`, `PHASE_NAMES`, `PHASE_ATTRIBUTES`,
`TICK_ATTRIBUTES`, `behavior_owners`, `targets`, `reset_companions` and `attribute_value` own the
build, names, mixed-clock, selector and reset contracts. Read the
[native behavior evidence](behaviors.md) and applicable
[recording controls](behavior-recordings.md) before selecting a template.

```bash
python3 -B "{camtasia_skill_root}/scripts/behaviors.py" inspect "<template-project>"
python3 -B "{camtasia_skill_root}/scripts/behaviors.py" add "<project>" --clip-id 10 --behavior fade --template-project "<same-build-template>" --template-clip-id 40 --template-effect-token 7 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/behaviors.py" copy-phase "<project>" --clip-id 10 --behavior fade --phase center --effect-token 7 --template-project "<same-build-template>" --template-clip-id 40 --template-effect-token 2 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/behaviors.py" set "<project>" --clip-id 10 --behavior fade --effect-token 7 --spec "<behavior-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/behaviors.py" remove "<project>" --clip-id 10 --behavior fade --effect-token 7 --output "<candidate.json>"
```

The schema-version-one spec supplies `phases` and/or boolean `bypassed`.
Phase entries supply existing `attributes` and/or static scalar `parameters`.
For example:
`{"schema_version":1,"phases":{"in":{"attributes":{"suggestedDurationPerCharacter":3}}},"bypassed":false}`.
Timing inputs use rational seconds; the helper retains each field's native
clock. Parameter inputs use raw native units. It does not interpret UI speed
percentages or infer total per-character phase duration.

Inspection returns physical owners, payloads and optional stable `effectToken`
values; repeated names require a token. Construction preserves complete saved
phases and requires matching native owner kinds, linked layout and full clocks.
New linked copies receive fresh tokens. No external resource bytes are copied.
Root and Group-contained linked moving recordings support matching wrapper/video
behavior mirrors with recorded-audio preservation. Parent Group timing, geometry
and layer arrangements survive unchanged. Their first phase-duration edit retains the
native source/timeline reset distinction; existing native reset companions
survive. See the [linked recording evidence](behavior-recordings.md#root-linked-moving-recordings)
before selecting trim/speed clocks. Further linked forms retain separate contracts.

`copy-phase` selects `in`, `center` or `out` (UI During maps to `center`).
It copies one complete phase from the same outer behavior name, with matching
native owner kinds, linked layout, edit rate, complete owner clocks and behavior
outer interval. Style, timing, parameters, integer point frames and opaque phase
data replace together; an observed None template can clear a phase. The target's
other phases, identity/token, bypass, reset metadata and owner state survive.
Donor owner/effect metadata is not imported. See the
[native phase-copy contract](behaviors.md#copying-native-phase-styles).

Edits return a separate candidate, hashes, inventory, `changed`, `written` and
`nativeVerified: false`. Follow ordinary diff/validate/apply and native
save/reopen/export checks. Verify requested entry, center and exit behavior;
text glyph ordering and new parameter combinations retain their own checks.

## Visual-effect JSON editing

A callout-owner effect donor for `--template-project` can come from [`native_lua.py donor --effect`](native-lua.md#native-donor-projects).

Use `scripts/effects.py` for construction from a saved native template, existing
static scalar edits, bypass and removal. Its module docstring, `require_native`,
`EFFECT_TYPES`, `LINKED_RECORDING_TYPES`, `constructor_owners`, `add_effect`,
`owner_defaults` and `patch_parameter` own the
build, owner, parameter, reset and preservation contracts. Read the relevant
[native effect contract](advanced-features.md) before selecting a template.
[Recording-owner constructors](effect-recording-constructors.md) record native
construction, lifecycle, reset companions, complete frozen-effect copying and
root and Group-contained linked moving recordings with preserved recorded audio.
Construction/lifecycle preserve Group ancestors and complete child-source
payloads; Group retiming and the other feature helpers retain separate contracts.
The [linked frame-extension workflow](effect-recording-extensions.md) verifies
direct stitched parents and their separate unstitched holds on Mac 2026.2.5.

```bash
python3 -B "{camtasia_skill_root}/scripts/effects.py" inspect "<template-project>"
python3 -B "{camtasia_skill_root}/scripts/effects.py" add "<project>" --clip-id 10 --effect Sepia --template-project "<same-build-template>" --template-clip-id 40 --template-effect-token 7 --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/effects.py" set "<project>" --clip-id 10 --effect Sepia --effect-token 1 --spec "<effect-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/effects.py" remove "<project>" --clip-id 10 --effect Sepia --effect-token 1 --output "<candidate.json>"
```

Inspection returns physical owners, array positions and stable `effectToken`
values. Select a template by its native clip ID and effect name; use its token
for repeated names. Construction appends a fresh instance. Linked instances
receive a fresh stable token; direct instances preserve their native metadata
and may have no token. Preserve resource availability at the destination; the helper copies
references, not their files. Retimed effects need their feature-specific clock
contract. Construction preserves complete curves without changing their times.
Use `scripts/motion_paths.py` for Motion Path construction and its coupled clip
rotation; the generic constructor refuses `MediaPath`.

`set` accepts a schema-version-one spec, for example
`{"schema_version":1,"parameters":{"intensity":"1/2"},"bypassed":false}`.
Existing structured or animated controls are not flattened by scalar patches.
Edits stage a separate candidate and report hashes, `changed`, `written` and
`nativeVerified: false`. Follow diff/validate/apply and native verification for
the edited project. Existing preset rendering evidence does not establish a
new owner's geometry, resource closure or a new parameter combination.

## Visual-effect curve editing

Use `skills/camtasia-project/scripts/effect_curves.py` to inspect effects, replace
an existing typed double parameter's interval curve, or clear it to a
constant. Its module docstring, `OWNERS`, `selected`, `parameter_of` and
`edit_curve` own the build, descriptor, clock and interval contracts. Read the
[native effect-curve evidence](advanced-features.md#visual-effect-parameter-curves).
[Nonlinear verification](effect-nonlinear-curves.md) records native easing,
independent geometry, retimed linked/Group output and constant reconstruction.
[Recording-owner verification](effect-recording-curves.md) adds moving, frozen
and stitched-parent effect clocks, clearing and preserved cursor/child data,
plus root and Group-contained linked moving recordings with preserved recorded audio.
The [frame-extension controls](effect-recording-extensions.md) add a native
cross-join interval, complete template copying and clearing on a stitched parent.

```bash
python3 -B "{camtasia_skill_root}/scripts/effect_curves.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/effect_curves.py" set "<project>" --clip-id 10 --effect Sepia --effect-token 7 --parameter intensity --spec "<curve-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/effect_curves.py" clear "<project>" --clip-id 10 --effect Sepia --effect-token 7 --parameter intensity --value "1/2" --output "<candidate.json>"
```

The schema-version-one spec supplies `defaultValue` and `segments`. Each segment
has `start`, `end` and target `value` in raw native units. Example:
`{"schema_version":1,"defaultValue":0,"segments":[{"start":1,"end":2,"value":1},{"start":3,"end":4,"value":"1/4"}]}`.
Version 2 adds optional segment `easing`, with choices and interpolation ownership
defined by the compiler contract above. Example:
`{"schema_version":2,"defaultValue":0,"segments":[{"start":1,"end":2,"value":1,"easing":"spring"}]}`.
Times are rational clip-relative timeline seconds. The request replaces the
selected parameter's complete curve, including its initial value; other curves
and visual intervals survive. Clearing preserves intervals and descriptor data.
Native reopening may collapse the constant descriptor to a scalar; curve
commands require a typed native descriptor rather than inferring its kind.

Edits stage a separate candidate and report hashes, inventory, `changed`,
`written` and `nativeVerified: false`. Follow ordinary diff/validate/apply and
native save/reopen/export checks. Resource closure and a new parameter's units,
companions and rendered behavior remain separate verification obligations.
Use the dedicated Motion Path helper for its coupled position/rotation data.

## Color LUT JSON editing

Use `skills/camtasia-project/scripts/luts.py` for the existing `LutEffect` resource selector, intensity,
native ranges, bypass and edge easing. Its module docstring, `RANGE_CHOICES`,
`lookup_roots`, `resolve_resource`, `patch_double` and `patch_edge` own the
lookup, parameter and preservation contracts. Read [the LUT native evidence](advanced-features.md#color-lut-filters).

```bash
python3 -B "{camtasia_skill_root}/scripts/luts.py" resources --app "<matching-Camtasia.app>"
python3 -B "{camtasia_skill_root}/scripts/luts.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/luts.py" set "<project>" --clip-id 10 --effect-token 7 --spec "<lut-spec.json>" --app "<matching-Camtasia.app>" [--lut-folder DIR ...] --output "<candidate.json>"
```

The schema-version-one spec accepts `source`, `intensity`, `range`, `easeIn`,
`easeOut` and `bypassed`; provide at least one. Example:
`{"schema_version":1,"source":"Basic Black & White.cube","intensity":"1/2","range":"grey-shadows","easeIn":1,"easeOut":"3/2"}`.
Use an exact CUBE filename and supply `--app` when changing it. Lookup includes
the installed and user Color LUTs directories and any repeatable `--lut-folder`
directories. A custom CUBE stays in its source directory. Same-name or case
aliases with different hashes refuse. Pass the same custom folders to
[`export.py`](delivery.md#headless-mp4-export) to render the candidate.

Edits return a separate candidate, hashes, inventory, `changed`, `written` and
`nativeVerified: false`. A resource change also returns its filename, locations,
hash, finite-table audit and `closure: "selected-file-only"`; `resource: null`
means no resource audit was requested. The CUBE title does not replace the native
filename or original preset metadata. Audits do not establish native lookup,
resource portability or rendered processing. Follow the ordinary validation,
apply and native save/reopen/export workflow.

Existing curves survive resource/bypass/easing edits. Scalar intensity or range
patches refuse animated controls. Ease disabling retains existing native
zero-duration records; unrelated edge parameters and reset values stay intact.
Use the feature workflow for new keyframe shapes or effect-specific retiming.

## Animation JSON editing

Use `scripts/animations.py` to inspect curves or stage a coupled visual interval.
Its module docstring, `OWNERS`, `PROPERTIES`, `TEXT_OUTLINE`, `REMIX_STYLE`, `EASINGS`, `source_bounds`,
`edit_interval`, `remove_interval`, `interval_properties`, `definition_properties`
and `REMOVAL_DEFAULTS` own the build,
geometry fields, easing/removal owners, timing and preservation contract.
The [native animation reference](animations.md) records
the tested constructors, visual owners and source-position clocks.

| Command | Required inputs | Output and side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle or project JSON | Read-only physical owners, visual intervals, parameter curves and direct definition curves, including unfamiliar owners and discrete rich-text states. |
| `set-interval PROJECT --clip-id ID --spec SPEC --output CANDIDATE` | Verified visual-owner ID and schema-1/2 interval input | Separate candidate; adds or updates the interval and requested geometry/style targets. Missing geometry parameters require explicit initial values; definition fields must already exist. Linked IDs resolve to video; audio, wrapper, Group children and sources survive. |
| `ease-interval PROJECT --clip-id ID --start SECONDS --end SECONDS --easing CHOICE --output CANDIDATE` | Existing interval and easing choice | Separate candidate; updates the interval and matching geometry/style frames together. Other intervals and parameter-level interpolation survive. Unknown/effect-owned coupled curves require native investigation. |
| `remove-interval PROJECT --clip-id ID --start SECONDS --end SECONDS --output CANDIDATE` | Exact clip-relative bounds of the selected interval | Separate candidate; removes the interval and its coupled geometry/style frames, retaining initial values, other intervals, audio and sources. An already absent interval is a no-op without orphaned coupled frames. |

Example interval input:

```json
{
  "schema_version": 1,
  "start": 3,
  "end": 4,
  "values": {"scale0": 1.25, "scale1": 1.25},
  "initial": {"scale0": 1, "scale1": 1},
  "easing": "exponential"
}
```

Times use clip-relative timeline seconds. Existing initial values are preserved;
an input cannot implicitly replace them. Optional `parameterEasing` addresses
parameter-level interpolation separately from interval/frame easing. Subject
analysis and preset framing are not performed. The
[native axis contract](animations.md#additional-rotation-and-depth) records the
verified rotation/depth units and output. Other owner types, unobserved controls
and point-curve mutation remain outside this helper's verified scope. The
[ordinary point limits](animations.md#ordinary-geometry-point-limits) distinguish
native static-value folding from timed movement. Removal retains
parameter-level metadata and refuses unfamiliar or effect-owned coupling.

Schema 2 additionally accepts existing text-outline definition targets, with
optional geometry `values` in the same interval:

```json
{
  "schema_version": 2,
  "start": 1,
  "end": 2,
  "definition": {
    "text-stroke-width": 10,
    "text-stroke-color-red": 1,
    "text-stroke-color-green": 0.501960784313725,
    "text-stroke-color-alpha": 0.5
  },
  "easing": "linear"
}
```

Read [continuous text-outline intervals](animations.md#continuous-text-outline-intervals)
for native representation, Group/trim/speed clocks and remaining style limits.
Rich-text points remain separate from these continuous curves.

Schema 2 also accepts existing remix fill/stroke RGB and opacity fields, plus
shape `stroke-width`, through the same `definition` object. Use `opacity` for
fill/stroke channels and `alpha` for text outlines. Read
[continuous fill and shape-stroke intervals](animations.md#continuous-fill-and-shape-stroke-intervals)
for native values, combined text controls and scale companions.


Stdout uses schema 1, owner `camtasia-animations`, hashes and the physical
animation inventory. Staging reports `changed`, `written` and
`nativeVerified: false`. Errors are JSON on stderr; exit codes are 0 success,
1 input/I/O refusal and 2 CLI syntax. Use the ordinary diff, validation and guarded
apply workflow. The helper never opens Camtasia or writes the original project.

An empty `values` object in `set-interval` creates a native Custom marker without
target geometry. Optional easing is explicit; omission retains an existing
marker's setting or uses the new marker's native default representation.
`ease-interval` still requires an existing marker. Native reopening can rebuild
constant image-scale curves; see the [empty-marker evidence](animations.md#empty-custom-intervals).
Frozen recording and stitched owners use the same commands. Their distinct
clocks, native constant cursor-size companions and two-save reconstruction are
documented in [frozen and stitched owners](animations.md#frozen-and-stitched-owners).

## Created cursor path JSON editing

Use `skills/camtasia-project/scripts/cursor_paths.py` for existing native
`CursorPath.cursorLocation` point lists on root ordinary video or its linked AV
wrapper/video IDs, or complete path overrides on standalone moving recordings.
Its module docstring, `OWNERS`, `RECORDING_OWNERS`, `TIMINGS`, `selected`,
`curve_of`, `recording_target`, `recorded_frames` and shared
`motion_paths.point_frames` own selectors, exact source clocks, explicit
interpolation shapes, preservation and refusals. Read the
[native cursor controls](created-cursor-paths.md) before editing.

```bash
python3 -B "{camtasia_skill_root}/scripts/cursor_paths.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/cursor_paths.py" set-path "<project>" --clip-id 5 --spec "<cursor-path-spec.json>" --output "<candidate.json>"
```

For a root video without a path, use the
[non-UI Lua construction route](created-cursor-paths.md#lua-constructed-root-video)
to create the effect before running `set-path`.

A version-one spec supplies the complete explicit point list:

```json
{"schema_version":1,"points":[{"time":1,"position":[128,90,0]},{"time":2,"position":[512,270,0],"interpolation":{"bezier":[[320,90,0],[320,270,0],"eioe"]}}]}
```

Point times use clip-relative timeline seconds; positions and handles use the
unscaled source image plane. Supply new handles explicitly when changing points.
The helper preserves cursor image resources, clicks, smoothing, scale/opacity,
media transforms and audio. `set-path` requires an existing native effect.
Follow ordinary staging, diff/apply, native save/reopen and rendering checks.
Use the existing visual-effect workflow for its separate bypass/removal and
matching-template contract. Native resources still require the target host.

## Recorded cursor path JSON editing

Read the [recorded-path evidence](recorded-cursor-paths.md) before staging a
complete recording override or restoring its captured path. Use the cursor
helper contract above for selectors, points, clocks, preservation and refusals.

```bash
python3 -B "{camtasia_skill_root}/scripts/cursor_paths.py" set-recorded-path "<project>" --clip-id 3 --spec "<cursor-path-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/cursor_paths.py" restore-recorded-path "<project>" --clip-id 3 --output "<restored.json>"
```

The version-one point specification is shared with created paths. Supply the
entire desired list, including explicit handles, for every replacement. Restore
requires no spec; an absent override produces an identical no-op. Commands stage
separate candidates and never modify the TREC. Follow the project diff/validate/
apply workflow and verify native save/reopen and rendering before delivery.

All cursor helper reports use `schema_version: 2`, owner
`camtasia-cursor-paths`. Version-one fields keep their meanings; `recordings`
adds each physical recording's clip ID, type, document path and raw override
or null when absent. Inspection includes unsupported owners without promising
editability. Input specs remain version 1. Edit reports include hashes,
`changed`, `written` and `nativeVerified: false`. JSON diagnostics go to stderr;
exit 1 refuses input/I/O and exit 2 reports CLI syntax. `--help` is plaintext.

## Cursor click JSON editing

Use `skills/camtasia-project/scripts/cursor_clicks.py` for explicit click lists.
Its module docstring, `BUTTONS`, `spec_clicks`, `events`, `path_curve`,
`recorded_override` and the shared cursor-path selectors own input shapes,
owner/build boundaries, source clocks, anchor handling, preservation and refusals.
Read the [native click controls](cursor-click-authoring.md) before editing.

```bash
python3 -B "{camtasia_skill_root}/scripts/cursor_clicks.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/cursor_clicks.py" set-path-clicks "<project>" --clip-id 5 --spec "<click-spec.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/cursor_clicks.py" set-recorded-clicks "<project>" --clip-id 8 --spec "<click-spec.json>" --output "<candidate.json>"
```

The version-one spec supplies the entire desired authored list:

```json
{"schema_version":1,"clicks":[{"time":1,"button":"left"},{"time":2,"button":"right"}]}
```

Times use clip-relative timeline seconds. An empty `clicks` list clears the
selected authored events. Recording commands preserve captured deletion entries
and do not decode, erase or restore original TREC clicks. Generated commands
retain the source-zero anchor. Event authoring requires existing native path/
recording ownership; visible targets or click sound require their own native
effect and resources. The helper constructs no effect or source.

Stdout uses `schema_version: 1`, owner `camtasia-cursor-clicks`, hashes and
physical `paths`/`recordings` inventories with raw `cursorAction` payloads or
null when absent. Inspection includes unsupported owners without promising
editability. Edit reports add `output`, `changed`, `written` and
`nativeVerified: false`. JSON diagnostics go to stderr; exit 1 refuses input/I/O
and exit 2 reports CLI syntax. Top-level and subcommand `--help` return JSON
with the same owner/version, `ok: true` and a formatted `help` string.
Stage a separate candidate,
inspect its diff and validation, apply through the project helper, then verify
native save/reopen and rendered event frames before delivery.

## Motion Path JSON editing

[Root and Group-contained linked-recording controls](motion-path-linked-recordings.md)
add native 2026.2.5 construction, explicit points and the orientation/bypass
lifecycle with preserved recorded audio. Group-only ancestors, including nested
Groups, retain their clocks, bounds and bindings. Other containing forms retain
their own scope.

Use `scripts/motion_paths.py` for explicit point geometry. Its module docstring,
`TIMINGS`, `OWNERS`, `visual_targets`, `set_path`, `point_frames`, `set_bypass`
and `remove_path` own the native build, owner, constructor, interpolation,
clock, companion and preservation contracts. The
[Motion Path evidence](animations.md#motion-path-json-editing) records native
constructor, curve editing, retimed and orientation checks.

| Command | Inputs | Output and side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle or project JSON | Read-only physical path owners and saved effects. |
| `set-path PROJECT --clip-id ID --spec SPEC --output CANDIDATE` | Verified visual-owner ID and schema-1 points | Separate candidate; creates or replaces explicit points, optional handles/interpolation and Auto Orient. Linked mirrors change together; audio, sources, Group children, recorded cursor data, other effects and same-time opaque frame data survive. |
| `set-bypass PROJECT --clip-id ID --bypass\|--no-bypass --output CANDIDATE` | Existing path owner and requested switch | Separate candidate; changes the selected path's bypass and its verified orientation companion, including linked mirrors where present. Missing paths refuse. |
| `remove-path PROJECT --clip-id ID --output CANDIDATE` | Verified visual-owner ID | Separate candidate; removes the selected path and its known Auto Orient companion. Retains reset metadata, unrelated effects/tokens, geometry, audio and descendants. An absent path is a no-op. |

The spec requires `schema_version: 1` and a nonempty `points` array. Each entry
has rational clip-relative timeline `time`, three-coordinate `position`, and
optional `interpolation` in the module's supported native representation.
Optional `autoOrient` is boolean. Omitted orientation preserves the existing
control. Point-array replacement supports explicit insertion, deletion,
extension and handle changes; it does not calculate a spline split or infer
geometry from a menu/preset name. Supply every retained point and its intended
interpolation. Same-time opaque frame data and parameter metadata remain.
The [frozen/stitched path contract](animations.md#frozen-and-stitched-motion-paths)
records held-frame clock separation and orientation edits while bypassed.

Stdout uses schema 1, owner `camtasia-motion-paths`, hashes and path inventory.
Staging adds `changed`, `written` and `nativeVerified: false`. JSON diagnostics
use stderr; exit codes are 0 success, 1 input/I/O refusal and 2 CLI syntax.
Use the ordinary staged diff, validation and guarded apply workflow. Original
documents/media and the editor are not changed by these commands.

## Matte JSON editing

Use `scripts/mattes.py` to inspect and stage media or track mattes. Its module
docstring, `MODES`, `MEDIA_TYPES`, `LINKED_RECORDING_TYPES`,
`LINKED_RECORDING_CLOCK_FIELDS`, `media_targets`, `DEFAULT_EFFECT`, `patch_ease`, `edit_media`, `curve_parameter`,
`edit_intensity_curve`, `clear_intensity_curve`, `track_target` and `edit_composition`
own the build, constructors, control units, edge preservation and ownership
contract. The [native matte evidence](advanced-features.md#media-and-track-mattes)
records the difference between intensity, bypass and track-level masking.
[Recording-owner verification](matte-recording-owners.md) adds native moving,
frozen and stitched ownership, clocks and lifecycle controls, plus root and
Group-contained linked moving recordings with preserved recorded audio.
[Linked-recording frame extensions](matte-recording-owners.md#frame-extensions-of-linked-recordings)
retain a moving linked pair and silent hold under a single matte parent; native
unstitching restores their separate roots. Group ancestors retain their timing, geometry and track arrangement.
[Composition verification](matte-composition.md) compares media/track interactions
and Group/root scope against independent visual controls.

| Command | Required inputs | Output and side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle or JSON document | Read-only physical effect paths, clip IDs and track-matte paths/codes. |
| `set-media PROJECT --clip-id ID --output CANDIDATE` | Verified visual-owner ID and at least one control: `--mode`, `--intensity`, `--ease-in`, `--ease-out`, `--bypass` or `--no-bypass` | Separate full candidate; creates or updates a native Media Matte. `--mode none` removes that effect. Linked wrapper/video mirrors change together; audio, unrelated effects, visual content and opaque state survive. |
| `set-track PROJECT --track INDEX --mode MODE --output CANDIDATE [--group-id ID]` | Storage track index and mode, optional existing Group ID | Separate candidate; edits the selected root or Group track attribute without changing its media. |
| `set-composition PROJECT --spec SPEC --output CANDIDATE` | Schema-1 composition input; explicit media and track edits | One complete candidate after every edit passes. The compiler contract above owns fields, units, target uniqueness and preservation. |
| `set-intensity-curve PROJECT --clip-id ID --curve SPEC --output CANDIDATE` | Verified visual-owner ID and schema-1 or schema-2 curve input | Separate candidate; creates/replaces the intensity curve with source-clock conversion. Linked visual mirrors change together; audio and other animations survive. |
| `clear-intensity-curve PROJECT --clip-id ID --intensity VALUE --output CANDIDATE` | Existing matte owner and requested static intensity | Separate candidate; clears only intensity keyframes. Other parameter curves and visual animation intervals remain. |

Schema 1 stays linear. Schema 2 adds optional per-segment `easing`; the compiler
contract above owns accepted choices and saved codes. Existing visual intervals
keep their own easing; this command changes intensity only.
[Native nonlinear verification](matte-nonlinear-curves.md) records output behavior.

Curve input example:

```json
{
  "schema_version": 1,
  "defaultValue": 0,
  "segments": [
    {"start": "1/2", "end": "3/2", "value": 1},
    {"start": 2, "end": "11/4", "value": 0}
  ]
}
```

The input uses clip-relative timeline seconds. The helper owns source-position
conversion and accepted segment constraints. `set-media --intensity` refuses an
animated parameter; use the explicit clear command to replace it with a constant.
Native reopening can regenerate constant intensity companions for retained visual
intervals. That preserves static output and the other animations; see the linked
native evidence for the exact resave distinction.

Stdout uses schema 1, owner `camtasia-mattes`, source/candidate hashes and
inventory. Staging reports `changed`, `written` and `nativeVerified: false`.
Errors are JSON on stderr; exit codes are 0 success, 1 input/I/O refusal and
2 argument syntax. Outputs are exclusive or identical no-ops. Run the ordinary
project diff, validation and guarded apply workflow, then verify native output.

## Hotspot JSON editing

Use `scripts/hotspots.py` to inspect existing hotspots/marker identities and stage
full JSON candidates. The observed build, constructors, action mapping, supported
clip targets and timing constraints are owned by that script's module docstring,
`DEFAULT_HOTSPOT`, `ACTIONS`, `HOTSPOT_TYPES`, `hotspot_target` and `edit_hotspot`. The
[native hotspot evidence](advanced-features.md#interactive-hotspots) distinguishes
serialized acceptance from Smart Player behavior.

| Command | Required inputs | Output and side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle or project JSON | Read-only JSON with `projectSha256`, `hotspots` and `markers`. Marker entries retain logical owner ID, physical parameter owner ID, point time in ticks, label and JSON pointer. |
| `set PROJECT --clip-id ID --action ACTION --output CANDIDATE` | Unique clip ID and action-specific options | Separate full JSON candidate; report includes hashes, visual target pointer, resulting hotspot, `changed`, `written` and `nativeVerified: false`. Preserves unrelated content and inactive settings. |
| `remove PROJECT --clip-id ID --output CANDIDATE` | Unique clip ID | Separate full candidate with only the selected visual hotspot removed; removal is idempotent. |

Time targets take `--time SECONDS`; URL targets take `--url URL` and optionally
`--new-window` / `--no-new-window`. `--pause` / `--no-pause` controls end pausing.
Marker targets take `--marker-owner ID --marker-time SECONDS`. Use the logical
`ownerId` from inspection, not the label, list position or `parameterOwnerId`.
The script's `marker_global_ticks` resolves observed single-scene media and Group
clocks automatically, including the distinct held and stitched marker origins.
The [recording-owner evidence](hotspot-recording-owners.md) records native
ownership, trim/speed checks and a failed forward-reference roundtrip.
Other structures require `--marker-global-time SECONDS`
from native evidence. An explicit value must agree with an available verified
mapping. The [Group reopen finding](project-format.md#clock-domains) records a
native duration instability and the exercised content-preserving construction.

Stdout is JSON with `schema_version: 1` and owner `camtasia-hotspots`; errors are
JSON on stderr. Exit codes are 0 for success, 1 for input/I/O refusal and 2 for
argument syntax. The helper owns this report shape; readers must recheck the
input hash before applying a retained candidate. It never changes the source,
reads media, opens the editor or exports. An existing identical candidate is a
no-op; a different candidate or symlink at that path is refused.

Run the ordinary `project.py diff`, validation and guarded `apply` workflow on
the staged candidate. Staging does not establish native acceptance, valid nested
clock mapping, portable dependencies or working exported interactions.

## Quick Property JSON editing

Use `skills/camtasia-project/scripts/quick_properties.py` — its module docstring,
`bindings`, `set_bindings`, `set_value` and `link_rows` own the binding/value
contract. Media operations use `skills/camtasia-project/scripts/media_replacement.py`
— its module docstring, `REPLACEMENT_FIELDS`, `clean` and `replace_child` own the
constructor, preservation, fitting and clock contracts. The
[native Quick Property reference](quick-properties.md#helper-verification)
records editor verification and dependencies.

```bash
python3 -B "{camtasia_skill_root}/scripts/quick_properties.py" inspect "<project>"
python3 -B "{camtasia_skill_root}/scripts/quick_properties.py" bindings "<project>" --group-id ID --spec "<bindings.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/quick_properties.py" value "<project>" --group-id ID --index N --spec "<value.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/quick_properties.py" link "<project>" --group-id ID --index N --spec "<link.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/quick_properties.py" unlink "<project>" --group-id ID --index N --spec "<unlink.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/media_replacement.py" replace "<project>" --group-id ID --index N --source-clip-id ID --spec "<media.json>" --output "<candidate.json>"
python3 -B "{camtasia_skill_root}/scripts/media_replacement.py" clear "<project>" --group-id ID --index N --template-project "<native-clear-project>" --template-clip-id ID --spec "<media.json>" --output "<candidate.json>"
```

All specs carry `schema_version: 1`. Inspection returns Group paths, IDs, raw
`properties` arrays and descendant identities. Copy the inspected descriptor
into `expected`; stale selections refuse. Property indices are zero-based.

| Command | Spec fields after `schema_version` |
| --- | --- |
| `bindings` | `expected`: complete old property array; `properties`: complete desired array. Omitted rows are hidden without clearing content. |
| `value` | `expected`: selected entry; requested `text`, `rich`, `definition` or `color` value. |
| `link` / `unlink` | `expected`: complete old array; dynamic-color linking also takes an explicit `color` value. |
| `replace` / `clear` | `expected`: selected media entry. Replacement uses a saved donor clip in the same document; clear uses a native cleared-media template. |

Media operations change concrete picture/audio content and native replacement
metadata. Clearing or changing media kind can remove audio. Native theme
application and file imports remain separate editor operations; a stored mapping
alone does not apply a theme resource.

Both helpers emit JSON hashes, `changed`, `written`, Group inventories and
`nativeVerified: false`. Their owners are `camtasia-quick-properties` and
`camtasia-media-replacement`. Only a separate exclusive candidate is written;
an identical existing output is a no-op. Input projects, source entries and media
bytes remain unchanged. Exit codes: 0 success, 1 input/I/O refusal, 2 CLI syntax;
errors are JSON on stderr. Follow ordinary diff/validate/apply and native checks.

## Quiz JSON editing

Use `scripts/quizzes.py` for quiz inspection, authoring, retiming, owner transfer
and removal. Its module docstring, `validate_spec`, `QUESTION_TAGS`, `build_xml`,
`resolve_owner`, `move`, `point_from_global`, `validate_feedback` and `apply_feedback`
own the supported build, authoring fields, answer-key limits and preservation
contract. Quiz data remains native XML inside the staged project JSON.

| Command | Required inputs | Output and side effects |
| --- | --- | --- |
| `inspect PROJECT` | Bundle or project JSON | Read-only hash and quiz inventory, including owner path/ID, point ticks, names and question identities. |
| `upsert PROJECT --spec SPEC.json --time SECONDS --output CANDIDATE [--owner-id ID]` | Complete versioned quiz spec, exact owner-clock seconds, optional destination owner | Separate full candidate; adds the quiz or replaces its known question/answer lists and retimes it. Existing quizzes keep their owner by default; new quizzes default to the timeline. |
| `move PROJECT --quiz-id ID --owner-id ID --output CANDIDATE [--time SECONDS \| --global-time SECONDS]` | Existing quiz and destination owner | Preserves global position and the exact XML string by default; optional time chooses a different owner/global point. Requires no reconstructed question spec. |
| `remove PROJECT --quiz-id ID --output CANDIDATE` | Quiz identity from inspection | Separate candidate with the selected quiz removed; absent identity is a no-op. |

Authoring specs accept `schema_version: 1`, `2` or `3`, owner `camtasia-quiz-spec`, a positive
integer quiz `id`, `name` and `questions`. See the script's validation contract
for each question's fields. This is the helper's input format, not a replacement
Camtasia project schema. Known list entries omitted from the spec are removed;
reused identities retain unfamiliar native XML attributes/children. Choose new
question identities when changing kinds. Omitted root options preserve existing
values. Schema 2 adds per-question feedback patches; schema 1 remains readable
without that field. Omitted response fields and inactive destinations survive.
The module docstring owns the feedback input contract. Root feedback controls
viewer results; per-question feedback controls response text/actions. Marker
actions require a unique existing native `markerIdentifier` and resolve its
global clock without creating or moving the marker. Native quiz-count metadata
follows additions, transfers and removals.

Schema 3 adds optional survey grading inputs under explicit `graded: false`.
The module docstring owns missing-field defaults, inactive-key preservation,
explicit clearing and the Mac exporter's required stored choice key. Older
specs retain their validation contract. Enabling grading requires explicit keys.

Inspection's `ownerId` remains the physical parameter-owner ID. It is accepted
by `--owner-id`; a UnifiedMedia wrapper ID also selects its video child. Use
the timeline ID for unpinning. The plain `--time` value always uses the chosen
owner's parameter clock. `move` computes the inverse clock mapping for global
time and verifies it through the shared forward mapper. The script's
`VISUAL_TYPES` and mapping functions own supported constructors and exact-clock
limits. Unknown containers, multiple scene clocks, out-of-view points and
fractional owner ticks require a new native case; no clock fields are flattened.
The [frozen/stitched quiz evidence](quiz-recording-owners.md) records native
pin/unpin, source-frame separation, trim/speed and exported responses.

Stdout uses schema 1, owner `camtasia-quizzes`, hashes and the resulting quiz
inventory. Staging adds `changed`, `written` and `nativeVerified: false`; errors
are JSON on stderr. Exit codes are 0 success, 1 input/I/O refusal and 2 argument
syntax. Output is exclusive or an identical rerun. Source files/media are never
modified by this helper. Review the candidate with the ordinary diff/validation
and guarded apply workflow, then verify the native interactive output using
[the quiz evidence](advanced-features.md#quizzes-and-scorm).
