"""Materialize the mixed demonstration cases on newly generated test prints."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import metadata


def prepare(directory):
    files = sorted(f for f in directory.iterdir() if f.suffix in (".jpg", ".png"))
    assert len(files) == 20
    for i, p in enumerate(files, 1):
        b = p.read_bytes()
        info = metadata.inspect_image(b)
        if i not in {2, 4, 7, 10, 13, 15, 16, 19}:
            assert info["state"] == "none"
            continue
        if info["writable"]:
            p.write_bytes(metadata.embed(b, "YZ-DEMO", "JY-%03d" % i, "1"))
        stored = metadata.inspect_image(p.read_bytes())
        assert stored["state"] == "present" and stored["records"][0]["ProduceID"] == "JY-%03d" % i


if __name__ == "__main__":
    prepare(Path(__file__).resolve().parents[1] / "samples")
