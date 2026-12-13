# First Game Production — focused delivery roadmap

Status: proposed implementation priority, 2026-12-13. This is the near-term execution plan for Studio X; the broader [architecture roadmap](ROADMAP.md) remains valid. [state.md](../../state.md) is the mutable implementation handoff, not a second roadmap. Always reconcile it against live GitHub evidence before starting work.

## Objective and scope

Deliver one original, private, playable Godot 4 desktop game candidate through the factory. Target a 3–4-day creative/production sprint **after** operator prerequisites and minimum technical gates are met, not a guaranteed schedule or a Steam release promise. Start with one distinctive 2D survival/defense mechanic, one hero, a small enemy set, a short complete start/challenge/resolution loop, restart and readable feedback. A name, theme, exact mechanics, art direction, progression and commercial decisions are hypotheses until approved. Prefer cutting scope to postponing playability. No paid providers, private data in the public fork, unsafe host execution or publication without separate authorization.

Measure time to first playable, time per accepted iteration, observed gameplay/visual defects, repair attempts, approved asset coverage, and actual provider costs only where available. Never invent metrics. Success is a playable candidate and human feedback, not code volume or a green startup check.

## Reuse upstream, add only the missing orchestration

Claude Code Game Studios is the existing game-development intelligence layer; Godot is the engine. Studio X is an additive control plane, not a replacement for either. Preserve .claude, project.yaml, hooks, workflow catalogue, engine references, skills and agent definitions. Discover/read the pinned trusted catalogue and use existing config resolution and mandatory approval categories. Do not execute discovered hooks or agent instructions merely to index them.

| Need | Existing upstream capability | Studio X refinement |
|---|---|---|
| Creative discovery and critique | /brainstorm, creative-director, game-designer, CD-PILLARS, TD-FEASIBILITY, PR-SCOPE, AD-CONCEPT-VISUAL | Persist options, independent review receipts, revision rounds, user decision and exact artifact approval |
| Rapid fun validation | /prototype (browser or engine path), /next-step, prototyper | Isolated execution adapter, retained playable artifact and evidence, proceed/pivot/kill checkpoint |
| Coherent visual identity | /art-bible, /asset-spec, /asset-audit, art-director, AD-ART-BIBLE | Reference-aware generation, versioned asset inventory and consistency checks, explicit rights provenance |
| Mechanics and production plan | /map-systems, /design-system, /design-review, /ux-design, /create-stories, /story-readiness, /sprint-plan | Bind approved design to dependency-ordered stories, acceptance and bounded execution |
| Implement and test | /dev-story, /code-review, /story-done, /vertical-slice, Godot specialists, /smoke-check, /regression-suite | Durable orchestration and safe local runtime; candidate-specific gameplay, capture, repair and export receipts |
| Stage/quality gates | /gate-check, /playtest-report, /balance-check, /milestone-review, /scope-check | Evidence-linked state, human verdict, safe resume and progress dashboard |

The upstream workflow catalogue and director gate definitions are authoritative for per-project steps. Existing Studio X specialist profiles are text excerpts, not native agents. First use bounded, separate role calls through the current provider seam. Native skill/agent execution is a later adapter only if required for the first game; validate its actual supported CLI interface, permissions and isolation before enabling it. Never claim that a profile call executed an upstream skill. Do not create another game design framework or duplicate upstream story records.

Use a lean first-game scope, guided creative decisions, and full review selectively during concept/art approval where upstream supports it; choose the effective upstream configuration explicitly and preserve every required gate for that configuration. Only after an explicit production approval may bounded implementation proceed autonomously within the approved scope and upstream mandatory prompts. A skipped question is not approval.

## Prioritized dependency graph

Two tracks can progress in parallel when they do not touch the same active work: technical readiness (G0–G1) and creative planning (G2–G3). G4 and later require their stated gates. A gate marked implemented is not runtime-verified until actual evidence exists.

