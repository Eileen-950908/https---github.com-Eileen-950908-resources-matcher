"""AI 助理：(1) 用一句話描述自己，AI 幫你填表；(2) 針對你的比對結果回答問題。
設計原則：AI 只能根據程式提供的資料回答；回答完會檢查裡面的金額、日期、網址是不是真的出現在資料裡。"""
import json
import re
import urllib.request

import ntu
from advisor import collect_docs, est_range, money, name_of, pick, reasons_text
import status as S

OLLAMA_URL = "http://localhost:11434/api/chat"
NATIONALITIES = ["本國籍", "外國籍", "僑生", "港澳生"]
STATUSES = ["已在臺就學", "尚未來臺"]
LEVELS = ["大學", "碩士", "博士"]
YEARS = ["不適用", "大一", "大二", "大三", "大四以上"]
IDENTITIES = ["原住民", "身心障礙", "低收入戶", "中低收入戶", "特殊境遇家庭", "新住民子女"]
REGIONS = ["台北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣", "苗栗縣", "台中市", "彰化縣", "南投縣", "雲林縣",
           "嘉義市", "嘉義縣", "台南市", "高雄市", "屏東縣", "宜蘭縣", "花蓮縣", "台東縣", "澎湖縣", "金門縣", "連江縣", "其他"]
BRACKETS = [(50, "50 萬以下"), (100, "50–100 萬"), (150, "100–150 萬"), (200, "150–200 萬"), (10**9, "200 萬以上")]


# ====================== 系所辨識 ======================
def _build_aliases():
    al = {}
    for v, info in ntu._INFO.items():
        d = info["dept"]
        base = re.sub(r"\(.*?\)", "", d)
        stems = {base, re.sub(r"(學系|系|研究所|所)$", "", base)}
        for p in re.findall(r"\((.*?)\)", d):
            stems |= {p, re.sub(r"(學系|系)$", "", p)}
        en = info["label_en"].split(" | ")[-1].replace(" (graduate)", "").lower()
        if len(en) >= 6:
            stems.add(en)
        for s in stems:
            if len(s) >= 2:
                al.setdefault(s, set()).add(v)
    return al


ALIASES = _build_aliases()


def resolve_dept(text):
    t = (text or "").replace("臺", "台")
    tl = t.lower()
    for alias in sorted(ALIASES, key=len, reverse=True):
        if (alias in t or alias in tl) and len(ALIASES[alias]) == 1:
            return next(iter(ALIASES[alias]))
    return None


# ====================== 規則式解析（沒有 AI 時的退路） ======================
def _bracket(v):
    for cap, name in BRACKETS:
        if v < cap:
            return name
    return BRACKETS[-1][1]


