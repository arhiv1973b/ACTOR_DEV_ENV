#!/usr/bin/env python3

import subprocess
from collections import Counter


def main():
    raw = subprocess.check_output([
        "git",
        "status",
        "--porcelain=v1",
        "-z",
        "--untracked-files=all",
    ])

    entries = raw.split(b"\0")
    grouped = Counter()

    i = 0

    while i < len(entries):
        entry = entries[i]
        i += 1

        if not entry:
            continue

        xy = entry[:2].decode("ascii", errors="replace")
        path = entry[3:].decode("utf-8", errors="surrogateescape")

        # Rename/copy records have a second pathname.
        if "R" in xy or "C" in xy:
            i += 1

        normalized = path.replace("\\", "/")
        parts = normalized.split("/")
        top = parts[0] if len(parts) > 1 else "<root>"

        grouped[(xy, top)] += 1

    print(f"{'Count':<6} | {'Code':<4} | {'Top Directory'}")
    print("-" * 45)

    for (xy, top), count in grouped.most_common():
        print(f"{count:<6} | {xy:<4} | {top}")

    print("-" * 45)
    print(f"Total groups: {len(grouped)}")
    print(f"Total entries: {sum(grouped.values())}")


if __name__ == "__main__":
    main()
