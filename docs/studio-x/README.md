# Studio X integration

Studio X extends the upstream framework with a separate control plane. The original framework remains usable as before.

## First slice: inspect the catalogue

Requires Python 3.10+; no third-party packages.

From the repository root:

```sh
python3 -m studio_x.catalog --root .
python3 -m unittest discover -s tests_studio_x -v
```

The catalogue emits schema version, entries and SHA-256 digests. It performs no agent execution, prompt evaluation, configuration writes or network calls. Aliases are indexed separately. A digest identifies the raw entrypoint only; it is not a digest of transitive skill dependencies. IDs reflect paths, not verified frontmatter. Only the two conventional upstream catalogue directories are scanned. This is a discovery foundation, not a fully validated runtime registry.

See [roadmap](ROADMAP.md) for milestones and public/private project separation. Keep private games and secrets in separately controlled workspaces; never commit them to this public fork.

## Validate metadata

Install the pinned optional metadata dependency and run:

```sh
python3 -m pip install -r requirements-studio-x.txt
python3 -m studio_x.metadata --root .
python3 -m unittest discover -s tests_studio_x -v
```

The original catalogue remains dependency-free. The metadata command safely parses YAML frontmatter, rejects duplicate keys, anchors, malformed metadata, name mismatches and invalid explicit alias graphs. It recognizes only disabled-model skills with a sole `Skill(target)` allowed-tool declaration as alias candidates; it does not infer general semantic equivalence or validate executable dependencies. Every entry remains `not_authorized` for execution. The CI inventory checks are lower bounds for the upstream 1.3.0 baseline (49 agents and 78 skill entrypoints including aliases). No credentials, models or game assets are required.

M1 completion requires successful CI and review. Runtime capability authorization, transitive dependency fingerprints and actual provider execution remain separate future work.

## Run the studio

See [Run and continue a game](RUN-GUIDE.md) for the operator-controlled Claude Code pilot and the next development steps.
