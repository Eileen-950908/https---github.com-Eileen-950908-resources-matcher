"""上傳到 GitHub 之前，先執行：python check_secrets.py
檢查：(1) 程式碼與檔案裡有沒有看起來像 API 金鑰的字串；(2) .gitignore 有沒有列入 secrets.toml；
(3) 如果這個資料夾是 git 專案，secrets.toml 有沒有被追蹤。有任何問題會回傳非 0 的結果。"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEY = re.compile(r"(?:sk-(?:proj-|svcacct-)?[A-Za-z0-9_\-]{20,}|AIza[A-Za-z0-9_\-]{30,}|AQ\.[A-Za-z0-9_\-]{30,})")
SKIP_DIRS = {".venv", "__pycache__", ".git", "node_modules"}
problems = []

for p in ROOT.rglob("*"):
    if not p.is_file() or any(part in SKIP_DIRS for part in p.parts) or p.suffix in {".pyc", ".png", ".jpg"}:
        continue
    if p.name in {"secrets.toml"}:
        continue   # 真正的 secrets.toml 本來就會有金鑰，重點是它不能被上傳（見下面兩項檢查）
    try:
        text = p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        continue
    for m in KEY.finditer(text):
        problems.append(f"❌ {p.relative_to(ROOT)} 裡有看起來像 API 金鑰的字串：{m.group(0)[:8]}…")

gi = ROOT / ".gitignore"
lines = [ln.strip() for ln in gi.read_text(encoding="utf-8").splitlines()] if gi.exists() else []
if ".streamlit/secrets.toml" not in lines:
    problems.append("❌ .gitignore 沒有列入 .streamlit/secrets.toml")

if (ROOT / ".git").exists():
    try:
        tracked = subprocess.run(["git", "ls-files", ".streamlit/secrets.toml", ".env"], cwd=ROOT, capture_output=True, text=True).stdout.split()
        for f in tracked:
            problems.append(f"❌ {f} 已經被 git 追蹤。請執行：git rm --cached {f}，並且立刻到 OpenAI 後台作廢並重建金鑰")
    except Exception:
        pass

if problems:
    print("\n".join(problems))
    sys.exit(1)
print("✅ 沒有發現寫死的金鑰，.gitignore 已列入 .streamlit/secrets.toml。")