def parse_rules(text):
    t = (text or "").replace("臺", "台")
    tl = t.lower()
    u = {}
    if re.search(r"僑生|overseas chinese", tl):
        u["nationality"] = "僑生"
    elif re.search(r"港澳|香港|澳門|hong kong|macau|macao", tl):
        u["nationality"] = "港澳生"
    elif re.search(r"外籍|外國|international student|foreign|不是台灣人|非台灣", tl):
        u["nationality"] = "外國籍"
    if re.search(r"尚未來台|還沒來台|準備來台|想來台|申請來台|from abroad|planning to (study|come)|want to study in taiwan|will study in taiwan|apply(ing)? to (study )?in taiwan", tl):
        u["status"] = "尚未來臺"
    elif re.search(r"已在台|在台(?:灣)?(?:就讀|念書|唸書|讀書|求學|留學)|目前就讀|正在就讀|currently (studying|enrolled)", tl):
        u["status"] = "已在臺就學"
    if re.search(r"博士|phd|doctoral|doctorate", tl):
        u["level"] = "博士"
    elif re.search(r"碩士|研究所|master", tl):
        u["level"] = "碩士"
    elif re.search(r"大學|大[一二三四五]|bachelor|undergrad|freshman|sophomore|junior|senior", tl):
        u["level"] = "大學"
    if u.get("level", "大學") == "大學":
        for pat, val in ((r"大一|一年級|freshman", "大一"), (r"大二|二年級|sophomore", "大二"), (r"大三|三年級|junior", "大三"), (r"大四|大五|四年級|senior", "大四以上")):
            if re.search(pat, tl):
                u["year"] = val
                break
    d = resolve_dept(t)
    if d:
        u["dept"] = d
    short = {r[:-1]: r for r in REGIONS[:-1] if r not in ("新竹市", "新竹縣", "嘉義市", "嘉義縣")}
    short.update({"新竹市": "新竹市", "新竹縣": "新竹縣", "嘉義市": "嘉義市", "嘉義縣": "嘉義縣"})
    for sh in sorted(short, key=len, reverse=True):
        if sh in t and not (sh == "台北" and "新台北" in t):
            u["region"] = short[sh]
            break
    for en, zh in (("kaohsiung", "高雄市"), ("taichung", "台中市"), ("tainan", "台南市"), ("taoyuan", "桃園市"), ("new taipei", "新北市"), ("taipei", "台北市")):
        if "region" not in u and en in tl:
            u["region"] = zh
    ids = []
    if re.search(r"中低收", t):
        ids.append("中低收入戶")
    if re.search(r"(?<!中)低收", t):
        ids.append("低收入戶")
    for pat, val in ((r"原住民|indigenous", "原住民"), (r"身障|身心障礙|disabilit", "身心障礙"), (r"特殊境遇", "特殊境遇家庭"), (r"新住民", "新住民子女")):
        if re.search(pat, tl):
            ids.append(val)
    if ids:
        u["identities"] = ids
    m = re.search(r"(?:年收入|家庭年收入|家庭收入|年所得|income)[^\d]{0,8}(\d+)\s*(?:萬|0000)?", tl)
    if m:
        v = float(m.group(1))
        u["income"] = _bracket(v if v < 10000 else v / 10000)
    return u


# ====================== AI 解析 ======================
def ollama_chat(messages, model="qwen2.5:7b", json_mode=False, timeout=120, temperature=0.2):
    body = {"model": model, "stream": False, "messages": messages, "options": {"temperature": temperature}}
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read())["message"]["content"].strip() or None
    except Exception:
        return None


def profile_prompt(text):
    return (
        "Read a student's self-description and fill a form. Return ONLY one JSON object with keys:\n"
        '{"nationality": string|null, "status": string|null, "level": string|null, "year": string|null, '
        '"dept_text": string|null, "region": string|null, "income_wan": number|null, "identities": []}\n'
        "Rules: use ONLY what the text says; if not stated use null (or []). Never guess.\n"
        f"nationality in {NATIONALITIES} (外國籍 = non-Taiwanese excluding Hong Kong/Macau/Mainland). status in {STATUSES} "
        "(尚未來臺 = still abroad, planning to apply to study in Taiwan). "
        f"level in {LEVELS}. year in {YEARS} (only for bachelor's students). "
        "dept_text = the department or major name exactly as the student wrote it. "
        f"region = where their household is registered, one of {REGIONS}. income_wan = household yearly income in units of NT$10,000. "
        f"identities subset of {IDENTITIES}.\n\nStudent text:\n\"\"\"\n{text[:1500]}\n\"\"\"\n"
    )


def _parse_json(raw):
    if not raw:
        return None
    s = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    try:
        return json.loads(s)
    except Exception:
        m = re.search(r"\{.*\}", s, flags=re.S)
        try:
            return json.loads(m.group(0)) if m else None
        except Exception:
            return None


def validate_profile(data):
    u = {}
    if not isinstance(data, dict):
        return u
    for k, allowed in (("nationality", NATIONALITIES), ("status", STATUSES), ("level", LEVELS), ("year", YEARS), ("region", REGIONS)):
        if data.get(k) in allowed:
            u[k] = data[k]
    ids = [i for i in (data.get("identities") or []) if i in IDENTITIES]
    if ids:
        u["identities"] = ids
    d = resolve_dept(data.get("dept_text") or "")
    if d:
        u["dept"] = d
    try:
        if data.get("income_wan") not in (None, ""):
            u["income"] = _bracket(float(data["income_wan"]))
    except Exception:
        pass
    return u


