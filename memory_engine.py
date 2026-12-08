"""Local text-session KV snapshots via llama.cpp; not active SSD KV offload."""
import hashlib
import logging
import os
from pathlib import Path
import re
import shutil
import threading
import time
import uuid

LOG = logging.getLogger(__name__)
NAME = re.compile(r"^[0-9a-f]{24}-[0-9a-f]{32}\.bin$")
PENDING = re.compile(r"^[0-9a-f]{24}-[0-9a-f]{32}\.pending\.bin$")


class MemoryEngine:
    def __init__(self, directory, fingerprint="", enabled=False, budget=4*1024**3,
                 min_free=8*1024**3, min_tokens=512, interval=60):
        self.directory = Path(directory)
        self.enabled = bool(enabled and fingerprint)
        self.version = hashlib.sha256(fingerprint.encode()).hexdigest()[:24]
        self.budget = budget
        self.min_free = min_free
        self.min_tokens = min_tokens
        self.interval = interval
        self.lock = threading.RLock()
        self.active = None
        self.agent_owner = None
        self.stats = dict(restores=0, saves=0, failures=0, cached_tokens=0)
        if self.enabled:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                if self.directory.is_symlink():
                    raise OSError("KV cache directory must not be a symlink")
                for path in self.directory.iterdir():
                    if path.is_file() and not path.is_symlink() and PENDING.fullmatch(path.name):
                        path.unlink()
                self.prune()
            except OSError:
                self.enabled = False
                LOG.warning("KV cache disabled: storage unavailable")

    def snapshot(self, chat):
        return self.directory / (self.version + "-" + uuid.UUID(str(chat)).hex + ".bin")

    def files(self):
        if not self.directory.is_dir() or self.directory.is_symlink():
            return []
        return [p for p in self.directory.iterdir() if NAME.fullmatch(p.name)
                and p.is_file() and not p.is_symlink()]

    def prune(self):
        entries = sorted([(p.stat().st_mtime, p.stat().st_size, p) for p in self.files()],
                         key=lambda item: item[0])
        total = sum(size for _, size, _ in entries)
        while entries and (total > self.budget or len(entries) > 8):
            _, size, path = entries.pop(0)
            path.unlink()
            total -= size

    def status(self):
        with self.lock:
            return dict(enabled=self.enabled, budget_bytes=self.budget, **self.stats)

    def action(self, api, port, action, filename=None):
        data = {} if filename is None else {"filename": filename}
        response = api("/slots/0?action=" + action, data, port=port)
        if not isinstance(response, dict) or response.get("id_slot") != 0:
            raise ValueError("Unexpected slot response")
        return response

    def erase(self, api, port):
        self.active = None
        self.agent_owner = None
        try:
            self.action(api, port, "erase")
            return True
        except Exception:
            self.stats["failures"] += 1
            LOG.warning("KV slot erase unavailable")
            return False

    def complete_agent(self, api, payload, port, run_id):
        """Volatile prefix reuse within a single run, never saved to SSD."""
        with self.lock:
            owner = (run_id, port)
            allowed = True
            if self.agent_owner != owner:
                prior_port = self.agent_owner[1] if self.agent_owner else port
                allowed = self.erase(api, prior_port)
                if prior_port != port:
                    allowed = self.erase(api, port) and allowed
            try:
                result = api("/v1/chat/completions",
                             dict(payload, id_slot=0, cache_prompt=allowed), port=port)
                self.agent_owner = owner if allowed else None
                if not allowed:
                    self.erase(api, port)
                return result
            except Exception:
                self.erase(api, port)
                raise

    def release_agent(self, api, port, run_id):
        with self.lock:
            if self.agent_owner == (run_id, port):
                self.erase(api, port)

    def delete(self, chat, api, port):
        with self.lock:
            try:
                identity = uuid.UUID(str(chat)).hex
            except (ValueError, TypeError, AttributeError):
                return
            # Remove managed snapshots from every runtime/model generation.
            # Do not silently hide filesystem failures from the caller.
            if self.directory.is_dir() and not self.directory.is_symlink():
                for path in self.directory.iterdir():
                    if (NAME.fullmatch(path.name) or PENDING.fullmatch(path.name)) and (
                            path.name.endswith("-" + identity + ".bin") or
                            path.name.endswith("-" + identity + ".pending.bin")):
                        path.unlink()
            if self.enabled and self.active == identity:
                self.erase(api, port)

    def save(self, api, port, target, prompt_tokens):
        pending = target.with_suffix(".pending.bin")
        try:
            if prompt_tokens < self.min_tokens:
                return
            if target.is_file() and time.time() - target.stat().st_mtime < self.interval:
                return
            if shutil.disk_usage(self.directory).free < self.min_free:
                return
            if pending.is_symlink() or target.is_symlink():
                return
            pending.unlink(missing_ok=True)
            result = self.action(api, port, "save", pending.name)
            if result.get("n_saved", 0) <= 0 or not pending.is_file():
                raise ValueError("Empty slot snapshot")
            if pending.stat().st_size <= self.budget:
                os.replace(pending, target)
                self.stats["saves"] += 1
                self.prune()
        except Exception:
            self.stats["failures"] += 1
            LOG.warning("KV snapshot skipped; inference remains available")
        finally:
            try:
                pending.unlink(missing_ok=True)
            except OSError:
                LOG.warning("KV temporary snapshot cleanup failed")

    def complete(self, api, payload, port, chat=None, disk_allowed=False):
        with self.lock:
            if self.agent_owner is not None:
                if not self.erase(api, self.agent_owner[1]):
                    return api("/v1/chat/completions", dict(payload,cache_prompt=False), port=port)
            if not self.enabled:
                return api("/v1/chat/completions", payload, port=port)
            request = dict(payload, id_slot=0, cache_prompt=bool(disk_allowed and chat))
            if not disk_allowed or not chat:
                self.erase(api, port)
                try:
                    return api("/v1/chat/completions", request, port=port)
                finally:
                    self.erase(api, port)
            target = self.snapshot(chat)
            identity = uuid.UUID(str(chat)).hex
            if self.active != identity:
                self.erase(api, port)
                if target.is_file() and not target.is_symlink():
                    try:
                        result = self.action(api, port, "restore", target.name)
                        if result.get("n_restored", 0) <= 0:
                            raise ValueError("Empty restored cache")
                        self.stats["restores"] += 1
                        os.utime(target, None)
                    except Exception:
                        self.stats["failures"] += 1
                        try:
                            target.unlink(missing_ok=True)
                        except OSError:
                            pass
                        self.erase(api, port)
            try:
                result = api("/v1/chat/completions", request, port=port)
                self.active = identity
            except Exception:
                self.erase(api, port)
                raise
            usage = result.get("usage") or {}
            details = usage.get("prompt_tokens_details") or {}
            cached = details.get("cached_tokens", 0)
            if isinstance(cached, int) and cached > 0:
                self.stats["cached_tokens"] += cached
            tokens = usage.get("prompt_tokens", 0)
            if isinstance(tokens, int):
                self.save(api, port, target, tokens)
            return result
