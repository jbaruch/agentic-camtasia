# Agentic Camtasia

An [Agentic Context Registry](https://github.com/jbaruch/agentic-context-registry)
plugin for editing Camtasia project JSON with Claude Code, Codex and Cursor.

The plugin supplies rules, two skills, a session hook and Python helpers. It
preserves native project data, stages edits separately and verifies changed
output in Camtasia. Its format references come from native Mac saves, rendered
comparisons, public documentation and a separately identified community schema.

## Install

```bash
acr install github:jbaruch/agentic-camtasia --agent codex --agent claude-code --agent cursor --freshness none --non-interactive
acr realize
```

Python 3.11+ is required. Core helpers use the standard library. Native
save/reopen/export checks require a licensed Camtasia Mac 2027.0.2 installation
(build 2027.147). Schema auditing uses the optional pinned `jsonschema` dependency.

## What it does

| Area | Support |
| --- | --- |
| Timeline authoring | Add AV, audio and image sources; copy a source with its transcription between projects; set canvas and loudness; place video, audio and image clips with timing, crop, scale and position. |
| Project safety | Inspect and validate structure, hash source files, stage candidates, compare changes, apply with baseline/ownership checks and backups. |
| Animations | Author and remove visual intervals, set easing, create empty markers and edit explicit Motion Path points and orientation. |
| Effects and mattes | Create native-template effects on ordinary, direct moving/frozen/stitched and root or Group-contained linked moving recordings; edit static controls and supported nonlinear effect curves, including root and Group-contained linked moving recordings; edit Color LUT resources, ranges and easing; author media/track mattes and intensity curves, including root and Group-contained linked moving recordings with preserved recorded audio; edit native linked-recording stitched parents and unstitched silent holds; stage media and root/Group track controls atomically. |
| Transitions | Discover installed presets, construct from matching local metadata or same-build saved transitions, edit duration/scalar controls and remove transitions. Preserve endpoint clocks and audio. |
| Interactivity | Author and edit supported hotspots and quizzes, including existing frozen recordings and stitched parents; surveys, feedback and owner/clock transfers. Quiz work is deferred. Hotspot player behavior is unverifiable within local MP4 delivery. |
| Behaviors | Create from native templates; copy a selected saved phase; edit phase timing/static controls, bypass and remove on ordinary media, direct moving/frozen recordings, stitched parents and root or Group-contained linked moving recordings. |
| Annotations | Copy standalone native templates with drawing/Fade companions; edit Unicode text, mixed rich styles, styled substrings, timed rich styles with clearing, sizing/ligature switches, text wrapping/outline placement, continuous text-outline and remix fill/stroke animation with coupled geometry/easing/removal, static region controls, Sketch Motion drawing/stroke controls on root or Group-contained trimmed/speed-adjusted clips, and root or Group-contained keystroke keys/style/visibility with explicit layout geometry. |
| Captions | Sequence caption scenes into native Groups; map closed cues and recognized words through root, mixed-source Group or ordinary AV/audio and moving/held recording stitched clocks, including Group-contained linked moving recordings and retained audio-file sample offsets; author cues, edit native RTF/global style, retime source clips and bound existing dynamic displays. |
| Created cursors | Edit existing video cursor point lists, explicit Bézier handles and timing, including trimmed 2× clocks and static holds. |
| Recorded cursors | Create or replace standalone recording path overrides with explicit points and handles; restore the original captured path while preserving clicks and TREC data. |
| Cursor clicks | Author, replace and clear explicit left/right clicks on generated video paths and standalone recordings, preserving captured click deletions and cursor geometry. |
| Quick Properties | Edit Group bindings and shared text/colors; replace or clear bound native media with preserved fitting, clocks and source ownership. |
| Theme resources | Inspect saved theme identities and logo dependencies. The historical duplication workflow is UI-only. |
| Lottie images | Inspect internal image references and unresolved font declarations; stage explicitly selected PNG embedding and verify native relocation. |
| SVG images | Inspect image and other resource references; embed explicitly selected PNGs while preserving surrounding SVG bytes and verify native relocation. |
| Feature references | Captions, audio, annotations, behaviors, cursor/click effects, Quick Properties, themes, Library assets, Lottie/SVG dependencies and delivery formats. |
| Native checks | Read-only process health, a backed-up save/reopen adapter with separate rendering status, and headless MP4 export through the app's bundled exporter. |

Example requests:

- “Inspect this project and find missing media.”
- “Add a zoom while preserving narration and cleanup effects.”
- “Correct these dynamic captions and keep their word timing.”
- “Add a Fade at this cut.”
- “Work out how this Camtasia build stores an unfamiliar effect.”

## Workflow

1. Inspect the saved project and identify clips by ID and role.
2. Read the relevant native feature contract and stage a separate candidate.
3. Validate and diff it; apply only to a saved, closed project with its baseline hash.
4. Verify save/reopen and loaded state through the native adapters. Inspect
   decoded local MP4 output for affected picture and audio. Record operations
   without a non-UI route as pending residuals.

```bash
python3 -B skills/camtasia-project/scripts/project.py inspect "My Film.cmproj"
python3 -B skills/camtasia-project/scripts/project.py source-manifest "My Film.cmproj"
python3 -B skills/camtasia-project/scripts/project.py validate candidate.json --media-root "My Film.cmproj"
python3 -B skills/camtasia-project/scripts/project.py diff "My Film.cmproj" candidate.json
```

The [helper contract](skills/camtasia-project/references/helper.md) documents all
editing commands. The [feature map](skills/camtasia-project/references/features.md)
links each representation to its native evidence and limitations.

## Plugin contents

| Artifact | Purpose |
| --- | --- |
| [Project safety](rules/camtasia-project-safety.md) | Ownership, closed-project writes, backups, preservation and resource dependencies. |
| [Timing](rules/camtasia-timing.md) | Rational values and timeline/source/nested clock domains. |
| [Feature evidence](rules/camtasia-feature-evidence.md) | JSON-first editing and versioned native discovery. |
| [Validation](rules/camtasia-validation.md) | Structural checks, native output and handoff requirements. |
| [Camtasia project skill](skills/camtasia-project/SKILL.md) | Inspect, create, edit, relink and validate projects. |
| [Camtasia feature skill](skills/camtasia-feature/SKILL.md) | Investigate unfamiliar serialization through documentation and native examples. |
| [Session hook](hooks/session_context.py) | Read-only project-context reminder for the installed agent. |

## Scope and limits

Native work targets Camtasia Mac 2027.0.2, build 2027.147, project format 10.0.
Use the [non-UI verification procedure](skills/camtasia-project/references/native-verification.md).
Deliver a local MP4 through headless `export.py`. Use local ffmpeg for
[other output formats](skills/camtasia-project/references/delivery.md#derived-outputs-with-ffmpeg).
Earlier builds and UI procedures appear in the references as non-executable
historical evidence. Structural validation and successful saves do not establish
rendered support. Source-bin closure does not establish fonts, installation
assets or internal SVG/Lottie dependencies.

No complete official project JSON schema is asserted. Community-schema omissions
and native compatibility corrections remain separate. Vendor media, fonts,
presets, shaders and private recordings are excluded from this repository.

Known gaps are tracked as
[post-release enhancements](https://github.com/jbaruch/agentic-camtasia/issues?q=is%3Aissue+label%3Aenhancement)
and added in separate feature releases. See the
[coverage summary](docs/mac-feature-coverage.md) and
[verification guide](docs/verification.md).

## Development

With `uv`, `acr`, `ruff` and `pyright` installed:

```bash
bash scripts/check.sh
```

This runs locked verification dependencies, lint/format checks, Pyright, generated
fixture tests and ACR distribution validation. Before committing, run
`gitleaks git --pre-commit --staged --redact --no-banner`.
Native tests use disposable projects and serialized editor exports. Completed
working media, logs and audit records are deleted after findings enter the
references and tests. `agents.yaml` declares the author's coding policy as an ACR dependency; this
plugin is distributed through `agent-plugin.yaml`.
