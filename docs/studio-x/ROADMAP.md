# Game Studio X roadmap

**Current delivery priority:** [First Game Production — focused roadmap and progress implementation protocol](FIRST-GAME-ROADMAP.md). Use its G0–G8 dependency order for near-term implementation. The milestones below describe the broader architecture and are not all prerequisites for the first playable. Reconcile live state and open PRs before selecting work.

Status: incremental delivery. See [current implementation state and handoff](../../state.md) for verified milestones, active PRs, next tasks and outstanding gates. Upstream Claude Code Game Studios remains the game-development intelligence layer; Studio X adds a local-first, multi-project production control plane. No claim of autonomous production until real runs and evidence demonstrate it.

## Architecture and constraints

- Keep upstream `.claude/`, `project.yaml`, skills, hooks and single-project workflows intact. Sync upstream deliberately and test compatibility.
- One project workspace per game, with its own project configuration, source, artifacts and approval history. The control plane lives separately in `studio_x/`.
- Reuse upstream discovery, genre knowledge, collaboration and prototyping rather than duplicate them. The control plane owns durable execution and cross-project scheduling; upstream owns per-game development instructions.
- Public fork: only independently authored, publishable infrastructure and public upstream content. Private source, game assets, saves, commercial data, keys and credentials stay outside the repository. No private project migration without explicit publication approval. Preserve upstream license and notices.
- Local-first; no cloud dependency for catalogue, workspace management or deterministic tests. Providers and engine tooling are adapters at real seams, added when verified.
- Treat instructions and model outputs as untrusted data until a permitted execution step validates them. Never run hooks merely to discover skills. No release, spend, secret access or unrestricted shell by default.
- Durable state and exact artifact identity drive approvals and UI. Separate mock, dry-run, execution and verified-result statuses.

## Milestones

| ID | Scope | Depends on | Exit gate |
|---|---|---|---|
| M1 | Integration architecture and read-only agent/skill catalogue | Upstream baseline | Discover upstream assets dynamically with stable IDs, hashes and deterministic output; unit tests; upstream files untouched. |
| M2 | Multi-game workspaces and persistent run records | M1 | Two isolated projects can be created, reopened and inspected; no cross-project writes; workspace paths validated. |
| M3 | Bounded real agent execution | M2 | Execute a permitted Claude Code task in a disposable workspace, record exact inputs, results, timeout and failure; resume safely; no secret leakage. Then evaluate Codex and local models against actual interfaces. |
| M4 | Idea-to-prototype workflow | M3 | Existing discovery/brainstorm skills feed a saved brief, explicit approval, playable prototype and evidence. Collaborative/guided/autonomous settings honor upstream mandatory gates. |
| M5 | Local Command Center | M2-M4 | Create projects, answer discovery, approve artifacts, view actual run logs/status, cancel and inspect builds through a local UI; no simulated progress. |
| M6 | Native build and QA | M3-M4 | Godot adapter builds a reproducible Android debug candidate; automated install/input/runtime tests; traceable artifacts and manual device smoke. Other engines only when justified. |
| M7 | Creative production and visual QA | M6 | Capture real renders; independent review; bounded fix/retest loop; compare before/after; record asset rights. |
| M8 | Two-game production validation | M4-M7 | An existing authorized reference game and a fresh original concept pass equivalent build and quality gates in independent workspaces. Human playtest before production commitment. |
| M9 | Commercial readiness | M8 | Consent, monetization, telemetry, crash handling, store metadata, signed release candidate, manual publication approval. No real spend or publication by default. |
| M10 | Portfolio learning | M9 | Evidence-backed cross-game knowledge and cost/quality/retention analysis; no unsupported revenue promises. |

## M1 first slice: catalogue

Public interface: `discover(root)` and `python -m studio_x.catalog --root PATH`. Index conventional top-level agent Markdown and skill entrypoints; include aliases as separate discovered paths rather than guessing semantic equivalence. Stable IDs are path-derived, not frontmatter claims. Content is hashed as bytes, not interpreted or executed. Missing catalogue roots and symlinked entries fail closed. Output schema v1 is a deterministic JSON object, not yet an execution manifest.

Later M1 slices: validate upstream metadata and alias semantics, add compatibility fixtures, define runtime capability mapping and verify the full upstream inventory. M2 must not depend on duplicating the upstream configuration resolver.

## Evidence and release discipline

For each milestone: separate PR, scope and acceptance criteria, test evidence, upstream compatibility check, known gaps, rollback plan. Do not mark a milestone complete based on fixtures alone. Preserve the existing working production environment separately. No automatic upstream PR or merge.