| ID | Depends on | Priority / deliverable | Acceptance evidence |
|---|---|---|---|
| G0 | Existing F2 | P0 — finish active PR #32 and real engine preflight | Exact-head CI and material review findings resolved; run positive, movement-disabled and missing-action fixtures in trusted offline Godot image; retain image ID, harness digest, candidate manifests, logs and expected outcomes. Fix real engine issues. |
| G1 | G0 | P0 — first playable delivery seam | Opt-in observer applied to exact selected candidate including repaired source; distinguish missing instrumentation, mismatch and infrastructure failure. Export one desktop debug target using pinned trusted Godot/templates in isolation; artifact hash and launch smoke. Keep source ZIP path unchanged. |
| G2 | Existing planning seam | P0 — creative intelligence loop | Reuse brainstorm/director role guidance, with distinct proposal, skeptical review and revision calls; user can choose/pivot/stop; immutable draft/review/decision links and explicit approval of exact revision; bounded rounds and no provider calls without consent. |
| G3 | G2 draft; G0 for engine prototype | P0 — concept and mechanics prototype | At least two viable options and differentiator, scope cuts, falsifiable fun hypothesis, quick prototype of the chosen mechanic; actual playable evidence and human proceed/pivot/kill. Browser prototype allowed if useful, not a substitute for Godot runtime gate. |
| G4 | G2, G3 approved | P0 — asset foundation and production brief | Reuse upstream concept, art bible, system/UX specs and asset specs; version-bound manifest connects approved artifacts and rights evidence. One reference-conditioned hero sheet, representative environment, enemy silhouette, combat VFX/HUD samples and sound direction; human approves visual identity. Use placeholders only when explicit. |
| G5 | G1, G4 | P0 — autonomous story-to-playable loop | Upstream story dependencies/acceptance linked to bounded run; test-first small changes; each accepted gameplay increment yields playable snapshot, logs, tests, exact candidate hash and rollback checkpoint. Repair only diagnosed faults, limit retries, stop on ambiguity. |
| G6 | G5 first candidate | P1 — visual QA and balancing | Real isolated screen captures and animation observation from the same candidate; separately record objective defects and human aesthetic judgment. Seeded telemetry and configurable balance targets, no synthetic metrics represented as gameplay. Fix/retest with before/after evidence. |
| G7 | G5, G6 | P0 — first-game UAT | One complete private build, verified launch and core loop, manual playtest, feedback, known issues and rights inventory. Deliver local executable and source; no public upload. |
| G8 | G7 | P2 — decide commercial next step | Proceed/pivot/kill based on playtest; Steam readiness, platform rules, store assets, release permissions and any fees are a separate human decision. Second game and generalized multi-engine support after this proof. |

G0 baseline: #31 merged at 5eab2c1cb8ea4772e086933fc672d8f18a439a70. #32 open when this roadmap was drafted; its exact-head push/PR checks passed but review is not confirmed on that exact head. No trusted live Godot fixture execution yet established. Do not override that gate. G2 can be built and tested with synthetic provider responses without waiting for G0; real game production remains gated.

### First implementation slices (do not build all at once)

1. G0: finish existing fixture PR, reconcile outstanding findings, run the operator-provided trusted image when available. Do not make a competing observer branch.
2. G2a: pure versioned creative-round contract and deterministic transitions (proposal -> review -> revision -> awaiting_decision -> approved / pivoted / stopped). Regression tests for unresolved blocking feedback, stale approval and exhausted round budget. No model execution.
3. G2b: use existing bounded provider and specialist-profile seams for one Creative Director draft, distinct Creative/Technical/Art/Producer challenge roles chosen from the upstream catalogue, and one revision. Separate role receipts and exact input digests. Start with a fixed maximum of two review/revision rounds per approved planning session; configurable only within explicit policy. No free-running agent graph.
4. G2c: expose draft/options/critique/revision/approval in the existing Command Center. Reuse local owner authorization, one-time actions and workspace locks. Preserve interactive and V1 paths by default.
5. G1 and G3/G4: implement only the minimal runtime/export and asset integration needed for the chosen game, with real evidence. Extend through narrow focused PRs.
6. G5–G7: one story at a time, play each accepted increment. Do not spend weeks on generic features before the first playable.

## Creative gate and production contract

A creative session must keep the original idea and authorized reference snapshot, the effective upstream configuration and hashes, competing options with tradeoffs, a recommendation, review findings with blocking/nonblocking status and concrete evidence, a revision that addresses each finding or records a user-approved disposition, and a human decision bound to the reviewed revision digest. Missing source evidence is explicit; market claims must be sourced or labeled hypotheses. Avoid circular agreement between identical prompts. Separate role calls are independent contexts, not guaranteed independent judgment.

Keep upstream artifacts in their standard private paths. Add only a small versioned Studio X approval manifest referencing their exact digests, asset inventory/rights status, scope and ordered story IDs, test expectations and execution policy. Changed inputs invalidate dependent approvals; completed receipts are never silently mutated. Mandatory upstream always-ask decisions, material creative changes, spend, external sharing and publication remain user gates. A user can approve, request revision, pivot or stop. No approval inferred from inactivity, no endless debate.

## Timeboxed first-game sprint (target, not promise)

- Day 1: concept, challenge rounds, approval, small mechanics prototype that can be played; decide proceed/pivot/kill.
- Day 2: approve visual reference kit and production brief, playable core loop with temporary or approved assets; cut features that threaten the deadline.
- Day 3: integrate representative art/audio, combat feedback and minimal progression; test and play new snapshots.
- Day 4: fix critical issues, balance and polish, export/launch check, human playtest, local candidate and explicit unresolved issues.

