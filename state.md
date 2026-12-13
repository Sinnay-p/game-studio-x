# Studio X — implementation state

Last verified: 2026-12-13 (Europe/Athens). This is a handoff, not proof of runtime quality. Refresh against GitHub main, open PRs and exact-head CI before acting; repository evidence takes precedence over this snapshot.

## Near-term execution priority

Follow the [First Game Production roadmap](docs/studio-x/FIRST-GAME-ROADMAP.md) for the next dependency-ready implementation slice and the progress implementation protocol. Reconcile this handoff with current GitHub PRs before acting; a blocked live-engine prerequisite does not block the explicitly independent G2 creative-contract work. Preserve concurrent fixture-PR state updates.

## Product we are building

A local-first autonomous game factory, not a new game engine. Give it a game idea and authorized base assets in the Command Center, choose configured providers, authorize the budget and press Start. The factory should plan, generate consistent assets, implement a native Godot game, test actual gameplay and visuals, repair bounded failures, and deliver an inspectable playable local build with its source and evidence. Human intervention should normally be limited to initial direction, provider/cost permissions, final playtest and separate publication approval.

Use a small original 2D side-view survival/defense game as the first private validation project: escalating waves, one playable hero initially, abilities and distinctive ultimate, readable combat feedback, defeat/victory and restart. Expand to additional unlockable heroes, progression and bosses only after the core loop works. Do not commit private game content or assets to this public infrastructure repo. Validate reusability with a second materially different game.

## Current baseline

