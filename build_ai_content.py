"""離線產生網站上要「直接顯示」的 AI 內容，存成 ai_content.json。
用法：python build_ai_content.py
金鑰只從環境變數 GEMINI_API_KEY 或本機 .streamlit/secrets.toml 讀取，絕不寫在程式碼或命令列。
產生的內容都標記 reviewed=false，請人工檢查後改成 true；網站會標示「AI 生成」。"""
import json
import os
import re
import sys
from pathlib import Path

import llm

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "ai_content.json"
LANGS = {"vi": "Vietnamese", "id": "Indonesian", "th": "Thai", "ja": "Japanese"}
PERSONAS = [
    {"id": "p1", "zh": "大二、低收入戶、就讀台大電機系的台灣學生", "en": "Taiwanese sophomore, low-income household, NTU EE"},
    {"id": "p2", "zh": "大一外籍生（越南），就讀台大管理學院", "en": "First-year international student from Vietnam, NTU business"},
]


def get_key():
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k:
        return k
    f = ROOT / ".streamlit" / "secrets.toml"
    if f.exists():
        m = re.search(r'^GEMINI_API_KEY\s*=\s*"([^"]+)"', f.read_text(encoding="utf-8"), re.M)
        if m:
            return m.group(1).strip()
    return ""


def main():
    key = get_key()
    if not key:
        sys.exit("找不到 GEMINI_API_KEY（環境變數或 .streamlit/secrets.toml）")
    llm.use_key(key, provider="gemini")
    resources = json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))
    out = {"model": llm.PROVIDERS["gemini"]["model"], "items": {}, "personas": {}, "brief": None}
    if OUT.exists():   # 接續上次沒做完的部分（額度用完時很有用）
        try:
            out["items"] = json.loads(OUT.read_text(encoding="utf-8")).get("items", {})
        except ValueError:
            pass
    for r in resources:
        if r["id"] in out["items"]:
            continue
        facts = {k: r.get(k) for k in ("name", "provider", "amount", "deadline", "documents", "conditions")}
        prompt = ("Using ONLY the facts below, write a 2-sentence plain-language summary in Traditional Chinese, then the same in English, "
                  + ", ".join(LANGS.values()) + ". Do not invent amounts or dates. Also write 3 likely student questions about this program "
                  "(eligibility, deadline, documents, combining with other aid) with short answers, using ONLY the facts; if the facts do not answer "
                  "something, say to check the original announcement. Return JSON with keys zh,en," + ",".join(LANGS)
                  + ' and faq: a list of {"q":{"zh":..,"en":..},"a":{"zh":..,"en":..}}.\n'
                  + json.dumps(facts, ensure_ascii=False))
        text = llm.chat([{"role": "user", "content": prompt}], json_mode=True, temperature=0.2)
        if text is None:
            print("跳過", r.get("id"), llm.LAST["error"])
            if "額度" in (llm.LAST["error"] or "") or "429" in (llm.LAST["error"] or ""):
                break
            continue
        try:
            data = json.loads(text)
            faq = data.pop("faq", []) if isinstance(data, dict) else []
            out["items"][r["id"]] = {"summaries": data, "faq": faq if isinstance(faq, list) else [], "reviewed": False}
        except ValueError:
            print("格式錯誤", r.get("id"))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"完成：{len(out['items'])}/{len(resources)} 筆，已寫入 {OUT.name}（請人工檢查後把 reviewed 改成 true）")


if __name__ == "__main__":
    main()
