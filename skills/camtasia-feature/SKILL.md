---
name: camtasia-feature
description: Research a Camtasia feature's serialized JSON, compare before/after projects, or extend support for transitions, behaviors, mattes, cursor effects, templates, markers, quizzes, and other unfamiliar project structures.
---

# Camtasia Feature

Process steps in order. Do not skip ahead.

Resolve the loaded `skills/camtasia-project/SKILL.md` directory to absolute
`camtasia_skill_root`. ACR rebases that package reference to the installed skill.
Target Camtasia Mac 2027.0.2, build 2027.147, with project format 10.0. Use native commands without UI interaction.

## Step 1 — Locate evidence

Read `skills/camtasia-project/references/features.md` and
`skills/camtasia-project/references/sources.md`. Match target editor build,
OS, and project format. Prefer official behavior docs plus a project saved by
that editor. Follow linked community source for serialization clues. Never
claim that a community schema is the full official format. Read
`skills/camtasia-project/references/native-verification.md` for schema omissions
and native rejection cases. Proceed immediately to Step 2.

## Step 2 — Isolate the feature

Use a small same-build Camtasia-saved before/after pair or create one feature
change with Lua in a scratch copy and save through AppleScript. Read
`skills/camtasia-project/references/native-lua.md`. Keep both copies outside
temporary recording storage. If no non-UI route exists, record the named
residual and its smallest probe. Finish here if no pair can be obtained.

```bash
python3 -B "{camtasia_skill_root}/scripts/project.py" diff "<before>" "<after>"
python3 -B "{camtasia_skill_root}/scripts/project.py" inspect "<after>"
```

Diff returns JSON pointer changes and bounded previews. Inspect returns the
feature inventory and validation findings. Separate incidental UI metadata from
changes to clips, effects, sources, tracks, and external assets. Proceed
immediately to Step 3.

## Step 3 — Describe the contract

Record the JSON location, required companions, ID references, clock domain,
parameter representation, effect ordering, and asset dependencies supported by
the probe. Include build, OS, format version, evidence URL or local sample,
confidence, and unknowns. Do not distribute private sample media or proprietary
asset definitions. Audit the before/after documents against the pinned community
schema using the commands in the native verification reference. Select
`--profile mac-2027.0.2` for that build. Record raw schema errors separately
from the exact-build profile and native compatibility errors. Resolve
discrepancies through native evidence and retain restrictive checks
for unsupported identifiers. Proceed immediately to Step 4.

## Step 4 — Verify the feature

Apply the smallest demonstrated transformation to a separate candidate. Read
`skills/camtasia-project/references/helper.md` for validation and writes.
Follow the native adapter procedure in
`skills/camtasia-project/references/native-verification.md`
for save/reopen, readback, seek-point frames and local MP4 picture and audio
checks. Compare with the same-build reference.
Interactive player behavior is out of scope and unverifiable. State it as
pending for interactive changes. Record native refusals, mismatches, and any
pending verification. Name the smallest probe for any operation with no non-UI
route. Finish here.
