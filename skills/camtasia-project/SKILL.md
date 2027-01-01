---
name: camtasia-project
description: Inspect, create, edit, package, or validate Camtasia .cmproj and .tscproj projects. Use for timeline cuts, source relinking, portable bundles, source-file manifests, physical font handoffs, zooms, effects, annotations, captions, audio, groups, hotspots, quizzes, or project JSON repairs, or to record a fresh screen-region TREC without the UI.
---

# Camtasia Project

Process steps in order. Do not skip ahead.

Resolve this loaded skill's directory to absolute `camtasia_skill_root`.
Use that root for every helper command; project paths belong to the consumer.
Use Camtasia Mac 2027.0.2, build 2027.147, with project format 10.0.
Use native commands without UI interaction.
Python 3.11+ is required. Core helpers use the standard library;
schema auditing and physical font parsing have optional dependencies in their contracts.
Use `python3 -B` for helpers and task scripts that import their modules.

## Step 1 — Inspect the project

If the request only records a screen region and names no project, run
`python3 -B "{camtasia_skill_root}/scripts/record.py"` as described in
[media](references/media.md#record-a-screen-region), confirm that its JSON
reports `ok: true`, and finish here. Camtasia renders the cursor recorded in the
resulting TREC.

```bash
python3 -B "{camtasia_skill_root}/scripts/project.py" inspect "<project.cmproj-or-file.tscproj>"
```

Stdout includes `sha256`, `formatVersion`, `authoringClient`, `tracks`,
`clipTypes`, `effects`, `assetReferences`, and a `validation` report. Keep the
hash as the edit baseline. Read [the format map](references/project-format.md) and only the
relevant sections of [the feature map](references/features.md).
For captions or source transcription, also read [captions](references/captions.md).
For screen-region capture, recording streams, color conversion, or portable/source-file closure checks, read [media](references/media.md).
For Lottie image dependencies or explicit PNG embedding, read [Lottie images](references/lottie-images.md).
For SVG image references or explicit PNG embedding, read [SVG images](references/svg-images.md).
For physical font files or licensed font handoffs, read [font resources](references/font-resources.md).
For recorded cursors, keystrokes, or window highlighting, read [cursors](references/cursors.md).
For headless MP4 export or local-MP4 derivatives, read [delivery](references/delivery.md). Smart Player, web-page export, and format conversion are out of scope.
For cleanup, pitch, dynamics, or audio-only delivery, read [audio](references/audio.md).
For schema compatibility, read [native verification](references/native-verification.md).
For Camtasia's in-app Lua API, read [native Lua](references/native-lua.md).
If the request only inspects or validates the project, report the findings and
the `validation` report, and finish here. Otherwise proceed immediately to Step 2.

## Step 2 — Define the change

- Identify clips and sources by ID and semantic role, not fixed lane numbers.
- Record requested behavior, affected time windows, and tracks to preserve.
- Read [the helper contract](references/helper.md) before using preservation or continuity selectors.
- For an unfamiliar serialized feature, invoke `Skill(skill: "camtasia-feature")` and return here with its findings.
- For a new project from a saved template, read [Create a project from a template](references/advanced-features.md#create-a-project-from-a-template) before staging the copy.

Proceed immediately to Step 3.

## Step 3 — Stage the candidate

For a saved template, run the [template and adopt route](references/advanced-features.md#create-a-project-from-a-template).
Proceed immediately to Step 5 with the adopted output bundle.

Use an existing candidate helper from [the helper contract](references/helper.md)
when its verified scope covers the change. For new sources, canvas and file-clip
placement, use the [timeline authoring](references/helper.md#timeline-authoring) route.
To add an effect, behavior, transition or dynamic-caption display without a
template project, use the [native Lua route](references/helper.md#native-lua-authoring);
its Camtasia-saved candidate proceeds immediately to Step 5. Otherwise write a task-specific
transformation script. For source packaging, use the contract's
[source-bundle staging route](references/helper.md#source-bundle-staging).
Its separate output bundle proceeds immediately to Step 5.
For font delivery, use the [font handoff route](references/helper.md#font-resource-handoff).
Its separate resource directory proceeds immediately to Step 5.
For other edits, stage a separate candidate JSON document. Preserve
unrelated data and the original project. Resolve media relative
to the destination document, not the staging file. Use rational arithmetic for
timing; native trims, keyframes, and effects keep the project editable.

```bash
python3 -B "{camtasia_skill_root}/scripts/project.py" validate "<candidate.json>" --media-root "<destination-project-directory>"
python3 -B "{camtasia_skill_root}/scripts/project.py" diff "<original-project>" "<candidate.json>"
```

Validation emits `ok`, `errors`, `warnings`, and `limits`; diff emits changed
JSON pointers with bounded previews. Fix errors; investigate warnings relevant
to the change. Proceed immediately to Step 4.

## Step 4 — Apply the candidate

Establish that the target is closed in Camtasia. If it is open, get the user's
consent to save or discard open edits and close it with the matching
[AppleScript document action](references/native-lua.md#document-commands).
If saving changes the target, inspect the new baseline and restage the
candidate before applying.

```bash
python3 -B "{camtasia_skill_root}/scripts/project.py" apply "<target-project>" "<candidate.json>" --expected-sha256 "<baseline-hash>" --preserve-track "<scene-index>:<track-index>"
```

Repeat `--preserve-track` for each unchanged lane; omit it when no whole lane
can remain unchanged. Stdout reports `changed`, `sha256`, `backup`, and
`validation`. Apply validates before writing, preserves the original bytes,
and replaces only the project JSON. A no-op creates no backup.
Proceed immediately to Step 5.

## Step 5 — Verify the result

For font delivery, verify the staged directory through the
[font contract](references/helper.md#font-resource-handoff), then use the associated
project copy for the editor checks below. Follow the
[font workflow](references/font-resources.md#target-editor-verification) for
authorized activation and relocation checks.

Re-run inspection. Follow the loaded Camtasia Validation rule's non-UI editor
checks. Use the matching Camtasia Mac 2027 build with no open documents.
Follow the [native adapter procedure](references/native-verification.md#native-adapter-procedure)
for backed-up save/reopen, Lua readback, optional saved-project schema audit,
seek-point frames and decoded local
MP4 picture and audio checks. Record refusals and mismatches. If a
required non-UI route is missing, name the residual and its smallest probe.
Report the project and backup paths, changes, schema results, native checks,
rendered evidence, and pending verification. Finish here.

All commands emit JSON on stdout. Operational or validation failures exit 1;
invalid CLI usage exits 2. Diagnostics go to stderr. The full contract and
validation boundaries are in `references/helper.md`.
