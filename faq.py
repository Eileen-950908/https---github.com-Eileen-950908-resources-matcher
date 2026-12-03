"""不需要金鑰的問答：用關鍵字在「你的比對結果」與「預先產生的常見問答」裡找答案。
答案的內容全部來自 resources.json 的欄位，或離線產生並標示的 ai_content.json，沒有任何即時 AI。"""
import re

INTENTS = {
    "deadline": r"截止|期限|何時|什麼時候|幾號|日期|開放|deadline|when|due|date|open",
    "amount": r"多少|金額|獎金|錢|領|amount|how much|money|award",
    "docs": r"文件|證明|準備|資料|表格|document|prepare|proof|paperwork",
    "apply": r"怎麼|如何|在哪|哪裡|申請方式|管道|apply|how do|where|submit",
}
_STOP = set("的了是我你嗎呢吧什麼怎麼可以有沒有一個 the a an is are of to for do i my can".split())


def tokens(text):
    text = (text or "").lower()
    out = set(re.findall(r"[a-z0-9]{2,}", text))
    for chunk in re.findall(r"[一-鿿]+", text):
        out.update(chunk[i:i + 2] for i in range(len(chunk) - 1))
        if len(chunk) == 1:
            out.add(chunk)
    return {x for x in out if x not in _STOP}


def _pick(r, key, lang):
    return (r.get(key + "_en") if lang == "en" and r.get(key + "_en") else r.get(key)) or ""


def _name(r, lang):
    return (r.get("name_en") if lang == "en" and r.get("name_en") else r.get("name")) or ""


def _mentioned(question, matched, lang):
    """問題裡提到哪些獎助學金：名稱／提供單位的字詞重疊；只出現在少數項目的字詞，一個就夠。"""
    q = tokens(question)
    common = tokens("獎學金 助學金 補助 scholarship grant aid")
    names = {}
    for r in matched:
        names[r["id"]] = (tokens(_name(r, lang)) | tokens(r.get("name", "")) | tokens(r.get("provider", ""))) - common
    df = {}
    for ns in names.values():
        for x in ns:
            df[x] = df.get(x, 0) + 1
    scored = []
    for r in matched:
        hits = q & names[r["id"]]
        if len(hits) >= 2 or any(df[x] <= 3 for x in hits):
            scored.append((len(hits), r))
    scored.sort(key=lambda x: -x[0])
    return [r for _, r in scored[:2]]


def _from_fields(r, intent, lang, status_lines):
    zh = lang == "zh"
    name = _name(r, lang)
    if intent == "deadline":
        lines = "\n".join(f"- {x}" for x in status_lines(r["status_info"], lang)) if r.get("status_info") else ""
        return f"**{name}**\n" + (lines or "") + f"\n- {'公告上的期限' if zh else 'Deadline in the announcement'}: {_pick(r, 'deadline', lang) or ('資料裡沒有' if zh else 'not in our data')}"
    if intent == "amount":
        return f"**{name}**\n- {'金額' if zh else 'Amount'}: {_pick(r, 'amount', lang) or ('資料裡沒有' if zh else 'not in our data')}"
    if intent == "docs":
        docs = r.get("documents_en") if (not zh and r.get("documents_en")) else r.get("documents")
        body = "\n".join(f"- {d}" for d in docs) if docs else ("- 公告沒有列出文件，請看原公告" if zh else "- The announcement lists no documents; check the original")
        return f"**{name}**（{'公告列明的文件' if zh else 'documents named in the announcement'}）\n{body}"
    if intent == "apply":
        via = _pick(r, "apply_via", lang)
        return f"**{name}**\n- {'申請方式' if zh else 'How to apply'}: {via or ('資料裡沒有，請看原公告' if zh else 'not in our data; see the original announcement')}\n- {'官方／來源網址' if zh else 'Source'}: {r.get('url', '')}"
    return None


def search(question, matched, ai_items, lang, status_lines):
    """回傳 (答案文字, 類型)；類型是 'fields'（來自資料欄位）、'faq'（預先產生的問答）或 'none'。"""
    zh = lang == "zh"
    res = _mentioned(question, matched, lang)
    q = tokens(question)

    # 1. 預先產生的常見問答（有提到某個項目就只看它的；否則看全部比對結果）
    best, best_score = None, 0
    for r in (res or matched):
        for item in (ai_items.get(r["id"], {}).get("faq") or []):
            qs = item.get("q", {})
            cand = tokens(qs.get("zh", "")) | tokens(qs.get("en", ""))
            score = len(q & cand) / (len(q) ** 0.5 * max(1, len(cand)) ** 0.5) if q and cand else 0
            if score > best_score:
                best, best_score = (r, item), score
    if best and best_score >= 0.3:
        r, item = best
        a = item.get("a", {})
        text = a.get(lang) or a.get("zh") or a.get("en")
        if text:
            return f"**{_name(r, lang)}**\n\n{text}", "faq"

    # 2. 依問題類型，直接用資料欄位回答
    for intent, pat in INTENTS.items():
        if re.search(pat, question.lower()):
            if res:
                return "\n\n".join(_from_fields(r, intent, lang, status_lines) for r in res), "fields"
            if intent == "docs":
                return None, "none"
            break
    return None, "none"
