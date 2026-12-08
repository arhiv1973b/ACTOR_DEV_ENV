import json
import os
from typing import Iterator


def stream_json_chunks(file_path: str, chunk_size: int = 65536) -> Iterator[dict]:
    """
    Memory-efficient chunked JSON decoder for large registry files.
    """
    if not os.path.exists(file_path):
        print(f"Registry file not found: {file_path}")
        return

    decoder = json.JSONDecoder()
    buffer = ""

    with open(file_path, "r", encoding="utf-8-sig") as f:
        while True:
            chunk = f.read(chunk_size)
            if not chunk:
                break
            buffer += chunk
            buffer = buffer.lstrip()
            # If buffer starts with array bracket '['
            if buffer.startswith("["):
                buffer = buffer[1:].lstrip()

            while True:
                buffer = buffer.lstrip()
                if not buffer or buffer.startswith("]"):
                    break
                try:
                    obj, idx = decoder.raw_decode(buffer)
                    yield obj
                    buffer = buffer[idx:].lstrip()
                    if buffer.startswith(","):
                        buffer = buffer[1:].lstrip()
                except json.JSONDecodeError:
                    # Need more data in buffer
                    break


if __name__ == "__main__":
    registry_path = os.path.join(
        r"H:\ACTOR_STORAGE_QUARANTINE",
        "apostille-mirror",
        "EVIDENCE_REGISTRY_INDEX.json",
    )
    if os.path.exists(registry_path):
        print(f"Streaming evidence registry chunks from {registry_path}...")
        count = 0
        try:
            for record in stream_json_chunks(registry_path):
                count += 1
                if count <= 5:
                    print(
                        f"Record {count}:",
                        record.get("id", record.get("filename", "N/A")),
                    )
                if count >= 100:  # Limit for test demo
                    break
        except Exception as e:
            print(f"Streaming completed with notice: {e}")
        print(f"Total records streamed: {count}")
    else:
        print("Registry located in quarantine.")
