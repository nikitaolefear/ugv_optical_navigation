#!/usr/bin/env python3
import json
import urllib.request

with urllib.request.urlopen("http://127.0.0.1:8084/api/owner-diagnostics", timeout=5) as r:
    d = json.load(r)
texts = [
    t
    for t in (d.get("statustext") or [])
    if not str(t.get("text") or "").startswith("S3SRC")
]
print(json.dumps(texts[-30:], indent=2, ensure_ascii=False))