Main observed at c1d5f7124745c8787fb413434219509240b4c322; PRs #26–#48 merged. #48 exact head 4a8c8d69026e40ba742897e6e6998261c745f629 passed six checks (49162737933, 49162710512), clean Codex review and zero unresolved threads; merged-main runs 49170795252 and 49170728077 passed. #47 exact head 4cdcc3f272eabfde3b33fd3216ed57a71f46e46c passed six checks (49162242324, 49162200623), clean Codex review and zero unresolved threads; merged-main run 49162504680 passed. #46 exact head aabafc8b966975da94a809938285e42d7337c5c5 passed six checks (49161524296, 49161499360), clean Codex review and zero unresolved threads; merged-main run 49161876098 passed. #45 exact head 16e0ec65f8e439df2dc2a476f443ce2d586ebc71 passed six checks (49159378884, 49159374242), clean Codex review and zero unresolved threads; merged-main run 49161286516 passed. #44 exact head 2e381bb9b7986b92ccf061735ce2e764b2b89d83 passed six checks (49139659339, 49139647418), clean Codex review and zero unresolved threads; merged-main run 49139974853 passed. #43 exact head de03360c597aacb85b9d2929eca22d59829b2cfc passed all six checks (49131929442, 49131917643), clean Codex review and zero unresolved findings. Main checks browser-forms=in_progress, catalogue (3.10)=success, catalogue (3.12)=success, catalogue (3.10)=success, catalogue (3.12)=success, browser-forms=success. #42 exact head bd9a9cb1a9fba1e63cec61337e7c9ab883f02d36 passed six checks (49129827501, 49129832396) and clean exact-head Codex review; main checks catalogue (3.10)=in_progress, catalogue (3.12)=success, browser-forms=in_progress, catalogue (3.10)=success, catalogue (3.12)=success, browser-forms=in_progress. #41 agent handoff passed six exact-head checks and clean review. #40 final head 2ed5aed8de45f926c0d632ded1e55ffe6c4815d3 passed six checks (49124311091, 49124321092), 169 Python 3.12 tests, clean Codex review and zero unresolved findings; merged-main three checks passed (49128943365). #39 exact-head 8ec38bd94194e6c2d908caaa199e6d6c2ad005a8 passed six checks (49123729382, 49123740366), clean Codex review and zero unresolved threads. Merged-main checks: catalogue (3.10)=in_progress, browser-forms=in_progress, catalogue (3.12)=in_progress, browser-forms=success, catalogue (3.12)=success, catalogue (3.10)=success. #38 final head b19179b6d18850af785eb7001faa2250502ff638 passed six checks (49117903117, 49117907595), 166 Python 3.12 tests, clean Codex review and three resolved P2 threads; merged-main six checks passed (49121075525, 49121179462). #37 exact-head 9f2268f7b9f01d7f677ab15a6b86efaa43537f88 passed six checks (49115801809, 49115812602), clean Codex review and zero unresolved findings; merged-main six checks passed (49117035206, 49117075375). Merged-main Python 3.10/3.12 and browser checks passed (49113674539, 49113758933). #33 establishes the first-game roadmap; #34 adds Finish → Verify → Merge → Next. #31 exact-head 69a408ebe33f22e03506f1bc31474659ef0258dc passed push/PR checks #288/#289 and clean Codex review; merged-main checks #290 passed. #29 and #30 had clean exact-head Codex review; #30 push/PR checks #275/#276 and merged-main checks #277 passed. PR #25 corrected the #24 specialist test fixtures; its CI and main CI passed.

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
- G0 infrastructure: #32 merged at cfd9376; exact head 51e2a5a7858a4c1e56a8a47a357df8255e69755b passed all six checks and clean Codex review; roadmap-reference P2 resolved after integrating current main. Live Godot evidence is still outstanding.
- G0 runtime blocked until an operator supplies a trusted installed Godot image and non-root POSIX Docker environment. Run the documented fixture command and retain positive, movement-disabled and missing-action receipts before G1.
- G2a merged: #35 at 8b9dac7; exact head 22318b5289ba2bba68333c8df995e1236b1e401f passed six push/PR checks (49111484916, 49111488320), clean Codex review and zero unresolved threads. Pure creative transitions and history digest; no provider execution or human approval.
- G2b proposal merged: #36 at dea70f3e3e51a709047731aba0f28d2c7b57b7fe; exact head 0b5a18c3e598f725b08287e5117c1fa8a6528b0b passed six checks (49115161553, 49115171712), clean Codex review and zero unresolved threads. Post-merge main CI not yet verified in this snapshot. No paid calls or actual gameplay.
- G2b consolidated review/revision merged: #38 at 6820902. UTF-8 draft and finding validation, combined prompt budget and stale-draft/round-limit regressions passed. No live paid calls or production grant.
- Private creative runner merged: #39 at bcae1ba; existing plan, project lock and immutable records; max four provider calls, no automatic replay and exact-session approval/pivot/stop. No live provider calls or approved game evidence.
- Approved-concept handoff merged: #40 at ebd4467; exact approved option and reference inventory carried to a new unstarted factory plan. Regression passed; no actual production run or approval inferred. No open PRs observed at this baseline.
- UI readiness merged #42: actionable configuration, available UI on failed factory setup, browser tests and explicit unverified runtime state. No live engine or provider run.
- Creative decision UI merged #43: saved concepts, recommendation, review, provider receipts and exact digest-bound approve/pivot/stop; no provider or production action.
- Approved-plan UI merged #44; browser handoff is stable, digest-bound and does not authorize execution.
- Creative intake merged #45; private brief and reference snapshot, one-use scoped form token, no spend.
- Creative start merged #46: exact plan, startup fixture gate, bounded provider budget, immutable claim and single project-locked worker. No live provider or Godot execution observed.
- Approved production merged #47: exact plan/digest, separate approval and budget, shared worker and durable dispatch. Definition of Done now requires synchronized operator and agent documentation.
- Safe checkpoint guidance merged #48; no automatic replay or new worker.
- Active `studio-x/autonomous-test-drive`: test-first 5e4c502f4c7be9931aa4671c3c0fcbd5f8f662c5 (CI 49170800906 failed before implementation). Persisted private per-game Manual/Guided/Autonomous workflow preference, explicit fixed Survival Arena preset authorization after the existing G0 gate, optional diagnosed startup repair, required isolated survival_v1 observation of the exact selected candidate before source packaging. Same worker, immutable dispatch with settings revision and bounded budget; ordinary adapter cannot downgrade the test-drive QA policy. No actual provider spend or live Godot evidence. Updated operator runbook, Command Center, Factory reference, agent instructions and roadmap. Native desktop export remains unavailable; general arbitrary autonomous concepts and browser checkpoint continuation are not implemented. Next: exact-head CI/review, then operator-led local G0 and first authorized test drive, safe human playtest and desktop export only against observed needs.
- Next P0: operator-led G0 real Godot fixtures, then explicitly authorized real creative session, concept choice and first playable. [AGENTS.md](AGENTS.md) points the next agent to the [first-playable UAT runbook](docs/studio-x/RUN-GUIDE.md#first-playable-uat-agent-handoff). Required host: non-root POSIX operator, trusted local Docker daemon and preinstalled vetted Godot editor image; live Claude executable, dedicated key, approved budget and authorized private inputs for paid sessions. No real runtime or provider execution observed. Stop on missing prerequisites. No additional platform work without a concrete first-playable blocker. Native export and actual gameplay/visual verification still outstanding.
- Overnight Studio X automations observed paused; do not assume unattended execution or exclusive ownership. No provider spending or private game execution authorized.

## Remaining implementation, in dependency order

| ID | Deliverable | Acceptance gate |
|---|---|---|
| F1 | Finish animation pilot (#27) | Regression tests, native resource import/playback validation outstanding until observed |
| F2 | Deterministic gameplay QA | Bounded headless Godot scenario harness; independent observable input/state checks for combat, waves, damage, death/restart; fixture failures fail closed; no gameplay claims from startup alone |
| F3 | Balance and progression | Reproducible seeded simulation, configurable targets, wave/difficulty telemetry, evidence-based tuning; no fabricated balance metrics |
| F4 | Visual QA | Real isolated captures, screen/animation review, bounded repair and retest, exact candidate identity; human aesthetic verdict separate |
| F5 | Native executable export | Trusted pinned Godot/export templates; offline bounded build; artifact hashes and launch smoke; first local desktop target, then Android when justified |
| F6 | Factory UX completion | Guided production/progress, source download and conditional CLI recovery guidance merged; bounded test-drive settings and survival gate in active PR; browser resume/cancellation deferred unless a concrete UAT blocker requires them. No silent replay or spend. |
| F7 | High-fidelity art and native agent evolution | Multi-asset semantic scheduling, reference conditioning and animation consistency, optional audio provider; evaluate real agent delegation only with explicit permissions and bounded cost |
| F8 | First private game UAT | One end-to-end live run, actual input/playback, quality and rights evidence, manual playtest; verify failed/repaired path |
| F9 | Second game UAT | Demonstrate generalization with same factory, separate workspaces; measure actual time, cost and failures |
| F10 | Commercial readiness | Separate roadmap: monetization, telemetry, release compliance, store export; explicit release approval |

F2/F3 may be developed in separate small PRs; F4/F5 are not proof of fun. Do not overbuild an engine or introduce speculative infrastructure. Keep existing interactive workflows intact.

## Operating instructions for continuation

1. Read this file, CLAUDE.md, docs/studio-x/ROADMAP.md, docs/studio-x/AUTONOMOUS-FACTORY.md and relevant tests. Fetch latest main and inspect open PRs, CI and unresolved reviews.
2. Finish the active milestone before starting conflicting work. Use a focused branch and PR per milestone. Prefer exact-head green CI and static self-review; never bypass known failures, branch protection or ambiguity. If CI cannot be observed, leave PR open and record the reason.
3. Implement through testable seams, preserve default behavior, add regression tests, review standards and acceptance criteria. Record real test results versus mocks. No secrets, private media, unrestricted host execution, model billing or live provider runs without explicit authorization. Never publish games automatically.
4. Keep affected functionality, UI guidance, operator commands and relevant documentation synchronized in each PR per AGENTS.md. Update this file at each handoff: current main, active branch/PR/head, verified tests, open findings, exact next task and pending live gates. Do not fabricate progress. If a scheduled run cannot access GitHub, report the blocker instead of recreating work from stale context.
5. The user has authorized incremental implementation and merges for this project; scope is the current factory roadmap only, not external service spending or destructive changes.

## Entry points

- `./studio ui --factory-build --factory-godot-image "$GODOT_IMAGE_ID" --factory-budget-usd 0.50` (local operator setup required).
- `./studio factory build` and `continue-build` for CLI.
- `./studio test` and GitHub Studio X checks for regressions.
- [Factory documentation](docs/studio-x/AUTONOMOUS-FACTORY.md) · [Command Center](docs/studio-x/COMMAND-CENTER.md) · [Architecture roadmap](docs/studio-x/ROADMAP.md).

## Known constraints

No verified live authenticated Claude + ComfyUI + Godot end-to-end run yet. No actual gameplay, visual quality, export or rights certification. Provider budgets are estimates, not hard billing guarantees. Generated code is untrusted; never execute on a valuable host. Browser is local trusted-owner only. Current source candidate is not an exported executable.
