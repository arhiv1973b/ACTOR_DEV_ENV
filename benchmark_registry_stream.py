import json
import os
import re
import time
import tracemalloc
from typing import Iterator

_WS_OR_SEP = re.compile(r"[\s,]+")


def iter_json_array_no_copy(
    file_path: str,
    chunk_size: int = 1_048_576,
    compact_threshold: int = 262_144,
) -> Iterator[dict]:
    decoder = json.JSONDecoder()
    buffer = ""
    pos = 0
    seen_array_open = False

    with open(file_path, "r", encoding="utf-8-sig") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk and pos >= len(buffer):
                break

            if chunk:
                if pos >= compact_threshold:
                    buffer = buffer[pos:]
                    pos = 0
                buffer += chunk

            while True:
                match = _WS_OR_SEP.match(buffer, pos)
                if match:
                    pos = match.end()

                if pos >= len(buffer):
                    break

                ch = buffer[pos]
                if not seen_array_open:
                    if ch == "[":
                        seen_array_open = True
                        pos += 1
                        continue
                    raise ValueError(f"Ожидался '[' в начале массива, получено: {ch!r}")

                if ch == "]":
                    pos += 1
                    return

                try:
                    obj, next_pos = decoder.raw_decode(buffer, pos)
                except json.JSONDecodeError:
                    break

                pos = next_pos
                if isinstance(obj, dict):
                    yield obj


if __name__ == "__main__":
    target_file = (
        r"H:\ACTOR_STORAGE_QUARANTINE\apostille-mirror\EVIDENCE_REGISTRY_INDEX.json"
    )
    if os.path.exists(target_file):
        print(f"Benchmarking stream parser on {target_file}...")
        tracemalloc.start()
        start = time.perf_counter()
        count = 0
        for rec in iter_json_array_no_copy(target_file):
            count += 1
        elapsed = time.perf_counter() - start
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(f"Total records parsed: {count}")
        print(f"Elapsed time: {elapsed:.3f}s")
        print(f"Peak traced memory: {peak / (1024 * 1024):.2f} MB")
    else:
        print("Target file not found in quarantine.")
