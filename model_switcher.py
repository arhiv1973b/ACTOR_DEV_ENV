# -*- coding: utf-8 -*-
#!/usr/bin/env python3
"""Коммутатор моделей с RollbackFSM, карантином Bun при SIGILL, учётом квот и кэшем в UTF-8."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
from typing import Any


FATAL_RUNTIME_CODES: set[int] = {132, 139}  # 132 = SIGILL (128+4), 139 = SIGSEGV (128+11)
FATAL_RUNTIME_MARKERS: tuple[str, ...] = (
    "illegal instruction",
    "sigill",
    "cpu lacks avx",
    "avx support",
)
DAILY_QUOTA_MARKERS: tuple[str, ...] = (
    "per day limit exceeded",
    "requests per day",
    "free_tier_requests",
    "daily quota",
)
_RETRY_TIME_RE = re.compile(
    r"retry in\s+(?:(\d+)h)?(?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?",
    re.IGNORECASE,
)


@dataclass
class BackendExecResult:
    """Результат однократного запуска конкретного маршрута/бэкенда."""

    exit_code: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False


@dataclass
class FSMResult:
    """Итоговый контракт результата выполнения конечного автомата."""

    ok: bool
    final_state: str  # "DONE" или "ABORT"
    selected_route: str | None = None
    selected_backend: str | None = None
    selected_model: str | None = None
    attempted_routes: list[str] = field(default_factory=list)
    quarantined_now: bool = False
    rollback_count: int = 0
    failure_reason: str | None = None
    output: str = ""


@dataclass(frozen=True)
class ModelRoute:
    """Описание одной цели коммутации (имя маршрута, бэкенд, модель, сборщик команды)."""

    name: str
    backend: str
    model: str
    build_cmd: Callable[[str, str], list[str]]
    is_bun: bool = False


def build_env_fingerprint(
    bun_version: str | None = None,
    extra_tags: dict[str, str] | None = None,
) -> str:
    """Формирует детерминированный ключ окружения (ОС, архитектура, CPU, узел, версия Bun)."""
    system_name = platform.system().lower() or "unknown"
    machine_arch = platform.machine().lower() or "unknown"
    release_ver = platform.release().lower() or "unknown"
    processor_info = (
        os.environ.get("PROCESSOR_IDENTIFIER")
        or platform.processor()
        or "unknown"
    ).strip().lower()
    node_name = platform.node().strip().lower() or "unknown"

    meta: dict[str, Any] = {
        "system": system_name,
        "release": release_ver,
        "machine": machine_arch,
        "processor": processor_info,
        "node": node_name,
        "bun_version": (bun_version or "unknown").strip().lower(),
    }
    if extra_tags:
        for key in sorted(extra_tags):
            meta[f"tag:{key}"] = str(extra_tags[key]).strip().lower()

    canonical = json.dumps(meta, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return f"{system_name}-{machine_arch}-{digest}"


def load_state_cache(cache_path: Path) -> dict[str, Any]:
    """Читает JSON-кэш состояний в UTF-8. При отсутствии или битом JSON возвращает пустой словарь."""
    if not cache_path.exists():
        return {}
    try:
        raw = cache_path.read_text(encoding="utf-8")
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        corrupt_path = cache_path.with_name(f"{cache_path.name}.corrupt")
        try:
            os.replace(cache_path, corrupt_path)
        except OSError:
            pass
        return {}


def save_state_cache_atomic(cache_path: Path, data: dict[str, Any]) -> None:
    """Атомарно записывает JSON в UTF-8 через временный файл в том же каталоге."""
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    payload = (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{cache_path.name}.",
        suffix=".tmp",
        dir=str(cache_path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, cache_path)
    finally:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def _decode_stream(data: bytes | str | None) -> str:
    """Декодирует stdout/stderr подпроцесса в UTF-8 без падения при невалидных байтах."""
    if data is None:
        return ""
    if isinstance(data, str):
        return data
    return data.decode("utf-8", errors="replace")


def parse_retry_after_seconds(text: str) -> int | None:
    """Извлекает длительность ожидания из текста вида 'Please retry in 11h42m5s' или '21.2s'."""
    match = _RETRY_TIME_RE.search(text)
    if not match:
        return None
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = float(match.group(3) or 0.0)
    total = int(round(hours * 3600 + minutes * 60 + seconds))
    return total if total > 0 else None


def classify_execution_failure(exec_res: BackendExecResult) -> tuple[str, int | None]:
    """Классифицирует сбой: ('RUNTIME_FATAL' | 'QUOTA_EXHAUSTED' | 'TRANSIENT', retry_after_sec)."""
    combined = f"{exec_res.stderr}\n{exec_res.stdout}".lower()

    if exec_res.exit_code in FATAL_RUNTIME_CODES or any(
        marker in combined for marker in FATAL_RUNTIME_MARKERS
    ):
        return "RUNTIME_FATAL", None

    retry_sec = parse_retry_after_seconds(combined)
    if any(marker in combined for marker in DAILY_QUOTA_MARKERS) or (
        retry_sec is not None and retry_sec >= 3600
    ):
        return "QUOTA_EXHAUSTED", retry_sec or 3600

    return "TRANSIENT", retry_sec


def make_utf8_subprocess_runner(
    route_map: dict[str, ModelRoute],
    timeout_sec: float = 120.0,
    cwd: Path | str | None = None,
) -> Callable[[str, str], BackendExecResult]:
    """Создаёт runner(route_name, prompt) -> BackendExecResult на subprocess с UTF-8."""
    resolved_cwd = str(cwd) if cwd is not None else None
    child_env = os.environ.copy()
    child_env["PYTHONIOENCODING"] = "utf-8"

    def runner(route_name: str, prompt: str) -> BackendExecResult:
        route = route_map.get(route_name)
        if route is None:
            return BackendExecResult(
                exit_code=2,
                stdout="",
                stderr=f"unknown_route:{route_name}",
                timed_out=False,
            )

        cmd = route.build_cmd(route.model, prompt)
        try:
            proc = subprocess.run(
                cmd,
                cwd=resolved_cwd,
                env=child_env,
                capture_output=True,
                timeout=timeout_sec,
                check=False,
            )
            return BackendExecResult(
                exit_code=int(proc.returncode),
                stdout=_decode_stream(proc.stdout),
                stderr=_decode_stream(proc.stderr),
                timed_out=False,
            )
        except subprocess.TimeoutExpired as exc:
            return BackendExecResult(
                exit_code=124,
                stdout=_decode_stream(exc.stdout),
                stderr=_decode_stream(exc.stderr) or f"timeout_after_{timeout_sec}s",
                timed_out=True,
            )
        except OSError as exc:
            return BackendExecResult(
                exit_code=126,
                stdout="",
                stderr=f"os_error:{exc}",
                timed_out=False,
            )

    return runner


class RollbackFSM:
    """Конечный автомат откатов с карантином Bun при SIGILL и фиксацией исчерпанной квоты."""

    def __init__(
        self,
        runner: Callable[[str, str], BackendExecResult],
        route_map: dict[str, ModelRoute],
        cache_path: Path,
        env_fingerprint: str,
        rollback_cleanup: Callable[[str], None] | None = None,
    ) -> None:
        self.runner = runner
        self.route_map = route_map
        self.cache_path = cache_path
        self.env_fingerprint = env_fingerprint
        self.rollback_cleanup = rollback_cleanup

    def _is_bun_route(self, route: ModelRoute) -> bool:
        return route.is_bun or "bun" in route.backend.lower() or "bun" in route.name.lower()

    def _is_bun_quarantined(self, cache: dict[str, Any], route: ModelRoute) -> bool:
        if not self._is_bun_route(route):
            return False
        bun_section = cache.get("bun_quarantine", {})
        if not isinstance(bun_section, dict):
            return False
        env_entry = bun_section.get(self.env_fingerprint, {})
        if not isinstance(env_entry, dict):
            return False
        item = env_entry.get(route.name)
        return isinstance(item, dict) and item.get("status") == "QUARANTINED"

    def _record_bun_quarantine(self, cache: dict[str, Any], route: ModelRoute, reason: str) -> bool:
        if not self._is_bun_route(route):
            return False
        bun_section = cache.setdefault("bun_quarantine", {})
        if not isinstance(bun_section, dict):
            bun_section = {}
            cache["bun_quarantine"] = bun_section
        env_entry = bun_section.setdefault(self.env_fingerprint, {})
        if not isinstance(env_entry, dict):
            env_entry = {}
            bun_section[self.env_fingerprint] = env_entry

        env_entry[route.name] = {
            "status": "QUARANTINED",
            "reason": reason,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        }
        save_state_cache_atomic(self.cache_path, cache)
        return True

    def _record_quota_cooldown(
        self,
        cache: dict[str, Any],
        route_name: str,
        retry_after_sec: int,
        reason: str,
    ) -> None:
        quotas = cache.setdefault("quota_cooldowns", {})
        if not isinstance(quotas, dict):
            quotas = {}
            cache["quota_cooldowns"] = quotas
        until_dt = datetime.now(timezone.utc) + timedelta(seconds=max(retry_after_sec, 60))
        quotas[route_name] = {
            "until_utc": until_dt.isoformat(),
            "reason": reason,
        }
        save_state_cache_atomic(self.cache_path, cache)

    def run(self, ordered_route_names: list[str], prompt: str) -> FSMResult:
        cache = load_state_cache(self.cache_path)
        attempted: list[str] = []
        rollback_count = 0
        quarantined_now = False
        last_reason: str | None = None

        if not ordered_route_names:
            return FSMResult(
                ok=False,
                final_state="ABORT",
                attempted_routes=attempted,
                quarantined_now=quarantined_now,
                rollback_count=rollback_count,
                failure_reason="empty_route_list",
                output="",
            )

        queue = list(ordered_route_names)

        while queue:
            route_name = queue.pop(0)
            route = self.route_map.get(route_name)
            if route is None:
                last_reason = f"missing_route:{route_name}"
                rollback_count += 1
                continue

            if self._is_bun_quarantined(cache, route):
                last_reason = f"cached_quarantine:{route_name}"
                continue

            attempted.append(route_name)
            exec_res = self.runner(route_name, prompt)

            if exec_res.exit_code == 0 and not exec_res.timed_out:
                return FSMResult(
                    ok=True,
                    final_state="DONE",
                    selected_route=route.name,
                    selected_backend=route.backend,
                    selected_model=route.model,
                    attempted_routes=attempted,
                    quarantined_now=quarantined_now,
                    rollback_count=rollback_count,
                    failure_reason=None,
                    output=exec_res.stdout,
                )

            failure_kind, retry_sec = classify_execution_failure(exec_res)
            detail = "timeout" if exec_res.timed_out else f"exit_code={exec_res.exit_code}"
            last_reason = f"{failure_kind}:{route_name}({detail})"

            if failure_kind == "RUNTIME_FATAL" and self._is_bun_route(route):
                if self._record_bun_quarantine(cache, route, last_reason):
                    quarantined_now = True
            elif failure_kind == "QUOTA_EXHAUSTED":
                self._record_quota_cooldown(
                    cache,
                    route_name=route_name,
                    retry_after_sec=retry_sec or 3600,
                    reason=last_reason,
                )

            rollback_count += 1
            if self.rollback_cleanup is not None:
                self.rollback_cleanup(route_name)

        return FSMResult(
            ok=False,
            final_state="ABORT",
            selected_route=None,
            selected_backend=None,
            selected_model=None,
            attempted_routes=attempted,
            quarantined_now=quarantined_now,
            rollback_count=rollback_count,
            failure_reason=last_reason or "all_routes_failed",
            output="",
        )


class ModelSwitcher:
    """Коммутатор моделей поверх RollbackFSM и UTF-8 subprocess runner."""

    def __init__(
        self,
        routes: list[ModelRoute],
        cache_path: Path,
        env_fingerprint: str,
        timeout_sec: float = 120.0,
        cwd: Path | str | None = None,
        rollback_cleanup: Callable[[str], None] | None = None,
    ) -> None:
        self.routes = routes
        self.route_map = {r.name: r for r in routes}
        self.cache_path = cache_path
        self.env_fingerprint = env_fingerprint
        self.timeout_sec = timeout_sec
        self.cwd = cwd
        self.rollback_cleanup = rollback_cleanup

    def _is_in_quota_cooldown(self, cache: dict[str, Any], route_name: str) -> bool:
        quotas = cache.get("quota_cooldowns", {})
        if not isinstance(quotas, dict):
            return False
        entry = quotas.get(route_name)
        if not isinstance(entry, dict):
            return False
        until_raw = entry.get("until_utc")
        if not isinstance(until_raw, str):
            return False
        try:
            until_dt = datetime.fromisoformat(until_raw)
            if until_dt.tzinfo is None:
                until_dt = until_dt.replace(tzinfo=timezone.utc)
            return datetime.now(timezone.utc) < until_dt
        except ValueError:
            return False

    def switch(self, prompt: str) -> FSMResult:
        cache = load_state_cache(self.cache_path)
        eligible = [r for r in self.routes if not self._is_in_quota_cooldown(cache, r.name)]
        if not eligible:
            local_routes = [r for r in self.routes if r.backend in {"ollama", "local"}]
            eligible = local_routes or list(self.routes)

        runner = make_utf8_subprocess_runner(
            route_map=self.route_map,
            timeout_sec=self.timeout_sec,
            cwd=self.cwd,
        )
        fsm = RollbackFSM(
            runner=runner,
            route_map=self.route_map,
            cache_path=self.cache_path,
            env_fingerprint=self.env_fingerprint,
            rollback_cleanup=self.rollback_cleanup,
        )
        return fsm.run(ordered_route_names=[r.name for r in eligible], prompt=prompt)


def default_routes() -> list[ModelRoute]:
    """Пример цепочки маршрутов: Bun/OpenCode -> Gemini CLI -> локальная Ollama."""
    return [
        ModelRoute(
            name="opencode_bun",
            backend="bun",
            model="default",
            is_bun=True,
            build_cmd=lambda _model, prompt: ["opencode", "run", prompt],
        ),
        ModelRoute(
            name="gemini_flash_lite",
            backend="gemini_cli",
            model="gemini-3.5-flash-lite",
            is_bun=False,
            build_cmd=lambda model, prompt: ["gemini", "-m", model, "-p", prompt],
        ),
        ModelRoute(
            name="ollama_qwen_3b",
            backend="ollama",
            model="qwen2.5:3b",
            is_bun=False,
            build_cmd=lambda model, prompt: ["ollama", "run", model, prompt],
        ),
    ]
