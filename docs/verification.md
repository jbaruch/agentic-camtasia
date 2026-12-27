# Verification guide

The plugin combines deterministic helper tests with native Camtasia observations.
The distributed feature references carry the observed serialization and output
contracts. Completed test movies, projects, screenshots and audit logs are deleted
once their findings are incorporated.

## Automated checks

```bash
bash scripts/check.sh
```

The gate runs locked optional verification dependencies, Ruff lint/format,
Pyright, generated-fixture unit tests and ACR package validation. The initial
release candidate passes 360 core tests and selects 41 distribution files.
Tests cover preservation, exact clocks, refusals, stale baselines, ownership,
backups, schema boundaries and native-process contracts.

Core helpers use Python's standard library. `jsonschema` is an optional pinned
verification dependency. Binary/native vendor fixtures are excluded from the
package; deterministic test fixtures are generated in the test suite.

## Installed consumers

An isolated ACR build at commit `845af87cdb1c867fb1afb3012d82c1cfdfadfb7c` has
installed and realized the package into Codex, Claude Code and Cursor layouts.
Checks cover rebased references, installed script/reference bytes, hooks, state
consistency and actual helper commands from installed paths. The most recent
transition check executes eight native controls per layout, with thirty CLI
commands across the three layouts.

The globally installed ACR 0.2.1 supports GitHub sources; local-path acceptance
uses the isolated build and does not replace the global CLI.

## LaunchAgent export smoke

Run once in the licensed owner's logged-in GUI session with Camtasia closed.
Use Python 3.11+, Camtasia Mac 2027.0.2 (2027.147) in /Applications and
FFmpeg with ffprobe, lavfi, libx264 and AAC on PATH. Leave any activation or
permission prompt to the owner and stop the test if one appears.

```bash
python3 -B scripts/smoke_launchagent.py /path/to/Blank.cmproj
```

Supply a closed, empty 30 fps bundle saved by that build. To prepare one
before the smoke test, use the [document commands](../skills/camtasia-project/references/native-lua.md#document-commands)
`new` and `save-new`, then quit the editor. The same template can be reused.

The script stages a separate bundle, adds a moving pattern and test tone,
and validates the project before registering a one-shot LaunchAgent for
`export.py`. It unloads the agent after export and deletes the working
directory on success. On failure, inspect the printed directory for the
candidate, exporter stdout and stderr, and any MP4. Remove it after diagnosis.
Exit 0 requires
healthy native checks with the same privacy-service PID and zero editor
PIDs before and after, plus a successful wrapper report. The wrapper accepts
CLExporter 0 or 3 only with a production summary, a fresh nonempty MP4 and
no missing-file diagnostic. Its `renderVerified` stays false.

The smoke checks the file hash, probes H.264 and AAC durations (2 ± 0.15 s)
and decodes both streams. Expect 60 frames with changing picture and a
non-silent audio peak. Keep the printed evidence with the PR.

## Native evidence

Current verification targets Camtasia Mac 2027.0.2, build 2027.147,
project format 10.0. Earlier Mac 2025/2026 findings and UI procedures are
non-executable historical evidence. Verify save/reopen and native rendering
separately by command. Compare decoded local MP4 picture and audio streams
with a same-build reference.

| Area | Authoritative feature contract |
| --- | --- |
| Curves, animation markers, easing and Motion Paths | [Animations](../skills/camtasia-project/references/animations.md) |
| Transition presets, boundaries and JSON helper | [Transitions](../skills/camtasia-project/references/transitions.md) |
| Effects, mattes and interactive JSON | [Advanced features](../skills/camtasia-project/references/advanced-features.md), [recording effect curves](../skills/camtasia-project/references/effect-recording-curves.md), [recording effect constructors](../skills/camtasia-project/references/effect-recording-constructors.md) |
| Captions and recognition/display clocks | [Captions](../skills/camtasia-project/references/captions.md) |
| Behavior templates, phase controls and lifecycle | [Behaviors](../skills/camtasia-project/references/behaviors.md), [recording behaviors](../skills/camtasia-project/references/behavior-recordings.md) |
| Annotation text, typography, property ranges and substring edits | [Annotation controls](../skills/camtasia-project/references/advanced-features.md#reusable-annotation-helper-verification), [mixed rich ranges](../skills/camtasia-project/references/annotation-rich-ranges.md), [text edits](../skills/camtasia-project/references/annotation-text-edits.md) |
| Audio processing and delivery | [Audio](../skills/camtasia-project/references/audio.md) |
| Recorded pointer, created paths, clicks, keystrokes and windows | [Cursors](../skills/camtasia-project/references/cursors.md), [created paths](../skills/camtasia-project/references/created-cursor-paths.md), [recorded path overrides](../skills/camtasia-project/references/recorded-cursor-paths.md), [click authoring](../skills/camtasia-project/references/cursor-click-authoring.md) |
| Group bindings, themes and replacements | [Quick Properties](../skills/camtasia-project/references/quick-properties.md), [media properties](../skills/camtasia-project/references/media-quick-properties.md) |
| Library resources, identity and archive reuse | [Library](../skills/camtasia-project/references/library.md) |
| Embedded/external animation resources | [Lottie](../skills/camtasia-project/references/lottie.md), [Lottie images](../skills/camtasia-project/references/lottie-images.md), [SVG images](../skills/camtasia-project/references/svg-images.md), [media](../skills/camtasia-project/references/media.md) |
| Current builds and output formats | [Mac versions](../skills/camtasia-project/references/mac-versions.md), [delivery](../skills/camtasia-project/references/delivery.md) |

Use the [native verification procedure](../skills/camtasia-project/references/native-verification.md)
for exact app selection, health preflight, backed-up save/reopen, serialized
exports and failure recovery. The procedure names all four platform-bound layers and their pass
criteria. The Python boundaries remain unit-tested.

## Interpretation

- Partial structural or schema checks do not prove native rendering.
- Raw community errors and exact-build profile corrections stay separate.
- Source-file hashes do not establish all font, installation or internal-resource dependencies.
- Native evidence establishes the exercised specimen, not every parameter combination.
- Missing functionality is tracked in the [post-release backlog](https://github.com/jbaruch/agentic-camtasia/issues).
