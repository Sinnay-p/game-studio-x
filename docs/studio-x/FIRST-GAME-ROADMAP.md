# First Game Production — focused delivery roadmap

Status: user-approved playable-first priority, revised 2026-12-13. This is the near-term execution plan for Studio X; the broader [architecture roadmap](ROADMAP.md) remains valid. [state.md](../../state.md) is the mutable implementation handoff, not a second roadmap. Always reconcile it against live GitHub evidence before starting work.

## Objective and scope

Deliver one original, private, playable Godot 4 desktop game candidate through the factory. Target a 3–4-day creative/production sprint **after** operator prerequisites and minimum technical gates are met, not a guaranteed schedule or a Steam release promise. Start with one distinctive 2D survival/defense mechanic, one hero, a small enemy set, a short complete start/challenge/resolution loop, restart and readable feedback. A name, theme, exact mechanics, art direction, progression and commercial decisions are hypotheses until approved. Prefer cutting scope to postponing playability. No paid providers, private data in the public fork, unsafe host execution or publication without separate authorization.

Measure time to first playable, time per accepted iteration, observed gameplay/visual defects, repair attempts, approved asset coverage, and actual provider costs only where available. Never invent metrics. Success is a playable candidate and human feedback, not code volume or a green startup check.

## Reuse upstream, add only the missing orchestration

Claude Code Game Studios is the existing game-development intelligence layer; Godot is the engine. Studio X is an additive control plane, not a replacement for either. Preserve .claude, project.yaml, hooks, workflow catalogue, engine references, skills and agent definitions. Discover/read the pinned trusted catalogue and use existing config resolution and mandatory approval categories. Do not execute discovered hooks or agent instructions merely to index them.

| Need | Existing upstream capability | Studio X refinement |
|---|---|---|
| Creative discovery and critique | /brainstorm, creative-director, game-designer, CD-PILLARS, TD-FEASIBILITY, PR-SCOPE, AD-CONCEPT-VISUAL | Persist options, one consolidated critique, bounded revision and exact human decision |
| Rapid fun validation | /prototype (browser or engine path), /next-step, prototyper | Isolated execution adapter, retained playable artifact and evidence, proceed/pivot/kill checkpoint |
| Coherent visual identity | /art-bible, /asset-spec, /asset-audit, art-director, AD-ART-BIBLE | Reference-aware generation, versioned asset inventory and consistency checks, explicit rights provenance |
| Mechanics and production plan | /map-systems, /design-system, /design-review, /ux-design, /create-stories, /story-readiness, /sprint-plan | Bind approved design to dependency-ordered stories, acceptance and bounded execution |
| Implement and test | /dev-story, /code-review, /story-done, /vertical-slice, Godot specialists, /smoke-check, /regression-suite | Durable orchestration and safe local runtime; candidate-specific gameplay, capture, repair and export receipts |
| Stage/quality gates | /gate-check, /playtest-report, /balance-check, /milestone-review, /scope-check | Existing evidence-linked state, human verdict and safe resume; dashboard enhancements only after a demonstrated need |

The upstream workflow catalogue and director gate definitions are authoritative for per-project steps. Existing Studio X specialist profiles are text excerpts, not native agents. For the first game, use one Creative Director proposal and one separate consolidated critical review covering creative, technical, art and production perspectives. Reuse trusted upstream guidance; a consolidated call is not four independent reviews or a substitute for any mandatory upstream gate. Split calls only when playtest or review evidence demonstrates a material gap, or the effective upstream configuration requires separate gates. Native skill/agent execution is a later adapter only if required for the first game; validate its actual supported CLI interface, permissions and isolation before enabling it. Never claim that a profile call executed an upstream skill. Do not create another game design framework or duplicate upstream story records.

Use a lean first-game scope, guided creative decisions, and full review selectively during concept/art approval where upstream supports it; choose the effective upstream configuration explicitly and preserve every required gate for that configuration. Only after an explicit production approval may bounded implementation proceed autonomously within the approved scope and upstream mandatory prompts. A skipped question is not approval.

## Prioritized dependency graph

Two tracks can progress in parallel when they do not touch the same active work: technical readiness (G0–G1) and creative planning (G2–G3). G4 and later require their stated gates. A gate marked implemented is not runtime-verified until actual evidence exists.

