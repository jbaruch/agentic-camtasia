---
alwaysApply: true
description: Structural checks and editor playback evidence for Camtasia work
---

# Camtasia Validation

## Static Checks

- Apply these directives when delivering Camtasia edits.
- Run the project helper before and after a change; report inherited defects separately.
- Check source references, IDs, timing, transition endpoints, and preserved tracks.
- Read the helper's warnings and validation limits; a passing report is a partial structural check.

## Editor Checks

- Verify in Camtasia Mac 2027. Follow the non-UI preflight, ownership, and recovery checks in `skills/camtasia-project/references/native-verification.md`.
- Verify save/reopen with `native_roundtrip.py` and check loaded clip state with `native_lua.py readback`. Record native refusals and mismatches.
- Inspect changed cuts, animation endpoints, text bounds, matte behavior, and captions using `native_lua.py frame` and decoded `export.py` output.
- Measure and listen to changed audio in the decoded stream. Verify that visual edits preserve narration effects.
- Compare helper output with a Lua-authored or Camtasia-saved reference.
- A source-frame preview does not prove Camtasia compositing, cursor rendering, or audio processing.
- For interactive changes, verify existing player or LMS output where available.

## Handoff

- Export through headless `export.py` when native effects must appear in the deliverable. Report unavailable web or player output as pending.
- Identify the edited project, backup, changed seek points, and checks performed.
- State editor playback or export as pending when it has not been observed.
- Never describe JSON validation as proof of full format compatibility.

## Native Adapter Coverage

- The Platform-Bound Untestable Carve-Out covers live Camtasia execution of `native_roundtrip.applescript`, `native_lua.applescript`, and Lua through CamtasiaMCP.
- The carve-out also covers CLExporter rendering.
- Deterministic Python code remains subject to unit testing.
- Follow the native checks above and the command contracts in `skills/camtasia-project/references/helper.md`.
