"""最後階段的推薦：排序由程式決定，LLM 只負責把結果寫成易讀的建議。
LLM 失敗或沒開啟時，自動退回模板文字。已截止的項目排在最後，不列入申請順序。
"""
import json
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/chat"


def rank_candidates(result):
    """未截止的排前面；符合優先於可能符合；再依截止日。排序完全由程式決定。"""
    items = [dict(r, _order=0) for r in result["符合"]] + \
            [dict(r, _order=1) for r in result["可能符合"]]
    items.sort(key=lambda r: (bool(r.get("closed")), r["_order"], r["deadline"]))
    return items


def template_summary(items):
    if not items:
        return "目前沒有找到符合或可能符合的資源。建議放寬條件或補充資料庫。"
    open_items = [r for r in items if not r.get("closed")]
    closed_items = [r for r in items if r.get("closed")]
    lines = []
    if open_items:
        lines.append("依符合程度與截止日，建議申請順序：")
        for i, r in enumerate(open_items, 1):
            note = "，但需再確認：" + "；".join(r["reasons"]) if r["reasons"] else ""
            lines.append(f"{i}. {r['name']}（{r['status']}，截止 {r['deadline']}）{note}")
    else:
        lines.append("目前沒有仍在受理中的項目。")
    if closed_items:
        lines.append("")
        lines.append("以下項目這次已截止，可留意下次受理時間先準備：")
        for r in closed_items:
            lines.append(f"- {r['name']}（{r['status']}）")
    return "\n".join(lines)


def build_prompt(items):
    slim = [
        {
            "順序": i,
            "名稱": r["name"],
            "類型": r["type"],
            "狀態": r["status"],
            "已截止": bool(r.get("closed")),
            "截止日": r["deadline"],
            "金額": r["amount"],
            "需再確認": r["reasons"],
        }
        for i, r in enumerate(items, 1)
    ]
    return (
        "你是大學生資源申請顧問。以下是已經由程式比對好的結果，順序也已排好。\n"
        "請用繁體中文寫一段 250 字以內的申請建議。\n"
        "規則：\n"
        "1. 只能使用下方資料，不可新增任何金額、日期、條件或資源。\n"
        "2. 照給定順序說明，不要重新排序。\n"
        "3. 狀態為「可能符合」的，必須提醒使用者去確認「需再確認」的項目。\n"
        "4. 「已截止」為 true 的項目，只能說這次已截止、可留意下次受理，不可建議現在申請。\n"
        "5. 最後加一句：結果僅供參考，以官方公告為準。\n\n"
        + json.dumps(slim, ensure_ascii=False, indent=2)
    )


def llm_summary(items, model="qwen2.5:7b", timeout=60):
    """呼叫本機 Ollama。任何錯誤都回傳 None，由呼叫端退回模板。"""
    if not items:
        return None
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(items)}],
        "stream": False,
        "options": {"temperature": 0.2},
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = json.loads(resp.read())["message"]["content"].strip()
        return text or None
    except Exception:
        return None


def recommend(result, use_llm=False, model="qwen2.5:7b"):
    """回傳 (文字, 來源)。來源為 'llm' 或 'template'。"""
    items = rank_candidates(result)
    if use_llm:
        text = llm_summary(items, model=model)
        if text:
            return text, "llm"
    return template_summary(items), "template"