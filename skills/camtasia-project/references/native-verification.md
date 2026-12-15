# Native verification and schema compatibility

Select **Camtasia Mac 2027.0.2, build 2027.147, project format 10.0**.
Use the sole running editor’s absolute bundle path and a disposable project
with Mac authoring version `2027.0.2`. See the
[Mac 2027.0.2 native checks](mac-versions.md#mac-202702-native-checks) for the
native save, schema and render results on this build.

## Schema baseline

The pycamtasia schema is pinned to commit
`443a41e37cddb460c0aa6e046c951cb17f241bf3` and SHA-256
`e8df2fab865f9a42b953985c01a47bfc898da3641b50dc7d0af80af53794f08a`.
The auditor verifies those exact bytes. The [Mac 2027.0.2 profile](../assets/mac-2027.0.2-profile.json) applies the
format-10 corrections documented in the [Mac build guide](mac-versions.md)
to that exact authoring identity and format. A native 2027.0.2 save passed the
profile. Its raw upstream report still flags the known `transcriptionSet`
omission.

The format-10 correction set permits omitted Callout
`metadata`, as observed in the [Quick Property helper verification](quick-properties.md#helper-verification).
Present metadata retains its object type; other required fields and unknown
properties keep their original checks. Raw community errors remain visible.
The format-10 auditor permits omitted standalone Caption metadata, as saved inside
[nested closed-caption Groups](captions.md#group-contained-closed-caption-clocks).
`group_caption_schema_view` in `skills/camtasia-project/scripts/schema_audit.py`
owns the read-only Group-only ancestry exception. Root Caption metadata stays
required; present metadata still requires an object. Original documents and raw
community-schema checks retain their actual saved fields.

Historical Mac 2026.2.4 saves moved audio-owned closed cues from ordinary
AV/audio and moving-recording stitches into
`StitchedMedia.parameters.captions`; see [stitched captions](captions.md#ordinary-av-stitched-caption-clocks).
The format-10 profile replaces only that clip family's parameter-map reference
with a map admitting the existing strict caption-point schema at `captions`.
Other parameters retain the upstream parameter-map checks. The same script's
`audit` requires captioned stitches to pass the shared caption-owner predicate in
`stitched_children` in `skills/camtasia-project/scripts/captions.py`;
unverified child/source layouts produce native-compatibility errors. Stitches
without that caption parameter retain their existing audit behavior. Raw schema
failures, other clip families and original documents remain unchanged.

Native ordinary audio files also save `AMFile.parameters.captions`; see
[audio-only captions](captions.md#audio-only-stitched-caption-clocks). The same
profile admits the existing strict caption-point schema only at that owner's
`captions` property. Other parameters and recording-specific types retain their
upstream checks. The generic parameter map remains unchanged.

Resolve the loaded `camtasia-project` skill directory to an absolute path and
substitute it for `{camtasia_skill_root}`.

```bash
uv run --no-project --with jsonschema==4.26.0 python -B "{camtasia_skill_root}/scripts/schema_audit.py" fetch --out "<schema-cache.json>"
uv run --no-project --with jsonschema==4.26.0 python -B "{camtasia_skill_root}/scripts/schema_audit.py" check --schema "<schema-cache.json>" --profile mac-2027.0.2 "<project>"
```

Omit `--profile` to test strict upstream conformance. Output separates
`upstreamErrors`, corrected `errors`, and `nativeCompatibilityErrors`. Exit 0
means those checks pass. Exit 1 reports failure and exit 2 is invalid CLI usage.
`fetch` verifies the pinned hash and refuses a different file already occupying
the cache path.

## Serialized native work and stability

Run one native verification project at a time. Check free disk space and the
working directory size before staging each disposable batch. Run the read-only
preflight before native operations.

```bash
python3 -B "{camtasia_skill_root}/scripts/native_health.py"
```

Use the script's module contract for health criteria. On success, exit 0 writes
one JSON object to stdout with `ok` set to true, an empty `problems` list,
`thumbnailerPids`, `editorPids`, `editorProcesses`, `privacyService` and
`limits`. On preflight failure, exit 1 writes a `Native health:` diagnostic to
stderr and a JSON object on stdout with only `ok` set to false and `error`
containing the same diagnostic. Invalid arguments exit 2 with argparse output
on stderr. The success report also carries `dialogs`, the AXDialog and AXSheet
windows of the running editor (`subrole`, `title`, `text`).

Stop native work on a failed preflight. From a successful report, record the
owned editor PID and the privacy-service PID. Pass the first healthy privacy PID with `--expected-tcc-pid` on later
preflights in the same session. Check health again after each native operation.

On failure, observe any operation in progress. Stop further writes and preserve
the named backup, candidate, recovery files, export output and diagnostics.
For a stalled editor, collect a read-only process sample if available.
Run `native_health.py` to check editor and privacy-service health. Confirm
one matching editor. Use the AppleScript [document check](native-lua.md#document-commands)
to identify the sole open document when responsive. If other documents are open, close only the ones this task opened
(step 1 of the [adapter procedure](#native-adapter-procedure)). If any document this task did not open is open, stop,
change nothing and record the open-documents state as a residual (no non-UI route closes another person's documents).
Record a blocking prompt and use the [blocking document prompts probe](#blocking-document-prompts).

Once stable, use `project.py validate` on the candidate and `project.py diff`
with the backup first and candidate second. If the saved JSON is unreadable,
restage a new candidate from the preserved backup after investigation.

The save/reopen adapter records `nativeHealth.before` and
`nativeHealth.after`. A failed preflight leaves the candidate and backup
directory untouched. A failed post-save check names the retained backup.
Inspect that state before scheduling any additional editor work.

## Blocking document prompts

`native_health.py` reports blocking dialogs. While an editor runs, it reads the
editor's AXDialog and AXSheet windows through System Events (read-only, no
clicks or keys) and refuses with a `blockingDialog` problem that names the
window title and text. A System Events access denial or a 5-second timeout
is reported as its own problem (`systemEventsAccess`, `systemEventsTimeout`);
a timeout can mean a modal is blocking the editor. Treat any of these as a
stop. The check does not see dialogs of other apps or macOS consent prompts.
Native 2027.0.2 evidence covers the Project Recovered dialog
([record](https://github.com/jbaruch/agentic-camtasia/pull/165#issuecomment-7687609926));
attached-sheet detection has no native specimen yet.

Recovery, without answering the dialog:

1. Stop the editor by its recorded PID.
2. Move the task-owned AutoSave snapshot aside. Leave other AutoSave files alone.
3. Relaunch the exact editor with `open -a "<absolute-editor-app-path>"`.
4. Run `native_health.py` again and confirm no `blockingDialog` remains.

Never click, type into or otherwise answer the dialog. Withhold one source
from a disposable project. Check whether AppleScript document inspection and
Lua readback return or time out. Compare with the headless export result.
Preserve the backup and record any unresolved prompt.

## License status

Agents never refresh, reset or deactivate a Camtasia license. Camtasia Mac
2027.0.2 checks its license lease on every editor launch and renews it when it
is due, so `open -a` is the refresh. Read the status without secrets:

```bash
defaults read com.techsmith.camtasia userHasActivatedWithSubscription
LOG="$HOME/Library/Application Support/TechSmith/Camtasia/License/TSCLicensing-Info.log"
grep -aoE 'License Lease will expire in [0-9]+ hours|ShouldRefreshLease Leases are not expired' "$LOG" | tail -2
```

`1`, together with a lease line from the latest launch, means the editor is
activated. Report any other result to the operator with these two lines only.
Never print `.lic` files, the full logs or account details. The 2026-12-14
probe found the refresh check (`LeaseRefreshChecker`, 168-hour interval) in
the launch log, and the operator chose this route over a forced refresh.

## Native adapter procedure

Resolve `{camtasia_skill_root}` to the loaded skill's absolute directory.
Use a same-build Camtasia-saved reference or a Lua-authored reference saved
through AppleScript. Compare the separate candidate at the same seek points
and with matching export settings.

1. Prepare a closed, disposable candidate with resolved source paths. Start
   the exact editor using `open -a "<absolute-editor-app-path>"` if it is not
   already running. Use the sole editor with no other documents and complete
   the [Lua setup](native-lua.md#enabling-it). Run the read-only
   [health preflight](#serialized-native-work-and-stability) before closing
   any document. If any document this task did not open is open, stop, change
   nothing and record the open-documents state as a residual. Close each
   leftover document this task opened without saving.

   ```bash
   osascript "{camtasia_skill_root}/scripts/native_lua.applescript" discard-path "<absolute-owned-project-path>" "<absolute-editor-app-path>"
   ```

   Check health again after each close, then run the `empty` check below.
   If a prompt blocks automation, stop and record it as a residual with its
   smallest probe.
   Validate the `native_lua.applescript` document layer on the disposable
   candidate. Use its absolute path and the exact running app bundle.

   ```bash
   osascript "{camtasia_skill_root}/scripts/native_lua.applescript" empty "<absolute-candidate-path>" "<absolute-editor-app-path>"
   open -a "<absolute-editor-app-path>" "<absolute-candidate-path>"
   osascript "{camtasia_skill_root}/scripts/native_lua.applescript" check "<absolute-candidate-path>" "<absolute-editor-app-path>"
   osascript "{camtasia_skill_root}/scripts/native_lua.applescript" discard "<absolute-candidate-path>" "<absolute-editor-app-path>"
   osascript "{camtasia_skill_root}/scripts/native_lua.applescript" empty "<absolute-candidate-path>" "<absolute-editor-app-path>"
   ```

   Require exit 0 and the exact candidate path on stdout from each document
   command. The first and last commands confirm zero open documents, `check`
   confirms the only open document, and `discard` closes it without saving.
   To exercise `save`, repeat open and check on an authorized disposable copy,
   substitute `save` for `discard`, then verify the saved JSON and the empty
   document state. Follow the [document command failure contract](native-lua.md#document-commands)
   before retrying. Pass when the exact 2027 editor completes these operations
   via commands alone.

   For `adopt`, use the [template commands](advanced-features.md#create-a-project-from-a-template)
   on a disposable agent-created bundle. Require the new output path on
   stdout, an empty editor and unchanged staged project JSON. Verify that
   the output passes the native roundtrip below as a Mac 2027.0.2 save.
2. Validate `native_roundtrip.applescript` through the backed-up save/reopen adapter.

   ```bash
   python3 -B "{camtasia_skill_root}/scripts/native_roundtrip.py" "<candidate>" --editor-app "<absolute-editor-app-path>"
   ```

   To include the saved-project audit, use the pinned schema from the
   [schema baseline](#schema-baseline) and run this command instead.

   ```bash
   uv run --no-project --with jsonschema==4.26.0 python -B "{camtasia_skill_root}/scripts/native_roundtrip.py" "<candidate>" --editor-app "<absolute-editor-app-path>" --schema "<schema-cache.json>"
   ```

   The adapter takes a closed project or bundle and the running app path.
   It backs up the original JSON beside the project file and invokes the
   AppleScript for two open/save/close cycles. The AppleScript prints the
   supplied candidate path on success. The adapter prints one JSON report
   with `ok`, `saveReopen`, `backup`, before/after hashes, editor, health and
   structural validation. Require exit 0, `ok: true`, `saveReopen: true`, the
   original-byte backup and the exact 2027 editor, with both cycles completed
   without UI interaction. Check the saved JSON for repairs, source-path
   changes or altered feature data. Read clip IDs again after saving.

   After structural validation passes, the adapter reopens the saved candidate
   for read-only Lua comparison against the original JSON. Confirm
   `readback.clips` matches the original top-level clip count and
   `readback.mismatches` is empty. Readback checks lanes, timing, scalar
   geometry and counts of effects and visual animations. Only failed
   post-save validation returns a null clip count and an empty mismatch list.
   With `--schema`, require `schemaAudit.ok: true` for the saved JSON against
   the exact-build profile. Without it, `schemaAudit` is null. Unknown effect
   identifiers can survive readback and disappear at export.

   Exit 1 reports failed validation, readback, audit or invocation. Mismatches
   and audit failures retain `saveReopen: true`. For invocation errors,
   stdout carries `ok: false` and `error`, and stderr provides diagnostics.
   Correct structural and editor preflight errors. Preserve any named backup
   and follow the recovery procedure after a timeout or native failure.
   Exit 2 indicates invalid CLI arguments.
3. Validate Lua execution through CamtasiaMCP, which invokes
   `Camtasia --run-lua SCRIPT`. Use the closed saved candidate and the exact
   app. Give each frame a new PNG path. Replace the example `--time` value
   with a seek point inside the timeline, in seconds or rational seconds.

   ```bash
   python3 -B "{camtasia_skill_root}/scripts/native_lua.py" readback "<candidate>" --editor-app "<absolute-editor-app-path>"
   python3 -B "{camtasia_skill_root}/scripts/native_lua.py" frame "<candidate>" --time 2.5 --output "<new.png>" --editor-app "<absolute-editor-app-path>"
   ```

   Both commands open the project, run Lua, then close without saving.
   Stdout is one JSON report per completed command, with `ok`, editor and
   project identity, plus clip count and `mismatches` for readback or output
   path and ticks for frame. Frame publishes the requested PNG. Exit 1 with
   a stdout report indicates readback mismatches. Operational failures exit 1
   with a JSON diagnostic on stderr. Exit 2 indicates invalid CLI arguments.
   Investigate mismatches against saved JSON, choose a fresh path for output
   collisions and follow the recovery procedure for native failures. Record
   an unanswered script request as a residual.

   Pass when both commands exit 0 on the exact 2027 editor without approval
   prompts or UI interaction, readback has an empty `mismatches` list and each
   PNG is readable. Compare frames at changed boundaries and animation
   endpoints with the reference. Use saved JSON and output probes for
   properties outside top-level readback.
4. Validate CLExporter through the headless export wrapper. Use a saved
   format-10.0 candidate, the exact app bundle and a new MP4 path with an
   existing parent directory. Inspect the streams and decode picture and audio.

   ```bash
   python3 -B "{camtasia_skill_root}/scripts/export.py" "<candidate>" --app "<absolute-editor-app-path>" --output "<new.mp4>"
   ffprobe -v error -show_format -show_streams -of json "<new.mp4>"
   ffmpeg -nostdin -v error -xerror -i "<new.mp4>" -map 0:v:0 -map '0:a?' -f null -
   ```

   The wrapper renders in a temporary sibling directory and publishes the
   MP4 on success. It leaves the project, source media and app untouched. Exit 0 prints one JSON report with app identity, settings,
   project and output hashes, output path and byte count, exporter exit and
   timing. Exit 1 reports refusal, I/O error or timeout as JSON on stderr.
   Correct the input, app, font folder or output path indicated by the diagnostic and use
   the recovery procedure after a timeout. Exit 2 reports invalid CLI usage
   as JSON on stderr.

   On Mac 2027.0.2 (2027.147), CLExporter returned exit 3 and produced
   decodable MP4s for a valid control, a missing source rendered black and
   an unknown effect silently dropped. The [wrapper](helper.md#headless-export)
   checks timeline sources and rejects the missing source's
   `No such file or directory` diagnostic on stderr. Compare saved effect
   names with the same build's native inventory before rendering.

   Pass when the exact 2027 app's CLExporter completes without UI interaction,
   the resulting MP4 decodes without errors and stream inspection shows the
   expected duration, dimensions and streams. Check audio
   presence against the project and compare the decoded frames and affected
   audio with the same-build reference. Record refusals, mismatches and any
   pending verification. Interactive player behavior is out of scope and
   unverifiable.

The platform-bound testing carve-out applies to live Camtasia execution of
`native_lua.applescript` (step 1), `native_roundtrip.applescript` (step 2),
CamtasiaMCP/`Camtasia --run-lua` (step 3) and CLExporter (step 4). The
Python adapters' boundary behavior is unit-tested. Save/reopen and export
report `renderVerified: false`. Use the decoded output checks for picture
and audio evidence.

## Historical schema observations

These Mac 2025.0.3 / format-9 results record the origin of earlier compatibility
corrections as non-executable historical evidence. The current profile is
`mac-2027.0.2`.

| Upstream constraint | Observed native result | Profile correction |
| --- | --- | --- |
| Root requires `sourceBin` | A saved empty project omits that key. | Make that key optional; source references still require semantic validation. |
| Timeline rejects `metadata` | Historical saves carry recording-dimension metadata. | Admit an object-valued timeline metadata property. |
| Ordinary-effect enum omits `Border` | Native saves retain `Border`; export accepts the project. The full-canvas probe does not expose an outer outline. | Add the saved identifier to that enum; test visible border geometry separately. |
| Ordinary-effect enum omits `Colorize` | Native saves retain `Colorize`; an export renders the color change. | Add the identifier to that enum. |
| Media union omits `Caption` | Dedicated SRT import creates a standalone `Caption` node with `parameters.captionData`; saved output renders both cues. | Add a strict branch for the observed unstyled point-caption clip. |
| Callout-kind enum omits `TypeWinPixelate` and `TypeWinHighlighter` | Native annotation presets save and render pixelation and highlighting. | Add the two observed kind identifiers. |
| Ordinary-effect enum omits `CursorPath`, `CursorHilight`, `ChromaKey`, and `DeviceFrameEffect` | Earlier native saves retained these identifiers; inspected native exports show cursor motion/highlight, corrected keying, and a desktop device frame. | Add those identifiers without relaxing other effect constraints. |
| Added `Caption` branch initially admitted numeric scalars only | A trimmed, 2× native caption save retains scalar `"1/2"`; native SRT export confirms its time mapping. | Admit positive integer-ratio strings as well as positive numbers; reject zero denominators and nonpositive values. |
| Ordinary-effect enum omits `BlurRegion`, `Tonal`, `FreezeRegion`, `Pixelate`, `MediaPath`, `Sketch`, `Reflection`, and `Sepia` | Native preset application, save/reopen, and inspected exports establish region blur/freeze, tint, mosaic, motion path, outlines, reflection, and sepia. | Add those exact identifiers; preserve other effect constraints. See [effect contracts](advanced-features.md#region-color-and-movement-effects). |

## Findings that structural conformance misses

These Mac 2025/2026 probes are non-executable historical evidence of known
failure shapes. Confirm feature behavior on the supported build using the
commands above.

**Later scene entries can be discarded on save.** The exact-build
[caption-scene contract](captions.md#sequencing-caption-scenes) records the
observed loss, its native-compatibility guard and the explicit Group-based
sequencing workflow. A schema-valid scene array is not preservation evidence.

**Positive-time matte points can fail native parsing.** Mac 2026.2.4 format 10
accepts the community-schema shape for linear Media Matte intensity frames with
equal positive `time`/`endTime` and zero duration, then refuses native opening
with `Invalid KeyFrame operation`. The helper rejects this reproduced shape;
[nonlinear interval verification](matte-nonlinear-curves.md) records the accepted
positive-duration alternative and independent output checks.

**Ordinary geometry points can collapse to static values.** The format-10 Mac
2026.2.4 `VMFile` translation0/1 controls accept zero-duration double keyframes
under the schema, then fold them into static or initial values in native saves.
An animation marker alone does not turn those points into timed movement.
The [point-limit investigation](animations.md#ordinary-geometry-point-limits)
has four controlled shapes, two decoded-identical exports, measured frame
bounds and stable reconstruction. For supported projects, validation warns
without changing the input. The interval helper refuses ambiguous point-shaped
curves.

**Duplicate sibling track indices can prevent native opening.** A format-10
Mac 2026.2.4 fixture copied `trackIndex: 2` into two additional scene lanes.
Schema and earlier structural checks passed, but native opening stalled while
handling a corrupt project. The retained sample includes a cloud-path lookup;
that stack does not establish a cloud-service fault. A copied fixture differing
only at those two index fields opened and saved normally. For supported
projects, the helper rejects duplicate present integer indices within each
scene or Group's sibling tracks.
It does not infer contiguous indices or compare different parent containers.

**A valid list of overlays can still collide on a native lane.** A format-10
Mac 2026.2.4 vertical candidate passed the community schema/profile and core
structural checks, then failed native opening with `Collision exception.`
Concurrent panels and labels had shared scene lanes. Separate lanes resolved
the failure; the corrected project has two fresh-process exports with identical
decoded video/audio. The helper checks for that collision in supported
projects. See [helper scope](helper.md). Caption color precedence and the
separate frozen-highlight export finding are in [captions](captions.md#longer-vertical-edits-and-export-checks).

**A behavior payload can crash the native parser while passing the schema.**
The original generated `pulsating` phase had a static double `scale` default
plus a redundant point keyframe at zero. The crash stack reached
`AnimationTrack::mutex` from `readBehaviorParameterList`. Removing that
redundant keyframe allowed the same corpus to save. The project helper rejects
the reproduced shape on supported projects before a write. The schema-audit helper
includes that semantic guard as a separate result.

**Saving a document does not establish rendering support.** A ten-preset
behavior probe saved through Camtasia, then produced its “contains unsupported
features” warning at export. The extra `flyOut`, `emphasize`, and `jiggle`
identifiers each produced that warning in independent native open probes and
remain outside the compatibility overlay. The schema-listed set
`reveal`, `sliding`, `fade`, `flyIn`, `popUp`, `pulsating`, and `shifting`
exported through the native renderer after the keyframe correction.

**Behavior acceptance is not correct phase timing.** Lengthening each generated
text clip to eight seconds left the community effect's duration at 0.8 seconds;
Reveal remained invisible and Sliding disappeared early. The native Reveal
serialized `start: 0`, a duration of eight seconds, different in/out type values,
and an actual Reveal center phase. That native control rendered visible text.
A second seven-label comparison used the native Reveal phases and matched each
effect's start/duration to its clip-local interval. All seven labels were visible
in inspected middle frames, with samples near entry and exit also checked.
Clone native behavior phases and preserve their clock and duration relationship;
changing only a containing clip's length does not retime its behavior safely.

**A generic image clip is not a native freeze-frame constructor.** The tested
community freeze helper placed a held `IMFile` against a video source and
overlapped the original clip. Camtasia refused that project with OSStatus -19.
The replacement uses an extracted PNG, its image-source definition, and
non-overlapping left/hold/right intervals. That replacement saved and exported
through Camtasia. Preserve original video and audio offsets around the hold.

**Native saves can mirror visual effects on linked media.** Several probes
started with an effect on a `UnifiedMedia.video` child; the editor saved the
effect on both the wrapper and the child. Compare the native feature and its
rendered result; do not deduplicate those nodes by effect-name counts.

**Constructor defaults need output checks.** The tested community
`ColorAdjustment` constructor serialized contrast zero and exported a flat gray
frame, rather than the intended saturation-only change. Do not treat its
successful save/export as proof of neutral defaults. Obtain same-build native
parameters before synthesizing a color adjustment. A follow-up with contrast
1.0 and saturation 0.2 saved, reopened, and exported the expected desaturated
picture on this build; the original constructor's contrast 0.0 was not neutral.
Its keyframe convenience method also initialized animated scale and opacity to
zero, making the transform probe invisible before the later opacity keyframe.
Set defaults from the intended initial state rather than accepting that method's
generic numeric zero.
A corrected initial scale/opacity of 1.0 exported a visible start, zoom, pan,
and later fade; endpoint frames were inspected.

**Caption convenience methods may create ordinary text.** The tested
`timeline.add_caption` created `Callout` nodes without a caption modifier.
That probe establishes text overlays, not imported closed captions, native
transcription, or word-highlighting support.
A separate native Add Caption probe produced a `caption` parameter on the
linked `AMFile`. Two texts with a four-second boundary saved and exported as
native burned-in captions. The caption reference records the actual paths and
clock observation. A subsequent dedicated SRT import produced a standalone
`Caption` clip with `parameters.captionData`, rather than the audio-child path.
Its two cues saved and rendered the expected texts at two and six seconds.

**An exported effect can be outside the visible canvas.** Full-canvas border
and shadow probes exported, but their inspected frames did not expose the outer
effect. Scale the subject inside a contrasting canvas before claiming visible
border/shadow behavior. The annotation probe also clipped part of its Unicode
string; a saved text value is not proof that the entire string is visible.
An inset subject subsequently exported with a visible red border and passed
two native save/close cycles. A black shadow against a black canvas remains an
inadequate visibility probe even when the subject is inset.
A white-background follow-up exported a visible soft shadow.

**Motion blur needs a moving control.** The initial stationary probe proved
renderer acceptance only. Adding the native `MotionBlur` effect at intensity
1.0 to the corrected transform probe produced visibly softer, smeared moving
edges at 1.4 seconds than the matching export without the effect. Preserve
the initial scale and opacity so an invisible subject cannot masquerade as blur.

**A matte needs actual alpha content.** Changing an empty text callout's shape
identifier to an ellipse without fill properties produced black output through
the alpha matte. The installed native ellipse preset specifies `fill-color` and
`fill-style`; the shape identifier alone does not establish an opaque fill.
Adding those native fill properties produced a circular matte in an inspected
native export.

**Rich-text ranges use a different unit from Python string length.** The
exercised `Unicode: café — 日本語` callout has 19 characters and 28 UTF-8 bytes.
The community constructor's range end of 19 omitted the Japanese suffix even
after changing to an installed CJK font. Changing only the rich-text range ends
to 28 rendered the complete string. See the caption reference for the exact
locations and the helper's advisory coverage check.

**Confirm the timeline before export.** One native session displayed the
candidate name while retaining a mismatched one-minute placeholder state. Its
movie was quarantined as failed evidence. Reopening the saved candidate through
the editor and checking the source, tracks, duration, and preview produced the
correct eight-second color-adjustment output. A title or scripting document URL
alone does not establish which visible content the renderer will use.

**The scripting dictionary includes unreliable hidden commands.** Reading
the advertised project width failed with an AppleEvent handler error; adding
media through an empty track's hidden scripting handler crashed in
`NSScriptCommand`. Use the documented adapters for standard document operations. They verify
the document path before saving.

## Probe coverage

The following Mac 2025/2026 investigations are non-executable historical
evidence. See the linked feature contracts for their specific serialization and rendering findings.

Mac 2026.2.4 Lottie import and per-clip recoloring have two independent native
pairs with identical complete decoded streams and fifteen inspected native frames
beside background controls. A fresh-process baseline uses only bundled source
bytes with the original import path absent. The raw pinned schema and existing
exact-build profile both pass without changes. [Lottie](lottie.md) records the
source/clip clocks, native static-parameter collapse, per-instance reset metadata,
color-channel observations, and the boundary between shape closure and external
image/font dependencies. A third pair verifies automatic grouped color Quick
Properties, retaining child bindings and exact decoded parity with the ungrouped
output. Four more grouped frames are inspected beside ungrouped references.
The subsequent [color Quick Property lifecycle](quick-properties.md) has fifteen
native captures, a two-minute independent native pair with identical decoded
streams, and 45 inspected frames. Strict comparisons retain the explicit native
75-clip ID/reference map and duration-label update while preserving all other
payload, sources and audio. Both raw/profile schema checks pass unchanged.

Text/typography Quick Properties add 23 native captures and a 184-second
independent export pair with identical complete decoded video/audio. All 46
native visible/post-end frames are inspected beside repeated controls. Integer
child bindings, UTF-8 byte ranges, rich-run style codes, default-font preservation,
alignment, overall Callout opacity, text stroke and spacing/fitting are retained
under strict payload checks. Native saves permute the demonstrated unique eight
rich-property entries; comparison retains every entry field and refuses to
normalize unknown/mixed/duplicate sets. The size combo's uncommitted display
is retained as a separate negative diagnostic. Both schema checks pass unchanged.
Physical font-file identity and media replacement require separate cases;
see [the text contract](quick-properties.md#text-group-constructor).

A second 23-case text lifecycle establishes font-theme application and linking,
with another 184-second independent native pair and 46 inspected frames. It
captures the five-property rich-run form, both font resources and all five text
color resources, first-text/second-font precedence during linking, shared edits,
unlink, remove/re-add, independent remapping and the second appearance control.
Native payload comparison preserves all fields and remaps integer child bindings
with 138 storage-order clip nodes. Expected white-on-white and dark-on-dark
states are recorded beside later visible contrast states. Raw/profile schema
passes unchanged. Exact synthetic theme files are archived after normal Quit,
with preexisting user bytes unchanged; the [linked-text contract](quick-properties.md#two-text-constructor-and-font-themes)
retains dependency and physical-font limits.

The [media Quick Property contract](media-quick-properties.md) adds three initial
constructors and seven lifecycle captures, a 56-second independent native pair,
14 inspected frames and 28 audio windows. Both complete decoded streams match.
The native source switch includes both AV children, while clear creates a
transparent Callout and removes audio. Source restoration, property visibility,
re-add and unapplied Logo mapping retain their observed owners. Strict resave
permits only demonstrated static-descriptor collapse and cleared-box default
addition. Both bundled source hashes and all other payload remain checked;
raw/profile schema passes unchanged. Nine additional applied Logo/image states
have a 72-second pair and a third fresh-process render with the original theme
paths absent. All complete decoded outputs match; 18 frames and 36 audio windows
verify image fitting, clear/restore, visibility and image-to-AV replacement.
Temporary owned theme copies are archived with preexisting user bytes intact.
Fifteen two-AV link/unlink/independent-edit states add a two-minute native pair
with identical complete decoded streams, 30 inspected frames and 60 both-channel
audio windows. Integer bindings track native ID reallocation during clear/restore.
Picture references retain the earlier verified native source-color interpretation;
raw source pixel equality is not asserted. Fifteen mixed image/AV states add
another two-minute pair with matching complete decoded streams, 30 inspected
frames and 60 audio windows. Image fits remain square; AV fits the original wide
boxes. Relinking with an unmapped second entry removes the first mapping. Exact
incidental Group movement is retained in captures and explicitly reset in the
comparison sequence. Ten trimmed/styled states and eight direct controls add a 72-second pair,
36 inspected native frames and 72 audio windows. Source replacement resets the
old trim; clear/restore loses audio gain while retaining Colorize/opacity. The
format-10 profile adds the observed Colorize identifier missing upstream.
Ten short/portrait/wide states and three direct controls add a 52-second pair,
52 inspected native frames and 104 audio windows. Short AV clamps to two seconds
inside a retained four-second Group; late output is black and silent. Longer
replacement and clear restore the remembered four-second duration. Native aspect
fit and distinct track/audio sample clocks remain checked. Both imports recover
their saved autosave sources after the same sampled import stall; neither import
is repeated. Both original input paths are absent during exports after restart,
and all four bundled sources remain byte-identical. No new schema correction is needed.

The earlier Mac 2025.0.3 session exercised native empty and imported-media saves; linked AV;
annotations with Unicode text; audio envelopes; visual transforms and opacity;
transitions; nested groups; placeholders; speed changes; and a
real-image freeze. Effect probes cover borders, rounding, color adjustment,
colorization, blend mode, shadow, glow, matte, motion blur, and spotlight.
Text-overlay captions are distinct from native imported closed captions and
source-level dynamic recognition. The feature map preserves that distinction.
Marker, timeline-metadata, and a disposable stitched-media clone subsequently
passed two native save/close cycles. The marker probe normalized wrapper-level
`parameters.toc` into the linked video child; the feature map records that path.
Twenty original feature documents have first-save results; that count
does not assert that every original variant rendered correctly. Corrected
representatives across those feature families subsequently reopened, including
the six-/ten-second speed/freeze cases and both caption structures. The initial pass produced thirty-six native
movie files. They include visible rounded corners, spotlight,
nested-group text, an inset border, visible shadow, corrected color/transform
defaults, a circular matte, full Unicode text, native caption text, moving-subject
blur, and the corrected behavior phases. The
original failing variants are described in the historical findings.

The broader pass adds functional placeholder replacement; native blur,
pixelation, and highlighting; chroma key with a measured correction; person
background removal; created cursor paths and cursor highlighting; device
frames; both trimmed/sped-up caption forms and SRT export; template archive
export/import/instantiation; and PQ/converted-SDR input rendering. See [additional native contracts](advanced-features.md) for
serialization details and [captions](captions.md) for the measured clock
formula. Generated paths do not establish captured-cursor smoothing.

The repository's `docs/verification.md` records earlier observed outcomes and
renderer evidence. ACR does not publish that repository-only report.