def parse_profile(text, use_llm=False, model="qwen2.5:7b"):
    """回傳 (updates, method)。method 為 'ai+rules' 或 'rules'。AI 的結果會被驗證，不合法的值一律丟掉。"""
    updates = parse_rules(text)
    method = "rules"
    if use_llm and (text or "").strip():
        data = _parse_json(ollama_chat([{"role": "user", "content": profile_prompt(text)}], model=model, json_mode=True, temperature=0))
        ai = validate_profile(data)
        if ai:
            updates.update(ai)
            method = "ai+rules"
    return updates, method


def to_widget_state(u):
    """把解析結果轉成表單元件的 session_state 鍵值。"""
    w = {}
    for k, key in (("nationality", "w_f_nationality"), ("status", "w_f_status"), ("level", "w_f_level"), ("year", "w_f_year"),
                   ("region", "w_f_region"), ("income", "w_f_income")):
        if k in u:
            w[key] = u[k]
    if "identities" in u:
        w["w_f_identities"] = u["identities"]
    if "dept" in u:
        w["w_f_dept"] = u["dept"]
    if u.get("nationality") in ("外國籍", "僑生", "港澳生") and "region" not in u:
        w["w_f_region"] = "其他"
    if u.get("status") == "尚未來臺":
        w["w_f_year"] = "不適用"
        w.setdefault("w_f_dept", ntu.NONE)
    return w


def describe_updates(u, lang):
    from i18n import label
    names = {"nationality": ("國籍／身分別", "Nationality"), "status": ("目前狀態", "Status"), "level": ("學制", "Level"), "year": ("年級", "Year"),
             "dept": ("科系", "Department"), "region": ("戶籍", "Registered residence"), "income": ("家庭年收入", "Household income"), "identities": ("特殊身分", "Categories")}
    out = []
    for k, v in u.items():
        kind = {"dept": "dept", "identities": "identity", "income": "income"}.get(k, k)
        vals = v if isinstance(v, list) else [v]
        out.append(f"{names[k][0 if lang == 'zh' else 1]}：" + ("、" if lang == "zh" else ", ").join(label(kind, x, lang) for x in vals))
    return out


# ====================== 針對結果問答 ======================
def _item_context(r, profile, lang):
    info = r["status_info"]
    listed, common = collect_docs([r], lang)
    return {
        "name": name_of(r, lang), "result": r["status"],
        "date_status": S.status_text(info, lang), "next_window": S.next_text(info, lang),
        "deadline_text": pick(r, "deadline", lang), "amount": pick(r, "amount", lang),
        "estimated_NTD_per_year": est_range(r, profile), "things_to_verify": reasons_text(r, lang) or None,
        "how_to_apply": pick(r, "apply_via", lang) or None, "documents_named": next(iter(listed.values()), None),
        "mutually_exclusive_group": r.get("exclusive_group"), "source_url": r["url"],
    }


def build_context(items, profile, lang, limit=14):
    ranked = sorted(items, key=lambda r: (S.ORDER[r["status_info"]["state"]], 0 if r["status"] == "符合" else 1))[:limit]
    return json.dumps([_item_context(r, profile, lang) for r in ranked], ensure_ascii=False, indent=1)


def chat_prompt(question, history, items, profile, lang):
    language = "English" if lang == "en" else "Traditional Chinese (繁體中文)"
    ctx = build_context(items, profile, lang)
    hist = "".join(f"Student: {q}\nAdvisor: {a}\n" for q, a in history[-3:])
    return (
        f"You are a warm, honest scholarship advisor. Answer in {language}, in at most 180 words.\n"
        "Use ONLY the JSON below (the programs this student matched). Never invent programs, amounts, dates, conditions or URLs; "
        "do not do your own arithmetic. If the data does not answer the question, say you do not have that information.\n"
        "Programs with result 可能符合 are only possibly eligible: remind the student to verify things_to_verify. "
        "Closed programs may only be mentioned as preparation for the next round. When you recommend a program, name it and give its source_url.\n\n"
        f"PROGRAMS:\n{ctx}\n\n{hist}Student: {question}\nAdvisor:"
    ), ctx


