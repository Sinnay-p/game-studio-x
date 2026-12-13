"""Opt-in local factory execution; browser requests cannot configure executable paths."""
from __future__ import annotations

from email import policy
from email.parser import BytesParser
from pathlib import Path
import secrets
import tempfile
import threading
from urllib.parse import urlencode

from studio_x.autonomous import Factory, _regular
from studio_x.creative_session import (_claim_creative, _execute_claimed_creative,
                                       prepared_creative_plan)
from studio_x.session import interactive_session_lock
from studio_x.execution_settings import execution_settings, TEST_DRIVE_BRIEF, TEST_DRIVE_ID
from studio_x.workspaces import _directory, _publish, _read, _run_id

MAX_UPLOAD = 32 * 1024 * 1024
MAX_BODY = MAX_UPLOAD + 128 * 1024
MAX_FILE = 8 * 1024 * 1024
MAX_FILES = 24
MEDIA = {".png", ".jpg", ".jpeg", ".webp", ".wav", ".ogg"}


def validate_uploads(uploads):
    if len(uploads) > MAX_FILES:
        raise ValueError("Select at most 24 reference files.")
    names = set()
    total = 0
    for name, data in uploads:
        if (not isinstance(name, str) or not 1 <= len(name) <= 160
                or name.startswith(".") or "/" in name or "\\" in name
                or any(ord(c) < 32 or ord(c) == 127 for c in name)
                or Path(name).suffix.lower() not in MEDIA or name.casefold() in names):
            raise ValueError("Use distinct, flat PNG, JPEG, WebP, WAV or OGG filenames.")
        if not isinstance(data, bytes) or not 0 < len(data) <= MAX_FILE:
            raise ValueError("Each reference must be nonempty and at most 8 MiB.")
        total += len(data)
        names.add(name.casefold())
        if total > MAX_UPLOAD:
            raise ValueError("Combined reference files exceed 32 MiB.")


def parse_intake(content_type, body):
    """Parse bounded native multipart input; never use uploaded names as host paths."""
    if (not isinstance(content_type, str) or len(content_type) > 512
            or "\r" in content_type or "\n" in content_type or len(body) > MAX_BODY):
        raise ValueError("Invalid upload request.")
    try:
        envelope = BytesParser(policy=policy.default).parsebytes(
            ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode("ascii") + body)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError("Invalid upload request.") from exc
    if envelope.get_content_type() != "multipart/form-data" or not envelope.is_multipart() or envelope.defects:
        raise ValueError("Expected a complete multipart form.")
    fields, uploads = {}, []
    parts = list(envelope.iter_parts())
    if len(parts) > MAX_FILES + 6:
        raise ValueError("Too many form parts.")
    for part in parts:
        if (part.is_multipart() or part.defects or part.get_content_disposition() != "form-data"
                or part.get("Content-Transfer-Encoding") is not None):
            raise ValueError("Invalid form part.")
        key = part.get_param("name", header="content-disposition")
        data = part.get_payload(decode=True)
        if not isinstance(data, bytes):
            raise ValueError("Invalid form content.")
        if key == "assets":
            if any("\\" in value for name, value in part.raw_items() if name.lower() == "content-disposition"):
                raise ValueError("Reference names cannot contain backslashes.")
            name = part.get_filename()
            if name == "" and not data:
                continue
            uploads.append((name, data))
        elif key in ("csrf", "project_id", "idea", "confirm", "nonce") and key not in fields and part.get_filename() is None:
            if len(data) > 65536:
                raise ValueError("Form field exceeds its limit.")
            fields[key] = data.decode("utf-8")
        else:
            raise ValueError("Unexpected or duplicate form field.")
    validate_uploads(uploads)
    return fields, uploads


def factory_url(project_id, run_id=None):
    params = {"project": project_id}
    if run_id is not None:
        params["run"] = run_id
    return "/factory?" + urlencode(params)


