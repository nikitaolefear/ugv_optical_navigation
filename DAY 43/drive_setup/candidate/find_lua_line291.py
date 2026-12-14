#!/usr/bin/env python3
from pathlib import Path
import os

needle = "Invalid UGVB_SERVICE"
hits = []
for root in ("/home/ugvs2", "/var/lib"):
    for dp, dns, fns in os.walk(root):
        for fn in fns:
            if fn != "ugv_brake.lua":
                continue
            path = Path(dp) / fn
            try:
                lines = path.read_text(errors="ignore").splitlines()
            except Exception:
                continue
            for i, line in enumerate(lines, 1):
                if needle in line:
                    hits.append((str(path), i, line.strip(), len(lines)))
                    # show context around assert
                    print("FILE", path, "lines", len(lines))
                    for j in range(max(1, i - 3), min(len(lines), i + 3) + 1):
                        print(f"  {j}:{lines[j-1]}")
                    print("  service3?", any("service == 3" in l or "SERVICE\") ~= 3" in l for l in lines))
                    print("  UGVWEBMAN1?", any("UGVWEBMAN1" in l for l in lines))
                    print("  cutoff_latched?", any("cutoff_latched" in l for l in lines))
                    print("  UGVWEBBR01?", any("UGVWEBBR01" in l for l in lines))
        depth = dp.count(os.sep) - root.count(os.sep)
        if depth > 5:
            dns[:] = [d for d in dns if d not in (".git", "node_modules", "__pycache__")]

print("HITS", hits)