def unsupported(text, blob):
    """回答裡的網址、日期、金額如果沒出現在提供的資料裡，就列出來。"""
    blob_n = blob.replace(",", "")
    bad = set()
    for m in re.finditer(r"https?://[^\s)）」』>]+", text):
        u = m.group(0).rstrip(".,;、，。")
        if u not in blob:
            bad.add(u)
    for m in re.finditer(r"\d{4}-\d{2}-\d{2}", text):
        if m.group(0) not in blob:
            bad.add(m.group(0))
    for m in re.finditer(r"\d[\d,]{3,}", text):
        n = m.group(0).replace(",", "")
        if len(n) >= 4 and not re.fullmatch(r"20\d\d", n) and n not in blob_n:
            bad.add(m.group(0))
    return sorted(bad)


def answer(question, history, items, profile, lang, model="qwen2.5:7b"):
    """回傳 (回答或 None, 不被資料支持的內容清單)。"""
    prompt, ctx = chat_prompt(question, history, items, profile, lang)
    raw = ollama_chat([{"role": "user", "content": prompt}], model=model, timeout=120)
    if raw is None:
        return None, []
    return raw, unsupported(raw, ctx + " " + question)


# ====================== 不需要 AI 的快速回答（程式直接整理） ======================
def quick_priority(items, lang, limit=5):
    zh = lang == "zh"
    rows = [r for r in sorted(items, key=lambda r: S.sort_key(r["status_info"])) if r["status_info"]["state"] not in S.CLOSED_STATES][:limit]
    if not rows:
        return "目前沒有可以立刻申請的項目；請看「申請時程」分頁的下一輪預計時間。" if zh else "Nothing is open right now; see the Timeline tab for the next expected windows."
    head = "依受理狀態與截止日，建議這個順序處理：" if zh else "Suggested order, by status and deadline:"
    return head + "\n" + "\n".join(f"{i}. **{name_of(r, lang)}**（{r['status'] if zh else {'符合': 'eligible', '可能符合': 'possibly eligible'}[r['status']]}）：{S.status_text(r['status_info'], lang)}"
                                  for i, r in enumerate(rows, 1))


def quick_conflicts(items, lang):
    zh = lang == "zh"
    groups = {}
    for r in items:
        if r.get("exclusive_group"):
            groups.setdefault(r["exclusive_group"], []).append(r)
    lines = [("以下項目我保守假設不能同時領取（有些來自公告明文，有些是我的假設），請逐項確認規定：" if zh else "I conservatively assume these cannot be combined (some are stated in notices, some are my assumption); please check each rule:")]
    found = False
    for g, rs in groups.items():
        if len(rs) > 1:
            found = True
            lines.append("- " + ("、" if zh else ", ").join(name_of(r, lang) for r in rs))
    for r in items:
        for note in (r["conditions"].get("manual_review_en") if lang == "en" and r["conditions"].get("manual_review_en") else r["conditions"].get("manual_review") or []):
            if re.search(r"不得兼領|不可兼領|擇一|only one|cannot be combined|may not (also )?(hold|receive)", note):
                found = True
                lines.append(f"- **{name_of(r, lang)}**：{note}")
    if not found:
        return "你目前的比對結果裡，我沒有查到需要擇一的項目。" if zh else "I found no mutually exclusive programs among your matches."
    return "\n".join(lines)


def quick_docs(items, lang):
    zh = lang == "zh"
    open_items = [r for r in items if r["status_info"]["state"] not in S.CLOSED_STATES]
    use = open_items or items
    listed, common = collect_docs(use, lang)
    out = [("**公告列明的文件**" if zh else "**Documents named in announcements**")]
    out += [f"- {n}：" + ("；" if zh else "; ").join(ds) for n, ds in listed.items()] or ["- —"]
    out += [("**常見文件（依條件推估，請以原公告為準）**" if zh else "**Commonly required documents (inferred; check the original)**")] + [f"- {d}" for d in common]
    return "\n".join(out)
