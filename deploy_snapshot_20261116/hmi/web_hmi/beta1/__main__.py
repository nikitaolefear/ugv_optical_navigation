import json
import os
import sys
from pathlib import Path

from . import create_app

if __name__ == "__main__":
    profile = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    tokens = {role: os.environ["BETA_"+role.upper()] for role in ("operator", "engineer", "simulator")}
    app = create_app(profile, tokens, Path(os.environ["LOCALAPPDATA"]) / "UGV-Beta1-DEMO")
    try:
        app.run(host="127.0.0.1", port=5051, use_reloader=False)
    finally:
        app.extensions["beta1"][2]()

