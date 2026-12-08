import json
import os


def convert_json_array_to_ndjson(
    input_path: str, output_path: str, chunk_size: int = 1048576
):
    """
    Converts a large JSON array file into NDJSON format safely without loading all into memory.
    """
    if not os.path.exists(input_path):
        print(f"Input not found: {input_path}")
        return

    print(f"Converting {input_path} to NDJSON...")
    decoder = json.JSONDecoder()
    buffer = ""
    count = 0

    with (
        open(input_path, "r", encoding="utf-8-sig") as fin,
        open(output_path, "w", encoding="utf-8") as fout,
    ):
        while True:
            chunk = fin.read(chunk_size)
            if not chunk:
                break
            buffer += chunk
            if buffer.startswith("["):
                buffer = buffer[1:].lstrip()

            while True:
                buffer = buffer.lstrip()
                if not buffer or buffer.startswith("]") or buffer.startswith(","):
                    if buffer.startswith(","):
                        buffer = buffer[1:].lstrip()
                    elif buffer.startswith("]"):
                        break
                    else:
                        break
                try:
                    obj, idx = decoder.raw_decode(buffer)
                    fout.write(json.dumps(obj, ensure_ascii=False) + "\n")
                    count += 1
                    buffer = buffer[idx:].lstrip()
                    if buffer.startswith(","):
                        buffer = buffer[1:].lstrip()
                except json.JSONDecodeError:
                    break

    print(f"Conversion complete. Written {count} records to {output_path}")


if __name__ == "__main__":
    reg_in = os.path.join(
        r"H:\ACTOR_STORAGE_QUARANTINE",
        "apostille-mirror",
        "EVIDENCE_REGISTRY_INDEX.json",
    )
    reg_out = os.path.join(
        r"H:\ACTOR_STORAGE_QUARANTINE",
        "apostille-mirror",
        "EVIDENCE_REGISTRY_INDEX.ndjson",
    )
    if os.path.exists(reg_in):
        convert_json_array_to_ndjson(reg_in, reg_out)
