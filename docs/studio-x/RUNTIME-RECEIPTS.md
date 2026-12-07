# M3 — persistent local diagnostic

The diagnostic runtime connects the existing local process supervisor to the durable request/claim/receipt pattern. It launches only a fixed Python diagnostic (isolated interpreter, no site imports), not arbitrary user or agent commands. It records exact argv, cwd, time/output limits, request and claim digests, observed status, exit code, separate base64 streams, elapsed time and explicit model_invoked=false. It does not claim model cost or game completion.

From the control-plane checkout after creating a project:

```sh
python -m studio_x.workspaces --root "$STUDIO_ROOT" run-create below-zero "runtime diagnostic"
# Copy id from the JSON above:
RUN_ID=REPLACE_WITH_RUN_ID
python -m studio_x.runtime_receipts --root "$STUDIO_ROOT" plan below-zero "$RUN_ID"
# Copy id from the JSON above:
REQUEST_ID=REPLACE_WITH_REQUEST_ID
python -m studio_x.runtime_receipts --root "$STUDIO_ROOT" execute below-zero "$RUN_ID" "$REQUEST_ID"
python -m studio_x.runtime_receipts --root "$STUDIO_ROOT" inspect below-zero "$RUN_ID" "$REQUEST_ID"
```

To request cancellation before execution or from another terminal while the supervisor is running, use the same command with `cancel` instead of `execute`. Cancellation is a durable request, not a guarantee of termination; a terminal receipt is authoritative if completion races cancellation. Reopening a claimed request without receipt never automatically reruns it. Inspect the host and create a fresh request only after reconciliation. Raw output is stored privately in the receipt, bounded by the policy. Interpreter path is checked again before execution, but its binary is not content-pinned. Local records are not a tamper-proof security ledger.

This is still a trusted local diagnostic, not live Claude execution or a hostile-process sandbox. Actual provider credentials, network/OS isolation, provider budgets and safe live recovery remain gates. No new dependencies or upstream changes. Rollback: revert code, retain private records.
