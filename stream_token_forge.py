import hashlib
import json
import os
import platform
import time
import tracemalloc
from typing import Any, Callable, Iterator, Tuple, TypeVar

T = TypeVar("T")
U1 = TypeVar("U1")
U2 = TypeVar("U2")


def compute_raw_sha256(file_path: str, chunk_size: int = 1_048_576) -> str:
    """Вычисляет SHA-256 по сырым байтам файла."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def token_fix_generator(
    records: Iterator[dict[str, Any]],
    base_dir: str | None = None,
    chunk_size: int = 1_048_576,
) -> Iterator[dict[str, Any]]:
    """
    Потоковый генератор исправлений: освобождает и нормализует входящие токены/записи,
    проверяет целостность и возвращает обогащенный структурированный токен.
    """
    for record in records:
        if not isinstance(record, dict):
            continue

        fixed = dict(record)

        # Нормализация полей
        for key in ("id", "path", "file_path", "filename", "status"):
            if isinstance(fixed.get(key), str):
                fixed[key] = fixed[key].strip()

        raw_path = fixed.get("path") or fixed.get("file_path") or fixed.get("filename")
        resolved_path = None
        if isinstance(raw_path, str) and raw_path.strip():
            cleaned = raw_path.strip()
            if os.path.isabs(cleaned) or not base_dir:
                resolved_path = os.path.normpath(cleaned)
            else:
                resolved_path = os.path.normpath(os.path.join(base_dir, cleaned))
            fixed["path"] = resolved_path

        raw_expected = fixed.get("sha256")
        expected_hash = (
            raw_expected.strip().lower()
            if isinstance(raw_expected, str) and raw_expected.strip()
            else None
        )
        if expected_hash is not None:
            fixed["sha256"] = expected_hash

        verification: dict[str, Any] = {
            "expected_sha256": expected_hash,
            "actual_sha256": None,
            "status": "unchecked",
        }

        if not resolved_path:
            verification["status"] = "missing_path"
        elif not os.path.isfile(resolved_path):
            verification["status"] = "file_not_found"
        elif not expected_hash:
            verification["status"] = "missing_sha256"
        else:
            actual_hash = compute_raw_sha256(resolved_path, chunk_size=chunk_size)
            verification["actual_sha256"] = actual_hash
            verification["status"] = (
                "ok" if actual_hash == expected_hash else "sha256_mismatch"
            )

        fixed["_verification"] = verification
        # Освобождаем ссылки для сборщика мусора на каждой итерации (освобожденный токен)
        yield fixed


def fork_token_stream(
    records: Iterator[T],
    transform_a: Callable[[T], U1 | None],
    transform_b: Callable[[T], U2 | None],
) -> Iterator[Tuple[U1 | None, U2 | None]]:
    """
    Разветвитель потока токенов: 1 входящий токен -> 2 выходящих потока результатов.
    """
    for record in records:
        yield transform_a(record), transform_b(record)


def write_dual_streams(
    forked_stream: Iterator[Tuple[dict[str, Any] | None, dict[str, Any] | None]],
    out_a_path: str,
    out_b_path: str,
    flush_every: int = 250,
) -> dict[str, Any]:
    """Записывает разветвленные потоки в два NDJSON файла с буферизацией и статистикой."""
    for path in (out_a_path, out_b_path):
        parent = os.path.dirname(path)
        if parent:
            os.makedirs(parent, exist_ok=True)

    stats = {
        "incoming_tokens": 0,
        "written_stream_a": 0,
        "written_stream_b": 0,
        "statuses": {},
    }

    with (
        open(out_a_path, "w", encoding="utf-8", newline="\n") as fa,
        open(out_b_path, "w", encoding="utf-8", newline="\n") as fb,
    ):
        for item_a, item_b in forked_stream:
            stats["incoming_tokens"] += 1

            ref_item = item_a if item_a is not None else item_b
            if isinstance(ref_item, dict):
                st = ref_item.get("_verification", {}).get("status")
                if isinstance(st, str):
                    stats["statuses"][st] = stats["statuses"].get(st, 0) + 1

            if item_a is not None:
                fa.write(
                    json.dumps(item_a, ensure_ascii=False, separators=(",", ":")) + "\n"
                )
                stats["written_stream_a"] += 1

            if item_b is not None:
                fb.write(
                    json.dumps(item_b, ensure_ascii=False, separators=(",", ":")) + "\n"
                )
                stats["written_stream_b"] += 1

            total = stats["written_stream_a"] + stats["written_stream_b"]
            if flush_every > 0 and total > 0 and total % flush_every == 0:
                fa.flush()
                fb.flush()

    return stats


if __name__ == "__main__":
    sample_records = iter(
        [
            {
                "id": f" token-{i} ",
                "path": r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\EVIDENCE_REGISTRY_INDEX.ndjson",
                "sha256": "0" * 64,
            }
            for i in range(500)
        ]
        + [
            {
                "id": " anomalous-token ",
                "path": r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\nonexistent.dat",
                "sha256": "1" * 64,
            }
        ]
    )

    fixed_stream = token_fix_generator(
        sample_records, base_dir=r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror"
    )

    # 1 входящий -> 2 выходящих ветки (Поток A: полные исправленные токены, Поток B: только аномалии)
    forked = fork_token_stream(
        fixed_stream,
        transform_a=lambda r: r,
        transform_b=lambda r: r
        if r.get("_verification", {}).get("status") != "ok"
        else None,
    )

    out_a = r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\stream_tokens_all.ndjson"
    out_b = (
        r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\stream_tokens_anomalies.ndjson"
    )

    result = write_dual_streams(forked, out_a, out_b, flush_every=100)
    print(json.dumps(result, ensure_ascii=False, indent=2))
