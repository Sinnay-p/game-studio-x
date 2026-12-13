# Studio X — implementation state

Last verified: 2026-12-13 (Europe/Athens). This is a handoff, not proof of runtime quality. Refresh against GitHub main, open PRs and exact-head CI before acting; repository evidence takes precedence over this snapshot.

## Near-term execution priority

Follow the [First Game Production roadmap](docs/studio-x/FIRST-GAME-ROADMAP.md) for the next dependency-ready implementation slice and the progress implementation protocol. Reconcile this handoff with current GitHub PRs before acting; a blocked live-engine prerequisite does not block the explicitly independent G2 creative-contract work. Preserve concurrent fixture-PR state updates.

## Product we are building

A local-first autonomous game factory, not a new game engine. Give it a game idea and authorized base assets in the Command Center, choose configured providers, authorize the budget and press Start. The factory should plan, generate consistent assets, implement a native Godot game, test actual gameplay and visuals, repair bounded failures, and deliver an inspectable playable local build with its source and evidence. Human intervention should normally be limited to initial direction, provider/cost permissions, final playtest and separate publication approval.

Use a small original 2D side-view survival/defense game as the first private validation project: escalating waves, one playable hero initially, abilities and distinctive ultimate, readable combat feedback, defeat/victory and restart. Expand to additional unlockable heroes, progression and bosses only after the core loop works. Do not commit private game content or assets to this public infrastructure repo. Validate reusability with a second materially different game.

## Current baseline

Main observed at 1aa666e3ff66eba3afd39638ba19622755da492d; PRs #26–#31 and #33 merged. Main CI #303 (49104953655) passed; #33 establishes the first-game roadmap. #31 exact-head 69a408ebe33f22e03506f1bc31474659ef0258dc passed push/PR checks #288/#289 and clean Codex review; merged-main checks #290 passed. #29 and #30 had clean exact-head Codex review; #30 push/PR checks #275/#276 and merged-main checks #277 passed. PR #25 corrected the #24 specialist test fixtures; its CI and main CI passed.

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

- F2 first slice: #29 merged; pure deterministic survival trace evaluator and synthetic regression tests passed CI. A matching trace is not verified gameplay.
- #30 merged at bf9fef8f8568e66872a7e6898f4382d69045e441; historical P2 in #20 (4900748027) replied to and resolved after main CI passed.
- #24's historical P2 fixture finding was corrected by merged #25; verified CI and current fixtures, replied and resolved.
- #31 merged: bounded survival observer and offline runtime seam; the P2 manifest-fixture schema finding was fixed at 69a408e, verified in CI and resolved. No real Godot execution established.
- Active F2 validation: [PR #32](https://github.com/Sinnay-p/game-studio-x/pull/32), branch studio-x/survival-live-fixture-v1, implementation snapshot 76fff9e253468b3a9311f6f4ced1019b29a5dd6d (test-first commit bd766d547bc93167782ca79792e91ccfc3d14970; red CI not observed). Three independent public fixtures, explicit live-engine command, exact negative failure set and candidate/harness/image/seed binding; offline regressions. Push #307 (49105450296) and PR #308 (49105454013) passed on implementation snapshot. Earlier clean Codex review applies only to a12910c; final-head CI and refreshed Codex review pending. No live-engine observation established.
- Next: verify/fix #32 exact-head CI and review, merge only when safe. Run the documented fixture command with an already installed trusted Godot image under a non-root POSIX operator; retain positive, movement-disabled and missing-action receipts. Fix any actual engine compatibility issues, then wire validated observation into opt-in automatic factory QA and exact candidate selection before F3 seeded balance. F4 visual QA and F5 export remain dependency-ordered. No provider spending, private game data or untrusted host execution.
- G2a active independently on `studio-x/creative-contract-v1` at c765bcfe9f440371917562cd8eab7a2e561eaf58: test-first contract only; no implementation, CI or PR confirmed at this snapshot. Next: reconcile ownership and implement existing public contract; do not duplicate branch.
- Overnight Studio X automations observed paused; do not assume unattended execution or exclusive ownership. No provider spending or private game execution authorized.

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
