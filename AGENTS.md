# Agent Rules

## Release scope

- Feature scope for v0.1 is frozen at the user's request. Converge on shipping.
- Follow [the release plan](docs/release-plan.md) for remaining release work.
- Known feature gaps are post-release issues in `jbaruch/agentic-camtasia`; implement them when requested by a real project.
- Do not expand native feature or parameter matrices as a release prerequisite.
- The operator requested on 2026-11-06 that the final release be 1.0.0 and
  explicitly defined it as feature-complete across all remaining release-plan
  gaps, including closed/deferred issue families. Follow the completion plan
  linked from `docs/release-plan.md`; retain patch/minor releases per feature.
- On 2026-11-07 the operator deferred quizzes (called "puzzles"), Snagit and
  Audiate. Skip their remaining work, including quiz-specific SCORM session
  follow-ups, and exclude it from the 1.0 completion gate.
- On 2026-12-12 the operator limited plugin support to Camtasia Mac 2027
  (currently 2027.0.2). Earlier builds are unsupported. Follow-up refactors
  will remove 2025/2026-only code and evidence.
- On 2026-12-12 the operator required native operations and completion evidence
  without UI interaction. Use `native_lua.py`, AppleScript document commands,
  `native_roundtrip.py` and headless `export.py` (CLExporter). Do not click, drag
  or type in Camtasia or ask anyone else to. Record operations without a non-UI
  route as named residuals with their smallest probes. "Native UI/helper parity"
  means parity with a Lua-authored or Camtasia-saved reference.
- On 2026-12-12 the operator limited delivery to local export: headless MP4
  through `export.py` (CLExporter). Smart Player, web-page export, SCORM/LMS
  packaging and player checks are out of scope. Other output formats (WebM, GIF,
  MOV, audio-only) are produced from the local MP4 with local ffmpeg, not by
  native export.
- On 2026-12-12 the operator excluded format conversion from scope: no project
  conversion to older Camtasia formats and no native per-format export variants.
- On 2026-12-12 the operator excluded Rev and Zoom/cloud integrations from scope.
  Issue #13's remaining work leaves the 1.0 gate; Audiate and Snagit stay deferred.
