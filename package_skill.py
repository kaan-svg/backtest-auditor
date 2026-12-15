"""Builds backtest-auditor.zip for uploading to Claude: the skill folder at the top level of the zip."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "backtest-auditor.zip"
files = [ROOT / "SKILL.md", *(ROOT / "references").rglob("*"), *(ROOT / "scripts").rglob("*")]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for f in files:
        if f.is_file() and "__pycache__" not in f.parts:
            z.write(f, "backtest-auditor/" + f.relative_to(ROOT).as_posix())
print(out)