| ID | Depends on | Priority / deliverable | Acceptance evidence |
|---|---|---|---|
| G0 | Existing F2 | P0 — real engine preflight (#32 infrastructure merged) | Exact-head CI and material review findings resolved; run positive, movement-disabled and missing-action fixtures in trusted offline Godot image; retain image ID, harness digest, candidate manifests, logs and expected outcomes. Fix real engine issues. |
| G1 | G0 | P0 — first playable delivery seam | Opt-in observer applied to exact selected candidate including repaired source; distinguish missing instrumentation, mismatch and infrastructure failure. Export one desktop debug target using pinned trusted Godot/templates in isolation; artifact hash and launch smoke. Keep source ZIP path unchanged. |
| G2 | Existing planning seam | P0 — creative intelligence loop | Reuse the merged proposal and contract, add one skeptical review covering the four perspectives, revise only when needed and re-review the changed draft. Preserve exact human approval, blocking findings, round and cost limits, and upstream mandatory gates. |
| G3 | G2 draft; G0 for engine prototype | P0 — concept and mechanics prototype | At least two viable options and differentiator, scope cuts, falsifiable fun hypothesis, quick prototype of the chosen mechanic; actual playable evidence and human proceed/pivot/kill. Browser prototype allowed if useful, not a substitute for Godot runtime gate. |
| G4 | G2, G3 approved | P0 — asset foundation and production brief | Reuse upstream concept, art bible, system/UX specs and asset specs; version-bound manifest connects approved artifacts and rights evidence. One reference-conditioned hero sheet, representative environment, enemy silhouette, combat VFX/HUD samples and sound direction; human approves visual identity. Use placeholders only when explicit. |
| G5 | G1, G4 | P0 — autonomous story-to-playable loop | Upstream story dependencies/acceptance linked to bounded run; test-first small changes; each accepted gameplay increment yields playable snapshot, logs, tests, exact candidate hash and rollback checkpoint. Repair only diagnosed faults, limit retries, stop on ambiguity. |
| G6 | G5 first candidate | P1 — visual QA and balancing | Real isolated screen captures and animation observation from the same candidate; separately record objective defects and human aesthetic judgment. Seeded telemetry and configurable balance targets, no synthetic metrics represented as gameplay. Fix/retest with before/after evidence. |
| G7 | G5, G6 | P0 — first-game UAT | One complete private build, verified launch and core loop, manual playtest, feedback, known issues and rights inventory. Deliver local executable and source; no public upload. |
| G8 | G7 | P2 — decide commercial next step | Proceed/pivot/kill based on playtest; Steam readiness, platform rules, store assets, release permissions and any fees are a separate human decision. Second game and generalized multi-engine support after this proof. |

Guided browser baseline: #42–#48 merged, covering readiness, exact concept decision, stable handoff, intake, authorized creative and separately authorized production. Build Progress checkpoint guidance uses existing CLI continuation rather than adding another paid execution path. The fixed Survival Arena Autonomous Test Drive adds a per-game mode preference, optional diagnosed startup repair and required exact-candidate survival observation before source packaging. Manual and Guided remain available; no automatic desktop export or ambiguous replay. Real provider, Godot, playtest and desktop export evidence remain outstanding. Prioritize the first local run and only reproduced blockers.

G0 baseline: #31 and #32 infrastructure merged; #32 exact-head six checks and review passed. No trusted live Godot fixture execution yet established. G2a #35 and G2b proposal #36 merged; #36 exact-head checks and review passed. This is not a live creative provider run or approved game concept. Do not override that gate. G2 can be built and tested with synthetic provider responses without waiting for G0; real game production remains gated.

### Playable-first execution order (supersedes the previous slice order)

1. **G0 / G2b, independently:** prioritize actual Godot fixtures using the documented trusted operator setup. In the creative track, keep the merged proposal and deterministic contract. Add only a single consolidated challenge call with explicit findings and bounded revision when needed. Use the existing provider and specialist seams; retain the exact reviewed draft, essential provider/cost receipts and approval. Maximum two review rounds remains unchanged. No automatic retry of an interrupted paid attempt. No separate orchestration graph, scheduler or four-call review by default.
2. **G3 — choose and play:** obtain a human choice of concept and mechanic, use upstream /prototype or the existing factory path to create the smallest playable Godot loop, with explicitly authorized placeholders if useful. Run and observe actual movement, combat, waves, defeat and restart; decide proceed/pivot/kill. Browser experiments may inform fun but never satisfy the Godot gate.
3. **G4/G5 — build the first game:** reuse approved art direction, existing asset generation and upstream design/story workflows. Add the minimum asset kit and implement one playable increment at a time; require explicit production approval and preserve mandatory upstream decisions. Use existing Command Center or CLI; add only the UI actions necessary to complete the live flow safely. Keep G1's exact-candidate observer and isolated runtime requirements; complete the minimal desktop export before G7, rather than polishing export tooling before the first mechanic is played.
4. **G6/G7 — play, improve, deliver:** observe real visuals, animation and difficulty; fix only material issues, run regression and launch checks, export one private desktop candidate with source, evidence, known issues and rights inventory. Human UAT determines whether to continue.
5. **G2c / platform evolution:** defer the full Creative Command Center, multi-agent orchestration, generalized retry infrastructure, advanced dashboards and other platform improvements until a concrete first-game bottleneck is observed. A minimal approval/evidence action is allowed earlier only when the existing interface cannot safely support the next playable increment. Failure reconciliation for authorized live calls, workspace isolation, budget and approval controls remain prerequisites, not optional polish.
6. **G8:** commercial decisions and second-game generalization after first-game UAT; separate authorization.

### Anti-overengineering working agreement

**Playable first, platform second.** Reuse before build; YAGNI; choose the smallest testable change that enables a playable increment, measurable delivery improvement or essential safety. Before adding an abstraction, agent call, UI, or workflow layer, identify the concrete current bottleneck, the existing capability considered, and the simplest acceptance evidence. If none exists, defer it. Prefer direct composition of existing APIs over a generic engine; automate proven workflows, not hypothetical ones. Do not equate PR count or passing mocked tests with playable progress. Do not waive isolation, rights, authorization, exact-candidate evidence, required upstream gates or real playtesting in the name of simplicity. Apply this guideline at the same session/task-selection checkpoint as Finish → Verify → Merge → Next.

## Creative gate and production contract

A creative session must keep the original idea and authorized reference snapshot, the effective upstream configuration and hashes, competing options with tradeoffs, a recommendation, review findings with blocking/nonblocking status and concrete evidence, a revision that addresses each finding or records a user-approved disposition, and a human decision bound to the reviewed revision digest. Missing source evidence is explicit; market claims must be sourced or labeled hypotheses. Avoid circular agreement between identical prompts. A consolidated review covers four perspectives but is one model context, not independent judgment. Use separate calls only when justified by evidence or required upstream gates.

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
6. Update affected operator instructions, UI commands and functionality references in the same functional PR, as required by AGENTS.md. In the same PR or a dedicated non-conflicting handoff commit, refresh state.md with task ID, previous/current main SHA, branch/PR and head, commits, check IDs/results, review findings and dispositions, evidence type/identity, explicit limitations, and next unblocked task. A handoff may record its preceding implementation SHA; reconcile final head from GitHub on resume. Do not overwrite another PR's state changes.
7. Report accepted output, evidence, remaining risks and exact next action. Stop after one bounded iteration, when no dependency-ready item exists, when cost/iteration budget is exhausted, or when human decision is required. No background work or scheduling implied by this document. Scheduling requires an explicitly enabled runner; it follows the same protocol and does not expand permissions.

### Finish → Verify → Merge → Next (mandatory working agreement)

Prefer finishing existing work over starting new features. At the start of every implementation session, and before selecting another slice, inspect open PRs and active branches, review ownership, exact-head CI and unresolved findings.

- Finish: resume the existing branch/PR for the current slice; fix applicable findings, keep the scope small and avoid duplicate or abandoned PRs. At most one active implementation PR per dependency track unless a recorded, genuinely independent exception is necessary.
- Verify: self-review, run targeted and regression checks, obtain applicable exact-head reviews, and resolve material findings. A new commit invalidates earlier head-specific verification. Never infer success from stale checks or synthetic evidence.
- Merge: prioritize merging the verified, authorized PR; respect branch protection and preserve concurrent changes. Check merged-main CI when available and record the result. Never close an unfinished PR merely to reduce the open count.
- Next: refresh state.md and select the next dependency-ready slice only after the preceding work in that track is merged and its required gates are satisfied. If a PR is blocked (including CI/review pending, another active owner or unavailable runtime), record the blocker, owner if known, next action and evidence; an explicitly independent slice may proceed without modifying the blocked branch or bypassing dependencies. Do not accumulate speculative work while waiting.

This is a repository workflow guideline, not an executable hook or an automatic merge authorization. It applies to human-directed, agent and authorized scheduled iterations. Existing upstream hooks, protected-branch checks and human creative approvals remain unchanged. Introduce enforcement only if repeated violations justify a small, tested mechanism.

Progress states: pending, active, blocked, implemented, verified, accepted. A pending implementation is not an active claim; a green fixture is not live verification; creative acceptance is human. Preserve prior evidence and record supersession rather than rewriting history. The existing per-game session state (production/session-state/active.md and upstream story/sprint records) remains authoritative for game work; state.md describes control-plane progress. Private artifacts stay outside this public repo.

Future automation is deferred until first-game evidence identifies a bottleneck. If needed, start with a read-only next-task resolver over existing state; add atomic claims only for demonstrated concurrent-runner needs. No generic workflow engine before first-game UAT.

## Explicitly deferred

Full Creative Command Center redesign, separate director calls by default, generalized agent graphs, advanced dashboards, speculative evidence infrastructure, multi-engine runtime adapters, Android/iOS, generalized high-scale distributed scheduling, commercial analytics, gacha monetization, multiple games, multiplayer, large content catalogues, autonomous publication. These are not blockers to the first local playable. Re-evaluate only after first-game UAT or a concrete need.