A missed checkpoint triggers scope reduction, diagnosis or a stop decision, not an automatic schedule extension. Do not require a fully finished art library before testing the core mechanic.

## Progress implementation protocol (every agent/session/authorized scheduled iteration)

1. Refresh main, this roadmap, state.md, CLAUDE.md, applicable upstream skill/gate definitions and exact tests. Reconcile open PRs, branch heads, CI and unresolved review threads; GitHub is authoritative over stale state. Check for active work before claiming an item. If another worker owns it, skip; no parallel writers on the same task/workspace.
2. Pick the first unblocked dependency-ready slice above. If a runtime-only prerequisite is unavailable, record it as blocked and select an explicitly independent slice (G2a is allowed while G0 awaits operator evidence). Never mark blocked dependencies complete to advance.
3. Record task ID, scope/acceptance, base SHA, branch, expected outputs, tests and permission boundaries. One branch/PR per slice; use a lease/expected head for writes where available, no force push. If ownership is ambiguous, stop rather than create duplicate work.
4. Test-first at the public seam, implement minimal changes, preserve existing behavior and upstream compatibility; review diff against scope and coding standards. Run targeted tests and full regression CI. Live gameplay requires actual isolated engine observations; mocked fixtures, code review and source ZIP are distinct evidence.
5. Commit with Conventional Commits and task ID, push a focused PR. Check exact-head push and PR CI, review and material unresolved findings; after any fix recheck the new head. Merge only with authorized scope, applicable branch protections and verified checks. Record main CI after merge when available; stop subsequent dependent work on failure.
6. In the same PR or a dedicated non-conflicting handoff commit, refresh state.md with task ID, previous/current main SHA, branch/PR and head, commits, check IDs/results, review findings and dispositions, evidence type/identity, explicit limitations, and next unblocked task. A handoff may record its preceding implementation SHA; reconcile final head from GitHub on resume. Do not overwrite another PR's state changes.
7. Report accepted output, evidence, remaining risks and exact next action. Stop after one bounded iteration, when no dependency-ready item exists, when cost/iteration budget is exhausted, or when human decision is required. No background work or scheduling implied by this document. Scheduling requires an explicitly enabled runner; it follows the same protocol and does not expand permissions.

### Finish → Verify → Merge → Next (mandatory working agreement)

Prefer finishing existing work over starting new features. At the start of every implementation session, and before selecting another slice, inspect open PRs and active branches, review ownership, exact-head CI and unresolved findings.

- Finish: resume the existing branch/PR for the current slice; fix applicable findings, keep the scope small and avoid duplicate or abandoned PRs. At most one active implementation PR per dependency track unless a recorded, genuinely independent exception is necessary.
- Verify: self-review, run targeted and regression checks, obtain applicable exact-head reviews, and resolve material findings. A new commit invalidates earlier head-specific verification. Never infer success from stale checks or synthetic evidence.
- Merge: prioritize merging the verified, authorized PR; respect branch protection and preserve concurrent changes. Check merged-main CI when available and record the result. Never close an unfinished PR merely to reduce the open count.
- Next: refresh state.md and select the next dependency-ready slice only after the preceding work in that track is merged and its required gates are satisfied. If a PR is blocked (including CI/review pending, another active owner or unavailable runtime), record the blocker, owner if known, next action and evidence; an explicitly independent slice may proceed without modifying the blocked branch or bypassing dependencies. Do not accumulate speculative work while waiting.

This is a repository workflow guideline, not an executable hook or an automatic merge authorization. It applies to human-directed, agent and authorized scheduled iterations. Existing upstream hooks, protected-branch checks and human creative approvals remain unchanged. Introduce enforcement only if repeated violations justify a small, tested mechanism.

Progress states: pending, active, blocked, implemented, verified, accepted. A pending implementation is not an active claim; a green fixture is not live verification; creative acceptance is human. Preserve prior evidence and record supersession rather than rewriting history. The existing per-game session state (production/session-state/active.md and upstream story/sprint records) remains authoritative for game work; state.md describes control-plane progress. Private artifacts stay outside this public repo.

Future minimal automation: a read-only next-task resolver over stable IDs/dependencies plus a versioned execution receipt, then atomic task claims/reconciliation if multiple runners are actually needed. Test stale/duplicate claims, blocked dependency, interruption and approval invalidation before enabling automated scheduling. No new generic workflow engine until a real first-game bottleneck warrants it.

## Explicitly deferred

Multi-engine runtime adapters, Android/iOS, generalized high-scale distributed scheduling, commercial analytics, gacha monetization, multiple games, multiplayer, large content catalogues, autonomous publication. These are not blockers to the first local playable. Re-evaluate only after first-game UAT or a concrete need.
