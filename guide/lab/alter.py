"""Make one change to the proof in BLean's Ticket export."""
from pathlib import Path
import sys


def change(data):
    # Row 1 is bvar 1 (p). Row 2 is bvar 3 (P).
    before = b'"ie":7,"lam":{"binderInfo":"default","body":1,'
    after = before[:-2] + b'2,'
    if data.count(before) != 1:
        raise ValueError("Unexpected Ticket export. Inspect the rows first.")
    out = data.replace(before, after)
    if (len(out) != len(data) or
            sum(a != b for a, b in zip(data, out)) != 1):
        raise ValueError("Expected exactly one different byte.")
    return out


if __name__ == "__main__":
    sys.stdout.buffer.write(change(Path(sys.argv[1]).read_bytes()))
