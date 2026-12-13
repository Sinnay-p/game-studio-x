# Studio X — implementation state

Last verified: 2026-12-13 (Europe/Athens). This is a handoff, not proof of runtime quality. Refresh against GitHub main, open PRs and exact-head CI before acting; repository evidence takes precedence over this snapshot.

## Product we are building

A local-first autonomous game factory, not a new game engine. Give it a game idea and authorized base assets in the Command Center, choose configured providers, authorize the budget and press Start. The factory should plan, generate consistent assets, implement a native Godot game, test actual gameplay and visuals, repair bounded failures, and deliver an inspectable playable local build with its source and evidence. Human intervention should normally be limited to initial direction, provider/cost permissions, final playtest and separate publication approval.

Use a small original 2D side-view survival/defense game as the first private validation project: escalating waves, one playable hero initially, abilities and distinctive ultimate, readable combat feedback, defeat/victory and restart. Expand to additional unlockable heroes, progression and bosses only after the core loop works. Do not commit private game content or assets to this public infrastructure repo. Validate reusability with a second materially different game.

## Current baseline

Main observed at b15de57c33a2bbee5ff53bed09f7cc922217ef27; PRs #26, #27 and #28 merged after successful push and PR CI. PR #25 corrected the #24 specialist test fixtures; its CI and main CI passed.

| Milestone | Evidence/status |
|---|---|
| Workspaces, upstream catalogue and interactive sessions | Existing control plane; exact session resume/locking reconciled in #23 |
| One-brief factory, bounded Claude generation, Godot source, offline startup smoke, repair/retest, source ZIP | #20 merged; experimental; real model/engine E2E not established |
| Pixel PNG/WAV generation and media provider | #21 merged, CI passed |
| Reference-aware local ComfyUI | #22 merged, CI passed; operator workflow and live validation required |
| Specialist profiles and advisory QA | #24 merged, #25 fixture correction passed; not native subagents |
| One-click local browser Command Center | #26 merged, both CI runs passed; real provider/engine run and visual inspection pending |
| Character animation and native SpriteFrames | #27 merged, exact-head CI passed; low-fidelity atlas pilot; actual playback pending |

## Active work

- Branch: studio-x/gameplay-contract-v1.
- Goal: first F2 slice — deterministic survival trace schema and assertions for movement, combat, wave advancement, damage, defeat and restart.
- Current implementation: pure trace evaluator and synthetic regression tests. A matching trace is explicitly NOT verified gameplay. CI not yet observed for this branch.
- Next: check exact-head CI and review, merge when green, then integrate an independent bounded Godot observer that injects actual inputs and collects scene observations. Do not trust model-authored success markers as gameplay certification.

## Remaining implementation, in dependency order

| ID | Deliverable | Acceptance gate |
|---|---|---|
| F1 | Finish animation pilot (#27) | Regression tests, native resource import/playback validation outstanding until observed |
| F2 | Deterministic gameplay QA | Bounded headless Godot scenario harness; independent observable input/state checks for combat, waves, damage, death/restart; fixture failures fail closed; no gameplay claims from startup alone |
| F3 | Balance and progression | Reproducible seeded simulation, configurable targets, wave/difficulty telemetry, evidence-based tuning; no fabricated balance metrics |
| F4 | Visual QA | Real isolated captures, screen/animation review, bounded repair and retest, exact candidate identity; human aesthetic verdict separate |
| F5 | Native executable export | Trusted pinned Godot/export templates; offline bounded build; artifact hashes and launch smoke; first local desktop target, then Android when justified |
| F6 | Factory UX completion | Browser-safe continuation of verified checkpoints, explicit interruption reconciliation, cancellation semantics, evidence views, download/export; no silent replay or spend |
| F7 | High-fidelity art and native agent evolution | Multi-asset semantic scheduling, reference conditioning and animation consistency, optional audio provider; evaluate real agent delegation only with explicit permissions and bounded cost |
| F8 | First private game UAT | One end-to-end live run, actual input/playback, quality and rights evidence, manual playtest; verify failed/repaired path |
| F9 | Second game UAT | Demonstrate generalization with same factory, separate workspaces; measure actual time, cost and failures |
| F10 | Commercial readiness | Separate roadmap: monetization, telemetry, release compliance, store export; explicit release approval |

F2/F3 may be developed in separate small PRs; F4/F5 are not proof of fun. Do not overbuild an engine or introduce speculative infrastructure. Keep existing interactive workflows intact.

## Operating instructions for continuation

1. Read this file, CLAUDE.md, docs/studio-x/ROADMAP.md, docs/studio-x/AUTONOMOUS-FACTORY.md and relevant tests. Fetch latest main and inspect open PRs, CI and unresolved reviews.
2. Finish the active milestone before starting conflicting work. Use a focused branch and PR per milestone. Prefer exact-head green CI and static self-review; never bypass known failures, branch protection or ambiguity. If CI cannot be observed, leave PR open and record the reason.
3. Implement through testable seams, preserve default behavior, add regression tests, review standards and acceptance criteria. Record real test results versus mocks. No secrets, private media, unrestricted host execution, model billing or live provider runs without explicit authorization. Never publish games automatically.
4. Update this file at each handoff: current main, active branch/PR/head, verified tests, open findings, exact next task and pending live gates. Do not fabricate progress. If a scheduled run cannot access GitHub, report the blocker instead of recreating work from stale context.
5. The user has authorized incremental implementation and merges for this project; scope is the current factory roadmap only, not external service spending or destructive changes.

## Entry points

- `./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" --factory-budget-usd 0.50` (local operator setup required).
- `./studio factory build` and `continue-build` for CLI.
- `./studio test` and GitHub Studio X checks for regressions.
- [Factory documentation](docs/studio-x/AUTONOMOUS-FACTORY.md) · [Command Center](docs/studio-x/COMMAND-CENTER.md) · [Architecture roadmap](docs/studio-x/ROADMAP.md).

## Known constraints

No verified live authenticated Claude + ComfyUI + Godot end-to-end run yet. No actual gameplay, visual quality, export or rights certification. Provider budgets are estimates, not hard billing guarantees. Generated code is untrusted; never execute on a valuable host. Browser is local trusted-owner only. Current source candidate is not an exported executable.
