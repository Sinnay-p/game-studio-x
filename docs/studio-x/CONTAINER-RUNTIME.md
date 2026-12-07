# M3 — offline container observation

This is the first Docker-backed integration with an actual original upstream helper, not a model invocation. It runs the pinned `.claude/scripts/project-state.sh` (used by the upstream start/next-step workflows) and records its real TSV observations. The control plane does not replace the upstream configuration resolver or infer game completion.

Requirements: trusted local Docker daemon on a Unix socket, non-root POSIX operator, trusted local Ubuntu image containing Bash, awk and coreutils. Docker access is privileged; do not grant it to agents. Use Docker Desktop or a local Linux daemon with access to the private workspace path. No Docker socket or host HOME is mounted inside the container.

```sh
docker pull ubuntu:24.04
IMAGE_ID=$(docker image inspect --format '{{.Id}}' ubuntu:24.04)
python -m studio_x.container_runtime --root "$STUDIO_ROOT" --image-id "$IMAGE_ID" observe below-zero
```

For Docker Desktop with a user socket add `--socket "$HOME/.docker/run/docker.sock"` before `observe`. Use a freshly provisioned, unchanged game; after edits this initial-snapshot pilot refuses to run. The image ID is pinned locally; the tag above is an operator-selected image, not a fixed supply-chain digest across installs.

The command stages only verified public upstream files, mounts the disposable copy read-only, uses a read-only container root, no network, no added capabilities, non-root user, no-new-privileges and CPU/memory/PID limits. It inspects the actual container configuration before starting, captures bounded output, forcibly removes the container after execution and records observations in the private project. Inspect cleanup errors manually. This protects the host better than a plain subprocess but trusts Docker, the host kernel, the image and the local owner. It does not guarantee isolation against kernel/daemon vulnerabilities or hostile concurrent local filesystem changes. The test image has no Claude Code and receives no API credentials.

CI pulls the Ubuntu image explicitly before running tests; no network access is given to the executed container. Local tests skip Docker integration unless STUDIO_X_TEST_IMAGE_ID is set to a local image ID. No live model spend, network-enabled provider integration or game mutations are enabled. Next gate: constrained provider egress and explicit per-request authorization, then actual Claude Code smoke run. Rollback: revert code; keep private receipts.
