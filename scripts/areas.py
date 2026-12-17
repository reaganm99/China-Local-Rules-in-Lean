"""Normalise a pinned, MIT-licensed regional snapshot. No downloading during builds."""
import csv
import hashlib
import json
import sys
from pathlib import Path
from collections import Counter, defaultdict

ROOT = Path(__file__).resolve().parents[1]
URL = "https://raw.githubusercontent.com/slightlee/regions-data/aaf2d5e395a85eddc169dd32b17525a8af8ca328/data/processed/regions_20261109_105900.json"
SHA256 = "38ced9b14d304f626c2e1a04da9dc9c001691eb6bdad94d4bedbb35eb90e158a"
PROVINCES = set("11 12 13 14 15 21 22 23 31 32 33 34 35 36 37 41 42 43 44 45 46 50 51 52 53 54 61 62 63 64 65".split())


def main(src):
    raw = Path(src).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256:
        sys.exit("区划快照散列不同，请核对版本并重新审查变更。")
    rows = json.loads(raw)["data"]
    grouped = defaultdict(list)
    levels = Counter()
    for row in rows:
        code, name, lvl = row["code"], row["name"], row["level"]
        if code[:2] not in PROVINCES:
            continue
        kind = row["type"]
        if lvl == 4:  # navigation labels only, no inference of government powers
            kind = next(t for t in ("区公所", "街道", "苏木", "乡", "镇") if name.endswith(t))
        grouped[code[:2]].append((code, row["parent_code"] or "", lvl, kind, name))
        levels[lvl] += 1
    if levels != {1: 31, 2: 333, 3: 2847, 4: 38723}:
        raise ValueError(levels)
    for key, items in sorted(grouped.items()):
        dest = ROOT / "data" / "areas" / (key + ".csv")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("w", encoding="utf-8", newline="") as out:
            writer = csv.writer(out, lineterminator="\n")
            writer.writerow(["代码", "上级代码", "目录层次", "类别", "名称"])
            writer.writerows(sorted(items, key=lambda x: (x[2], x[0])))
    print(dict(levels))


if __name__ == "__main__":
    main(sys.argv[1])