def list_factory_runs(store, project_id):
    root = store._runs(project_id)
    entries = []
    for path in root.glob("factory-*"):
        try:
            run_id = _run_id(path.name.removeprefix("factory-"))
            _directory(path)
            plan = _read(path / "plan.json")
            if plan.get("id") == run_id and plan.get("project_id") == project_id:
                entries.append((plan.get("created_at", ""), run_id))
        except (OSError, ValueError):
            continue
    return [run for _, run in sorted(entries, reverse=True)[:30]]


def plan_uploaded_references(factory, project_id, idea, uploads):
    """Snapshot bounded uploads; caller holds the project lock."""
    validate_uploads(uploads)
    with tempfile.TemporaryDirectory(prefix="studio-x-upload-") as directory:
        root = Path(directory)
        for name, data in uploads:
            with (root / name).open("xb") as stream:
                stream.write(data)
        return factory.plan(project_id, idea, root)


class FactoryPanel:
    """One local worker per server; durable factory receipts remain authoritative."""
    def __init__(self, store, adapter, *, description):
        self.factory = Factory(store)
        self.store = store
        self.adapter = adapter
        self.description = description
        self._guard = threading.Lock()
        self._thread = None
        self._active = None
        self._nonces = {}
        self.creative_planner = None
        self.creative_config = None
        self._creative_active = False
        self.test_drive_adapter = None

    def enable_test_drive(self, adapter_factory):
        """Trusted local startup configuration; never accepted from HTTP."""
        self.test_drive_adapter = adapter_factory

    def start_test_drive(self, project_id, nonce):
        with self._guard:
            if self.creative_planner is None or self.test_drive_adapter is None:
                raise ValueError("Test drive requires successful local fixture setup.")
            if self._active is not None:
                raise ValueError("A local factory or creative worker is already active.")
            lock = interactive_session_lock(self.store, project_id)
            lock.__enter__()
            try:
                settings = execution_settings(self.store, project_id)
                scope = ("test_drive", project_id, settings["revision"], TEST_DRIVE_ID)
                if settings["mode"] != "autonomous" or self._nonces.get(nonce) != scope:
                    raise ValueError("Test drive form expired or settings changed.")
                adapter = self.test_drive_adapter(settings["repair"])
                del self._nonces[nonce]
                plan = self.factory.plan(project_id, TEST_DRIVE_BRIEF)
                run_id = plan["id"]
                self._dispatch_build(project_id, run_id, lock, {
                    "schema_version": 1, "kind": "autonomous_test_drive",
                    "scenario": TEST_DRIVE_ID, "settings": settings,
                    "plan_sha256": plan["sha256"], "production_authorized": True,
                    "publication_authorized": False,
                    "operator_confirmed_required_approvals": True,
                    "estimated_budget_per_call_usd": self.creative_planner.budget,
                }, adapter=adapter)
                return run_id
            except BaseException:
                self._active = None
                lock.__exit__(None, None, None)
                raise

    def enable_creative(self, planner, config):
        """Trusted startup configuration only, after the operator's G0 gate."""
        self.creative_planner = planner
        self.creative_config = config

    def creative_active(self, project_id, run_id):
        with self._guard:
            return self._creative_active and self._active == (project_id, run_id)

    def start_creative(self, project_id, run_id, plan_sha256, nonce):
        with self._guard:
            if self.creative_planner is None:
                raise ValueError("Creative execution is not configured.")
            if self._active is not None:
                raise ValueError("A local factory or creative worker is already active.")
            if self._nonces.get(nonce) != (project_id, run_id, plan_sha256):
                raise ValueError("Creative form expired or already used.")
            lock = interactive_session_lock(self.store, project_id)
            lock.__enter__()
            try:
                claim = _claim_creative(self.factory, project_id, run_id,
                                        self.creative_config, self.creative_planner,
                                        authorized=True, expected_plan_sha256=plan_sha256)
                del self._nonces[nonce]
                self._active = (project_id, run_id)
                self._creative_active = True
                self._thread = threading.Thread(target=self._execute_creative,
                    args=(project_id, run_id, lock, claim), name="studio-x-creative", daemon=False)
                self._thread.start()
            except BaseException:
                self._active = None
                self._creative_active = False
                lock.__exit__(None, None, None)
                raise

    def _execute_creative(self, project_id, run_id, lock, claim):
        try:
            _execute_claimed_creative(self.factory, project_id, run_id,
                                      self.creative_planner, claim)
        except Exception:
            # The immutable claim and receipts require reconciliation; no replay.
            pass
        finally:
            lock.__exit__(None, None, None)
            with self._guard:
                self._active = None
                self._creative_active = False

    def approved_build_ready(self, project_id, run_id):
        """Read-only readiness; recheck under the project lock before dispatch."""
        folder = self.factory._folder(project_id, run_id)
        return (self.factory.status(project_id, run_id)["state"] == "planned"
                and not any((folder / name).exists() or (folder / name).is_symlink()
                            for name in ("ui-dispatch.json", "ui-outcome.json", "creative")))

    def start_approved(self, project_id, source_run_id, session_sha256, build_id,
                       plan_sha256, nonce):
        with self._guard:
            if self.creative_planner is None:
                raise ValueError("Approved production requires the configured creative and fixture gate.")
            if self._active is not None:
                raise ValueError("A local factory or creative worker is already active.")
            scope = ("approved_production", project_id, source_run_id, session_sha256,
                     build_id, plan_sha256)
            if self._nonces.get(nonce) != scope:
                raise ValueError("Production form expired or already used.")
            lock = interactive_session_lock(self.store, project_id)
            lock.__enter__()
            try:
                prepared = prepared_creative_plan(self.factory, project_id, source_run_id,
                                                   expected_session_sha256=session_sha256)
                if (prepared is None or prepared["id"] != build_id
                        or prepared["sha256"] != plan_sha256):
                    raise ValueError("Approved production plan changed.")
                if not self.approved_build_ready(project_id, build_id):
                    raise ValueError("Production was already dispatched or requires reconciliation.")
                del self._nonces[nonce]
                self._dispatch_build(project_id, build_id, lock, {
                    "schema_version": 1, "kind": "approved_browser_production",
                    "source_run_id": source_run_id, "source_session_sha256": session_sha256,
                    "plan_sha256": plan_sha256, "production_authorized": True,
                    "publication_authorized": False,
                    "estimated_budget_per_call_usd": self.creative_planner.budget,
                    "operator_confirmed_required_approvals": True,
                })
            except BaseException:
                self._active = None
                lock.__exit__(None, None, None)
                raise

    def issue_nonce(self, project_id):
        """One-time local form token, bounded to this server and project."""
        with self._guard:
            token = secrets.token_urlsafe(24)
            self._nonces[token] = project_id
            while len(self._nonces) > 64:
                del self._nonces[next(iter(self._nonces))]
            return token

    def consume_nonce(self, project_id, token):
        with self._guard:
            if self._nonces.get(token) != project_id:
                raise ValueError("Build form expired or already used.")
            del self._nonces[token]

    @property
    def busy(self):
        with self._guard:
            return self._active is not None

    def start(self, project_id, idea, uploads):
        validate_uploads(uploads)
        with self._guard:
            if self._active is not None:
                raise ValueError("A factory build is already active. Open its run before starting another.")
            lock = interactive_session_lock(self.store, project_id)
            lock.__enter__()
            try:
                plan = plan_uploaded_references(self.factory, project_id, idea, uploads)
                run_id = plan["id"]
                self._dispatch_build(project_id, run_id, lock,
                                     {"schema_version": 1, "kind": "local_browser"})
            except BaseException:
                self._active = None
                lock.__exit__(None, None, None)
                raise
            return run_id

    def _dispatch_build(self, project_id, run_id, lock, dispatch, *, adapter=None):
        """Caller holds the worker guard and project lock."""
        folder = self.factory._folder(project_id, run_id)
        _publish(folder / "ui-dispatch.json", dispatch)
        self._active = (project_id, run_id)
        self._thread = threading.Thread(target=self._execute, args=(project_id, run_id, lock, self.adapter if adapter is None else adapter),
                                        name="studio-x-factory", daemon=False)
        self._thread.start()

    def _execute(self, project_id, run_id, lock, adapter):
        outcome = "worker_error"
        try:
            state = self.factory.run(project_id, run_id, adapter)
            outcome = state["state"]
        except Exception:
            # Raw exception text may contain private inputs or provider credentials.
            pass
        finally:
            try:
                _publish(self.factory._folder(project_id, run_id) / "ui-outcome.json",
                         {"schema_version": 1, "outcome": outcome})
            finally:
                lock.__exit__(None, None, None)
                with self._guard:
                    self._active = None

    def join(self):
        """Graceful server exit waits for the bounded in-flight worker."""
        with self._guard:
            thread = self._thread
        if thread is not None:
            thread.join()

    def list_runs(self, project_id):
        return list_factory_runs(self.store, project_id)

    def observe(self, project_id, run_id):
        with self._guard:
            active = not self._creative_active and self._active == (project_id, run_id)
        state = self.factory.status(project_id, run_id)
        folder = self.factory._folder(project_id, run_id)
        outcome = folder / "ui-outcome.json"
        value = _read(outcome).get("outcome") if outcome.exists() or outcome.is_symlink() else None
        dispatch = folder / "ui-dispatch.json"
        recorded = dispatch.exists() or dispatch.is_symlink()
        kind = _read(dispatch).get("kind") if recorded else None
        test_drive = kind == "autonomous_test_drive"
        observation = None
        if test_drive and ("qa" in state["completed"] or
                           state["state"] == "failed" and state["next_stage"] == "qa"):
            phase = folder / "qa"
            receipt = _read(phase / "receipt.json")
            if "survival/gameplay-observation.json" in {item["path"] for item in receipt["artifacts"]}:
                record = _read(_regular(_directory(phase / "output"), "survival/gameplay-observation.json"))
                observation = {"status": record.get("status"), "qa_gate_passed": "qa" in state["completed"]}
        return {**state, "active": active, "worker_outcome": value,
                "dispatch_recorded": recorded, "test_drive": test_drive,
                "survival_observation": observation}

    def candidate(self, project_id, run_id):
        state = self.factory.status(project_id, run_id)
        if state["state"] != "adapter_stages_complete":
            raise ValueError("No complete source candidate.")
        phase = self.factory._folder(project_id, run_id) / "package"
        receipt = _read(phase / "receipt.json")
        names = {entry["path"] for entry in receipt["artifacts"]}
        if not {"game-candidate.zip", "candidate.json"}.issubset(names):
            raise ValueError("No registered source candidate.")
        output = _directory(phase / "output")
        record = _read(_regular(output, "candidate.json"))
        if record.get("kind") != "local_godot_source_candidate" or record.get("startup_smoke_passed") is not True:
            raise ValueError("No startup-tested source candidate.")
        observed = self.observe(project_id, run_id)
        if observed["test_drive"]:
            if observed["survival_observation"] != {"status": "trace_matches", "qa_gate_passed": True}:
                raise ValueError("Test drive survival observation not verified.")
            observation = _read(_regular(self.factory._folder(project_id, run_id) / "qa" / "output",
                                         "survival/gameplay-observation.json"))
            if observation.get("manifest_sha256") != record.get("manifest_sha256"):
                raise ValueError("Test drive observation does not match packaged candidate.")
        from studio_x.autonomous import _digest
        archive = _regular(output, "game-candidate.zip")
        if _digest(archive) != record.get("archive_sha256"):
            raise ValueError("Source candidate integrity check failed.")
        return archive