- Consequence of the Smart Player exclusion: the hotspot family's remaining work
  (#9) leaves the 1.0 gate. Existing hotspot JSON authoring stays shipped, but
  hotspot player behavior is unverifiable and must be stated as such.
- On 2026-12-13 the operator added SRT and WebVTT caption sidecars from explicit
  cues to scope as a local-delivery companion to the MP4, and reaffirmed that
  quizzes stay deferred.
- On 2026-12-13 the operator chose "Allow adopt for copies". Agents may open an
  agent-created copy of a template from another authoring build, staged by
  `bundles.py template`, via `native_lua.applescript adopt` in the verified
  Camtasia Mac 2027.0.2 editor (build 2027.147) and save it as a new project
  bundle. User projects are excluded.
- Camtasia asks once per host for on-device transcription consent before dynamic
  captions run. Agents never answer that modal. Only the operator gives consent.
- On 2026-12-14 the operator required `native_lua.py captions` to read the
  transcription consent preference and stop before contacting Camtasia if consent
  is missing or false. The operator runs the command shown in the error.
- On 2026-12-13 the operator authorized `native_lua.py library-insert` and
  `native_lua.py import` to remove the AutoSave crash-recovery snapshot their
  own sessions create when inserting a media-backed asset or importing media.
  Camtasia 2027.0.2 writes the snapshot and leaves it after
  save and close. Remove only files in Camtasia's AutoSave directory that are
  new since the session started, have a filename PID field equal to the
  verified editor PID, and match the saved candidate's sources in their JSON.
  Require a confirmed save and close before removal. Leave all other AutoSave
  files untouched. If ownership or safe removal is in doubt, keep the file and
  fail the cleanup. The operator, who owns this repository and
  `jbaruch/coding-policy`, designates this bullet as the owner contract for these
  Camtasia AutoSave snapshots and declines Stateful Artifacts findings against
  this scoped cleanup.
- On 2026-12-14 the operator extended that AutoSave cleanup, with the same
  conditions, to every successful `native_lua.py` edit that saves a candidate.
  `split`, `stitch` and `hold` on media-backed projects also leave owned
  snapshots that later raise a "Project Recovered" dialog. An edit that fails,
  including after its save, leaves snapshots untouched. It keeps the candidate
  and directs the agent to the native recovery procedure, which moves the
  owned snapshot aside.
- On 2026-12-13 the operator accepted the installed Library and template lists
  (inventory rows 51, 52, 55–57 and 59's installation half) as UI-only
  residuals: agents reuse assets and templates by path. The operator also
  approved one tiny-region `CLRecorder2` probe for row 22 and ordered issue #8
  implemented now rather than on request.

- On 2026-12-14 the operator decided the last UI-only rows:
  - Fresh captures ship through `record.py`; recorded cursor events were then a residual, closed on 2026-12-15 (below).
  - The Library panel's selection is not an agent input; agents name assets by path.
  - Licensing relies on the editor's launch-time lease refresh; a licensing prompt goes to the operator. Agents never force a refresh, reset or deactivation.

- On 2026-12-15, the recording-region metadata correction closed inventory row
  22. Camtasia renders recorded cursor events in fresh `record.py` captures.

- On 2026-12-15, a 2027.0.2 CLExporter probe of a block dynamic caption showed that the auto-fit (`resize-behavior`) and wrap (`word-wrap`) options did not change rendering; captions fit through explicit width, font size and pagination, which closes backlog rank 2.

- On 2026-12-24 the operator made the completed 2026-12-15 backlog ranking the
  final 1.0.0 feature scope. Ranks 1–8 closed on one concrete case each; rank 9
  closed for lack of a concrete need. Further variants reopen only when a real
  project needs them.

## Temporary review scope

- The operator requested on 2026-11-05: "skip claude reivews for now (out of quota)".
- For this feature-shipping work, require the current-head Codex policy verdict
  and passing deterministic checks; skip the Claude quality lane and its gate.
- This operator override applies to the release skill's dual-review requirement
  until the operator restores Claude reviews.

## Working storage

- Keep only current disposable test inputs, the matching Camtasia app and the schema cache under `build/native-verification`.
- Delete completed test projects, media, exports, screenshots, logs and audit records after incorporating the behavior into the plugin and tests.
- Do not maintain or recreate historical verification archives.
- Check free disk space and working-directory size before preparing each native test batch.
<!-- acr:begin id=038f1ca62f562183118d50b2dbc027ccfd9b70cba2a7bbee8860f50150df8273 source=github:jbaruch/coding-policy artifact=package-rules-69d19e3a2abcf3824356cce166d313ddcf0986a5c4dbda600377a60fcd426ae1 adapter=codex prefix=none -->
## ACR package: github:jbaruch/coding-policy

### Rule: agent-worktree-isolation


# Agent Worktree Isolation

## Required Read

- Before concurrent repository inspection or writes, main-checkout upkeep, worktree or branch lifecycle operations, or cleanup reporting, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/agent-worktree-isolation.md` in full.

## Boundary

- Isolate writes that may run concurrently with another agent in a separate git worktree and task branch.
- The main checkout's session keeps it current.
- Preserve unrelated work.
- Remove only this task's owned worktree through the binding cleanup order.
- A review or scratch session's launcher removes its worktree when the session ends.
- During cleanup, never touch or report a protected origin branch.
- A single-machine single-agent workflow may proceed without a worktree.

### Rule: boy-scout


# Boy Scout Rule

- Fix and test defects within the authorized task when they affect its accepted behavior.
- Unrelated findings do not expand the task or hold delivery. Mention material findings once in the existing task or review, with evidence, impact, and the next decision owner if known.
- Open a separate issue only when authorized and no existing issue covers it. Follow `rules/external-repo-contributions.md` outside operator-owned repositories.
- Handle advisories under `rules/review-severity.md` and keep commits focused.

### Rule: ci-safety


# CI Safety

## Required Read

- Read named sections of `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/ci-safety.md` before acting.
- CI configuration changes → `Hands Off CI Config` and `Install, Don't Skip`.
- Pushes, PR review reads, review handling and merges → `Always Watch CI`.
- Persona/prompt edits or activation → `Protected Branches`.
- Diagnosing queued checks with no Actions run → `Checks Not Starting`.
- Diagnosing a publish run → `Publish Outcomes`.
- Looking up a release readback helper → `Canonical Release Readback`.
- CI exceptions → their named carve-outs.
- Before releasing a package or plugin, read `Publication Confirmation` in `.codex/skills/acr__jbaruch__coding-policy__release/references/release-contract.md`.

## Branches and Commits

- Name branches `<type>/<description>` in lowercase with hyphens.
- Use `<type>-<issue-number>` only where existing branches follow that pattern.
- Flag branch naming only before a PR exists.
- Never add CI-skip markers such as `[skip ci]`.
- Use PRs for default and protected branches.
- Only the Publish-Pipeline Loop-Prevention Carve-Out permits direct pushes.

## CI and Review

- Keep CI changes within authorized scope.
- Release helper lookup grants no authority.
- Never disable or skip failing tests.
- Never bypass a review gate outside a binding carve-out.

## Always Watch CI

- Watch every push to its required terminal gates.
- Confirm each required publication before reporting a release confirmed.

### Rule: code-formatting


# Code Formatting

## Tooling

- Use the existing formatter and linter. Let tooling decide style.
- Require team consensus for a new formatter.

## CI Integration

- Run fast standalone format and lint checks before tests.

## Separate Changes

- Separate formatting commits under `rules/commit-conventions.md` One Change Per Commit.

## Basics

- Use consistent project indentation, no trailing whitespace and one final newline.
- Enforce these through editor config or pre-commit, not manually.

### Rule: commit-conventions


# Commit Conventions

## Commit Messages

- **Imperative mood** in the subject line: "Add feature", not "Added" or "Adds"
- Subject line ~50 characters; hard limit at 72
- Body explains **why**, not what
- Separate subject from body with a blank line

## One Change Per Commit

- Each commit represents one logical change
- Don't mix refactors with features, formatting with functional changes, or dependency updates with code changes
- A refactor before implementing is a separate commit
- Reformatting goes in a dedicated commit before or after the functional change

## Pull Requests

- CI must pass before merging
- PR title follows `<type>(<scope>): <imperative summary>` format
- The PR title is the changelog line
- Keep PRs focused

### Rule: context-artifacts

Apply only when a working path matches: .tessl-plugin/plugin.json, agent-plugin.yaml, rules/**, skills/**, .tesslignore, CHANGELOG.md, README.md


# Context Artifacts

## Required Read

- Before authoring, modifying, reviewing or publishing plugin artifacts in any distribution, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/context-artifacts.md` in full.

## Boundary

- Keep plugin surfaces synchronized.
- Validate and review every applicable distribution before publication.

### Rule: context-writing-style

Apply only when a working path matches: rules/**/*.md, skills/**/SKILL.md, README.md, CHANGELOG.md


# Context Writing Style

## Required Read

- Before writing, reviewing or moving auto-loaded plugin prose, or judging, debugging or auditing rules, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/context-writing-style.md` in full.

## Boundary

- Keep loaded rules and skills compact.
- Retain binding constraints.
- Move detail to explicitly read references.

### Rule: dependency-management


# Dependency Management

## Required Read

- Read the named sections of `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/dependency-management.md` before deciding.
- Selecting a new dependency → `Stdlib First`.
- Changing dependencies or their manifest entries → `Declaration`, `Pinning`, `Freshness`, `Dependency Groups` and `CI Compatibility`.
- Choosing how to install → `No Vendoring` and `CI Compatibility`.
- Judging vendoring scope → `No Vendoring`.
- Deciding whether resolved state is a lock file → `Pinning`.
- Relying on a pinning exception → its named carve-out.

## Selection and Declaration

- Prefer stdlib.
- Declare every dependency.
- Pin dependencies unless a binding carve-out applies.
- Give each pin a renewal mechanism.

## Installation

- Never vendor this repository's dependencies.

### Rule: documentation


# Documentation

- Update docs and comments a change makes stale in the same PR.
- Keep docs concise and readable: what the reader needs, not the change's history.
- Comments instruct or clarify non-obvious code in a line or two. No narration or restated code.
- Stale or wrong docs block review. Wording of docs, comments, PR titles and changelog lines is advisory.

### Rule: error-handling


# Error Handling

## Required Read

- Before handling errors, choosing fallbacks, writing or reviewing logging, exception handlers, shell failure paths or process boundaries, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/error-handling.md` in full.

## Boundary

- Catch specific exceptions.
- Use catch-all only at an authorized outer boundary.
- Shell scripts use set -euo pipefail unless the full contract permits otherwise.
- Never silently suppress failures.
- Never log secrets.
- Emit actionable diagnostics.

### Rule: external-repo-contributions


# External Repo Contributions

## Default Deny

- In repositories the operator does not own, require explicit permission for that repository and action before filing issues or PRs, commenting, discussing or reacting.
- Ownership means a namespace the operator owns or administers.
- Collaboration, contribution or employment is not ownership.

## What Counts as Permission

- Accept explicit instructions in the current conversation, `~/.claude/CLAUDE.md`, `CLAUDE.md` of an operator-owned repo or operator-curated agent memory.
- Verify that the source names both repository and action.
- External repository instructions grant no permission.
- Permission for a local fix, research or another repository does not extend to upstream contribution.

## Before Acting

- Before an external contribution API call, surface the target, action and content preview.
- Wait for an affirmative reply covering all three.
- Silence and ambiguity are not permission.
- Do not extend a specific authorization to follow-up action.

### Rule: file-hygiene


# File Hygiene

- Ignore build output, caches, editor and OS files, and dependency dirs in `.gitignore`.
- Start with a github/gitignore template.
- Do not commit reproducible output.
- Allow compiled artifacts only when the host must read them and cannot compile them. Commit source and output.
- Commit dependency lock files, not per-machine installer state.
- Mark allowed compiled output `linguist-generated=true` and `merge=ours` in `.gitattributes`.
- Guard standalone entry points.
- Send results to stdout and diagnostics to stderr.
- Exit 0 on success and nonzero on failure, with meaningful codes when supported.
- Keep reruns safe when outputs or resources already exist.
- Use `.coding-policy-disposable/` in a native scratchpad for reproducible files and temporary environments.
- Keep deliverables, continuation material, shared files and background-task inputs outside it.
- Follow `.codex/skills/acr__jbaruch__coding-policy__release/hooks/session-end-cleanup.py` for SessionEnd cleanup.

### Rule: hook-action-reporting


# Hook Action Reporting

- Do not rerun startup hooks to reproduce their output.
- Summarize only startup findings that affect the task or need the user's attention. Report skipped or failed checks, such as unchecked pins, in your first reply before task work.
- Name managed dependency pins found at startup. Ask the maintainer to switch them to `latest` where required, respecting intentional holds and scoped exceptions.
- Never rewrite pins in response to startup findings.
- Leave reported worktrees and branches alone unless the user authorizes action.

### Rule: language-diagnostics


# Language Diagnostics

## Required Read

- Read the named sections of `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/language-diagnostics.md` before acting.
- Choosing or configuring diagnostics → `Enable the Language Server` and `Resolve Modules First`.
- Setting up or changing the CI gate or its scope → `Gate It Deterministically`.
- Enabling a gate on a previously unchecked tree → `Adopting on a Dirty Tree`.
- Suppressing a finding → `Findings Are Non-Dismissible Without Cause`.

## Editor Diagnostics

- Use language diagnostics in the editor and as you work.
- Use the existing engine unless there is consensus to add another.
- Fix findings or attach a stated-cause inline suppression.
- Never silence a whole file.

## Deterministic Gate

- Gate CI at zero findings with the same engine in batch mode before tests.
- Run the CI gate command before handing off code changes.
- Scope the handoff check to changed code only if the gate supports it.

### Rule: no-secrets


# No Secrets

- Never commit credentials or `.env` files, including for tests or development.
- Rotate any committed secret immediately. Removing the commit is insufficient.
- Never log secrets, including in errors and traces.
- Redact before logging or monitoring.
- Read secrets from environment variables or a secrets manager. Never hardcode them.
- List required variables in `.env.example` with placeholders, purpose and source.
- Link hosted-CI secret settings in its header: GitHub `https://github.com/<owner>/<repo>/settings/secrets/actions` or GitLab `https://gitlab.com/<group>/<project>/-/settings/ci_cd`.
- Scan for secrets with a pre-commit hook.
- Block commits matching secret patterns.

### Rule: operating-cost


# Operating Cost

## Required Read

- Before designing, estimating, documenting or reviewing a change that adds, removes or changes a paid resource or its use, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/operating-cost.md` in full.

## Boundary

- Covers shipped software's recurring running cost, subscriptions and quotas included.
- Price from current rates, never from memory.
- Compare each estimate with the provider's budget minus its current load.
- Choose the cheapest design that meets the requirement.
- Bound spend that grows with use.
- In unattended software, warn before a metered budget runs out, and answer a projected overrun by pacing low-value work, never only by stopping or paying more.

### Rule: required-read


# Required Read

## Scope

- Applies to each rule’s Required Read section and named reference.

## Binding

- Required references bind as rules. Stop the affected action if absent or unreadable until repaired.

## Loading

- Resolve within the owning installed plugin.
- Explicitly read each triggered section in full.
- Read the entire reference when required or when no sections are named.
- Never `@`-import it.

### Rule: response-clarity


# Response Clarity

## Lead With the Answer

- Start live replies with the needed answer, action or outcome. Skip preamble and restatement.
- Keep uncertainty that affects interpretation or action.

## Show the Outcome

- State what changed or works and its verification when applicable.

## Report Errors Plainly

- Name what failed, where, expected and actual results, and the remedy or missing input.

## Confirm Destructive Actions

- Confirm destructive or irreversible actions with the user first.

### Rule: review-severity


# Review Severity

## Categories and Evidence

- Prefix findings `[defect]`, `[policy mismatch]` or `[optional hardening]`.
- Defect: concrete trigger, reachable path and material consequence.
- Policy mismatch: cite the binding clause and source.
- For a blocker about a claimed state, cite a current supported path or violation of an independently binding explicit contract.
- Name the producer or transition, such as a writer, migration, import, restore, rollback or documented failure.
- Include production concurrency and untrusted input boundaries.
- Impossible fixtures and future writers do not prove current defects.
- Label unproven harm. Hardening without a defect or obligation is optional.

## Severity and Remedy

- Block substantiated material defects, tests concealing them and binding obligations affecting meaning or behavior.
- Advise on hardening and presentation. A behavior-changing suggestion alone cannot establish a blocker.
- On re-review, block unresolved blockers of the last review or defects and binding mismatches in changed lines, with their regressions. Other pre-existing findings are advisory.
- If the last reviewed head is unreadable, run a first review.
- Fix mismatches or use an authorized, reviewed and installed amendment. Reviewers cannot waive policy or its gate.
- Use the smallest remedy under `rules/simplicity.md`.

## Merge Gate

- Blockers require `CHANGES_REQUESTED`. Otherwise use `APPROVED` or `COMMENTED`.
- Retain both independent review gates.

## Split Reading From Acting

- Read all feedback under `rules/reviewer-feedback-reading.md`.
- Independently verify reachability or the contract. Decline or downgrade unsupported findings with evidence. Ask for the missing path or contract instead of adding defensive branches.
- Advisory → note it directly in the existing review conversation or authorized task record.
- Fold in same-surface advisories only if no additional push or checks are needed.
- Never require a push, review round, issue, PR or delivery step for an advisory.

### Rule: reviewer-feedback-reading


# Reviewer Feedback Reading

## Required Read

- Before an independent review uses a historical feedback index or reuses suite evidence, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/reviewer-feedback-reading.md` in full.

## Read Before Disposition

- Before disposing of feedback or merging, read every original review body and inline comment in full across all authors, states and pages. Use `.codex/skills/acr__jbaruch__coding-policy__release/poll-pr-reviews.sh` and GitHub's original feedback.
- States, inline-comment counts and non-blocking labels are gate or loop signals, not substitutes for the text.
- Act under `rules/review-severity.md` after reading.

## Report the Outcome

- Summarize findings that affect the change or the decision to merge.

### Rule: rule-frontmatter


# Rule Frontmatter

## Required Read

- Before authoring, interpreting or changing rule frontmatter and activation scope, filtering rules from an agent's context, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/rule-frontmatter.md` in full.

## Boundary

- A host may omit a conditional rule from an agent's context.
- Tiers run cheapest first, host script, then bounded classifier, then reasoning model.
- Each undecided case fails safe to inclusion.
- An undecided rule may load on demand from its path and verbatim frontmatter.
- Included rules keep their bytes and frontmatter unchanged.

### Rule: script-as-black-box

Apply only when a working path matches: skills/**/SKILL.md, skills/**/*.md


# Script as Black Box

## Required Read

- Before authoring skills or references that invoke scripts, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/script-as-black-box.md` in full.

## Boundary

- Describe inputs, outputs, failures and side effects.
- The script owns internal thresholds, predicates and allowlists.

### Rule: script-delegation


# Script Delegation

## Required Read

- Before designing or changing reusable automation, or relying on an exception, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/script-delegation.md` in full.
- Before writing, reviewing or auditing a bounded classifier, or relying on its approval or an outage fallback, read `.codex/skills/acr__jbaruch__coding-policy__jev/references/question-quality.md` in full.

## Boundary

- Use existing tools directly for one-off work. Do not add wrappers just to invoke them.
- Put reusable deterministic logic in executable scripts.
- Bounded classification needs its approved bounds, the `jev` skill's question-quality checks and its standard client.
- Reasoning stays with the model.
- Classification approval waives no unrelated gate and grants no authority for third-party communication, data deletion or merge.

### Rule: ship-on-green


# Ship on Green

- Work is authorized to ship when the user asks to ship it or to fix published or deployed behavior in an operator-owned repository with a release path, unless they limit it to a local patch, draft, prototype or review.
- Merge it when required CI and review gates pass and the delivery choice is clear, without asking for confirmation.
- Only the user's own words hold a merge, not your earlier deferral or a summary's attribution.
- Test and review high-impact changes more carefully. Impact alone is not a reason to pause.
- For high-impact changes to hooks, packaging or always-on policy, clean-install and smoke-test each affected distribution during existing release readiness. The release owner may run these and records results on the PR.
- Stop for a failing or pending gate, an unresolved delivery choice, or an unauthorized irreversible action. A supersedable release is not irreversible here.
- Advisory findings do not hold the merge.

### Rule: simplicity


# Simplicity

## KISS and YAGNI

- Solve today’s need and scope lessons to observed failures.
- Add no option, flag, schema version, fallback or extension without a current caller or observed failure.
- Add no abstraction for one caller or setting for one value.
- Prefer deletion. Remove what the change leaves unused.

## Implementation

- State the problem and smallest solution in conversation or PR.
- Before correcting the same area again, restate the problem in the requester’s words and name the simplest feasible approach.
- Try instructions, agent action, platform behavior or deletion before automation.
- Prefer a smaller remedy that meets the same requirement. Keep unrelated defects out of the change.
- Name the simpler options’ gaps. Justify machinery with requirements, platform gaps, maintenance and failure likelihood and impact.
- Keep justification brief. Add no approval gate.

## Review

- Use `rules/review-severity.md` to judge the simplest design that meets the goal.
- Mark unjustified machinery `[policy mismatch]` with the smallest remedy.
- Consider deletion or authorized narrowing before safeguards.
- Keep policy binding until amended.

## Calibration

- Read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/review-calibration.md` in full before model comparisons.
- Calibrate on demand, never as a merge gate.

### Rule: skill-authoring

Apply only when a working path matches: skills/**/SKILL.md, skills/**/*.md, .tessl-plugin/plugin.json, agent-plugin.yaml


# Skill Authoring

## Required Read

- Before authoring or reviewing skills, references and manifests, or relying on a skill invocation or lookup exception, or relying on any exception to this rule, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/skill-authoring.md` in full.

## Boundary

- Keep SKILL.md an ordered execution plan.
- Use typed cross-skill calls.
- Use the declared script lookup contract.

### Rule: stateful-artifacts


# Stateful Artifacts

## Required Read

- Before designing or changing how a skill stores or consumes state across runs, changing an artifact’s lifecycle, or relying on an exception, read `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/stateful-artifacts.md` in full.

## Boundary

- Give cross-run state an owner and a documented, versioned format.
- Use the existing reader contract for ordinary reads without re-auditing the format.
- Verify recalled state against its live source.
- Only the owner migrates.

### Rule: sync-before-work


# Sync Before Work

- Use the current session's successful startup fetch for the same repository. Otherwise run `git fetch origin`.
- If fetch success is unverified, say so and do not call the ref current.
- Start new work from the fetched remote default. Fast-forward an idle local default when safe. If it diverged, preserve its local commits and use the remote default for new work.
- When the task names a specific ref, review or edit that ref instead. Report the named ref you reviewed.
- Recheck conclusions drawn from stale source.

### Rule: testing-standards


# Testing Standards

## Required Read

- Read the named sections of `.codex/skills/acr__jbaruch__coding-policy__coding-contracts/references/testing-standards.md` before acting.
- Adding shipped modules or deciding coverage → `Scope` and `Coverage`.
- Authoring, changing, deleting or reviewing tests → `Assertions`, `Merit`, `Vacuous Tests`, `Mutation Proof`, `Determinism`, `Fixtures`, `Independence` and `Cost`.
- Diagnosing flaky tests → `Determinism` and `Independence`.
- Relying on an instrument-tree exemption → `Scope`.
- Relying on another testing exception → its named carve-out.

## Coverage

- Test every shipped module unless a binding carve-out applies.
- Follow the project's test file naming convention.

## Test Behavior

- Assert outcomes, not implementation details.
- Use fixed inputs outside binding carve-outs.
- Control time-dependent inputs outside binding carve-outs.
- Keep tests independent of order and shared mutable state.
<!-- acr:end id=038f1ca62f562183118d50b2dbc027ccfd9b70cba2a7bbee8860f50150df8273 -->
