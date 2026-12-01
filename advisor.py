"""最後階段：用比對結果產生「申請計畫」（文件清單、預估金額、建議與鼓勵）。
金額與文件清單由程式整理；AI 只負責排版、說明與鼓勵。AI 失敗時退回內建模板。
"""
import json
import urllib.request

import status as S

OLLAMA_URL = "http://localhost:11434/api/chat"


# ---------- 小工具 ----------
def pick(r, field, lang):
    """英文介面優先取 xxx_en，沒有就退回中文。"""
    if lang == "en" and r.get(field + "_en"):
        return r[field + "_en"]
    return r.get(field, "")


def name_of(r, lang):
    return pick(r, "name", lang)


def reasons_text(r, lang):
    sep = "；" if lang == "zh" else "; "
    return sep.join(x[lang] for x in r.get("reasons", []))


def money(n):
    return f"NT$ {int(n):,}"


# ---------- 分組 ----------
def split_items(result):
    """回傳 (目前可申請, 已截止)。符合排在可能符合前面，再依截止日。"""
    items = [dict(r, _o=0) for r in result["符合"]] + [dict(r, _o=1) for r in result["可能符合"]]
    items.sort(key=lambda r: (r["_o"], r.get("deadline", "")))
    return [r for r in items if not r.get("closed")], [r for r in items if r.get("closed")]


# ---------- 預估金額 ----------
def est_range(r, profile):
    by = r.get("est_by_level")
    if by and profile["level"] in by:
        lo, hi = by[profile["level"]]
        return lo, hi
    lo, hi = r.get("est_year_min"), r.get("est_year_max")
    if lo is None and hi is None:
        return None
    return (lo if lo is not None else hi), (hi if hi is not None else lo)


def estimate(items, profile):
    per, unknown, groups, best = [], 0, {}, {}
    for r in items:
        rng = est_range(r, profile)
        if rng is None:
            unknown += 1
            continue
        per.append((r, rng))
        g = r.get("exclusive_group") or r["id"]
        groups[g] = max(groups.get(g, 0), rng[1])
        if g not in best or rng[1] > best[g][1][1]:
            best[g] = (r, rng)
    return {
        "picks": list(best.values()),
        "per": per,
        "single_best": max((rng[1] for _, rng in per), default=0),
        "combined_upper": sum(groups.values()),
        "unknown": unknown,
    }


# ---------- 文件清單 ----------
def common_docs(r):
    """依條件推估的常見文件（不是公告原文列明的），回傳 [(中文, 英文)]。"""
    c = r["conditions"]
    status = c.get("status")
    if status and "已在臺就學" not in status:
        return [("高級中等以上學校畢業證明與成績單（依簡章要求）",
                 "Diploma and transcripts from upper-secondary school or above (as required by the brochure)"),
                ("簡章列出的其他文件（請依你所在地區的駐外館處簡章）",
                 "Any other documents listed in the brochure of your local Taiwan representative office")]
    docs = [("申請書（依原公告格式）", "Application form (in the format of the original announcement)"),
            ("學生證影本（含本學期註冊章）或在學證明",
             "Copy of student ID with this semester's registration stamp, or proof of enrollment")]
    ids = c.get("identities_any") or []
    if any(i in ids for i in ("低收入戶", "中低收入戶")):
        docs.append(("區公所核發的低收入戶或中低收入戶證明",
                     "Low-income or middle-low-income household certificate issued by the district office"))
    if "原住民" in ids:
        docs.append(("身分證正反面影本", "Copy of national ID (front and back)"))
    if c.get("regions"):
        docs.append(("戶口名簿或戶籍謄本（證明設籍年限）",
                     "Household registration booklet or transcript (to prove length of residence)"))
    if "成績" in "".join(c.get("manual_review") or []):
        docs.append(("前一學期（學年）成績證明", "Transcript for the previous semester or academic year"))
    return docs


def collect_docs(items, lang):
    """回傳 (公告列明的文件 {項目名稱: [文件]}, 常見文件 [文字])。"""
    i = 0 if lang == "zh" else 1
    listed, common, seen = {}, [], set()
    for r in items:
        docs = r.get("documents_en") if (lang == "en" and r.get("documents_en")) else r.get("documents")
        if docs:
            listed[name_of(r, lang)] = list(docs)
        for d in common_docs(r):
            if d[i] not in seen:
                seen.add(d[i])
                common.append(d[i])
    return listed, common


# ---------- 模板（AI 沒開或失敗時使用） ----------
TXT = {
    "zh": {
        "h_docs": "申請文件清單",
        "listed": "**公告列明的文件**",
        "common": "**常見文件（依條件推估，請以原公告為準）**",
        "no_docs": "目前沒有可整理的項目。",
        "h_est": "預估金額",
        "open": "目前可申請",
        "next": "下一輪受理時",
        "single": "只申請到金額最高的一項約",
        "combined": "可兼領的全部都申請到，上限約",
        "none": "沒有金額已公布的項目可估算。",
        "unknown": "另有 {n} 項金額未公布，沒有計入。",
        "combo": "建議組合（互斥項目只取金額最高的一項）",
        "caveat": "名額有限、需審查，不保證獲得；許多政府獎學金不可重複請領，實際金額通常低於上限。",
        "h_tips": "小建議與鼓勵",
        "h_next": "下一輪可能的受理時間",
        "next_note": "以下依往年公告推估，不是官方公告，請以原公告為準。",
        "tip_open": "先處理截止日最近的項目，並確認「可能符合」的條件。",
        "tip_closed": "已截止的項目現在就可以先備齊證明文件，下次受理時就能立刻送件。",
        "tip_abroad": "請聯絡你所在國家的臺灣駐外館處確認今年的簡章與日期；我查到的簡章都是由駐外館處發布的。",
        "tip_none": "目前沒有找到符合的項目，可以換個條件再試，或補充資料庫。",
        "cheer": "你已經踏出最難的第一步：主動找出自己有哪些資源。一步一步準備，你值得被好好支持。",
    },
    "en": {
        "h_docs": "Documents checklist",
        "listed": "**Documents named in the announcement**",
        "common": "**Commonly required documents (inferred from the conditions; check the original announcement)**",
        "no_docs": "No programs to prepare for right now.",
        "h_est": "Estimated amount",
        "open": "Open now",
        "next": "Next round",
        "single": "If you win only the single largest one, about",
        "combined": "if you win every combinable one, up to about",
        "none": "No programs with a published amount to estimate.",
        "unknown": "{n} more program(s) have no published amount and are not counted.",
        "combo": "Suggested combination (for mutually exclusive programs only the largest is kept)",
        "caveat": "Places are limited and subject to review, so nothing is guaranteed. Many government scholarships cannot be combined, so actual totals are usually below the upper bound.",
        "h_tips": "Tips and encouragement",
        "h_next": "When the next round may open",
        "next_note": "Inferred from past rounds, not official; always check the original announcement.",
        "tip_open": "Start with the program whose deadline is closest, and confirm the conditions marked “possibly eligible”.",
        "tip_closed": "For closed programs, you can gather your documents now so you can apply the moment the next round opens.",
        "tip_abroad": "Contact the Taiwan representative office in your country to confirm this year's brochure and dates; the brochures I found were all issued by such offices.",
        "tip_none": "No matches were found. Try different answers, or help us expand the database.",
        "cheer": "You have already taken the hardest step: looking for the support that exists for you. Prepare one step at a time. You deserve the help.",
    },
}


def _est_lines(est, lang, label):
    x = TXT[lang]
    if not est["per"]:
        return [f"- {label}：{x['none']}" if lang == "zh" else f"- {label}: {x['none']}"]
    sep = "：" if lang == "zh" else ": "
    lines = [f"- **{label}**{sep}{x['single']} {money(est['single_best'])}；{x['combined']} {money(est['combined_upper'])}"
             if lang == "zh" else
             f"- **{label}**{sep}{x['single']} {money(est['single_best'])}; {x['combined']} {money(est['combined_upper'])}"]
    if len(est.get("picks", [])) > 1:
        lines.append(f"  - {x['combo']}: " + ("、" if lang == "zh" else ", ").join(name_of(r, lang) for r, _ in est["picks"]))
    for r, (lo, hi) in est["per"]:
        rng = money(lo) if lo == hi else f"{money(lo)} – {money(hi)}"
        note = pick(r, "est_note", lang)
        lines.append(f"  - {name_of(r, lang)}: {rng}" + (f"（{note}）" if note and lang == "zh" else f" ({note})" if note else ""))
    if est["unknown"]:
        lines.append("  - " + x["unknown"].format(n=est["unknown"]))
    return lines


def window_text(r, lang):
    """下一輪可能的受理時間：優先用程式依日期推估的結果，其次是「規律」，最後是最近一次的過往時間。"""
    nt = S.next_text(r.get("status_info") or {"next_est": None, "state": "x"}, lang) if r.get("status_info") else None
    if nt:
        return nt.replace("📅 ", "")
    p = pick(r, "pattern", lang)
    if p:
        return p
    hist = r.get("history") or []
    if hist:
        h = hist[-1]
        return f"{h['term_en'] if lang == 'en' else h['term']}: {h['period_en'] if lang == 'en' else h['period']}"
    return None


def template_plan(open_items, closed_items, profile, lang):
    x = TXT[lang]
    n = 0

    def head(key):
        nonlocal n
        n += 1
        return f"### {n}. {x[key]}"

    out = [head("h_docs")]
    if not open_items and not closed_items:
        out.append(x["no_docs"])
    for title, items in ((x["open"], open_items), (x["next"], closed_items)):
        if not items:
            continue
        listed, common = collect_docs(items, lang)
        out.append(f"**{title}**")
        if listed:
            out.append(x["listed"])
            for nm, ds in listed.items():
                out.append(f"- {nm}")
                out.extend(f"  - {d}" for d in ds)
        if common:
            out.append(x["common"])
            out.extend(f"- {d}" for d in common)
    out.append("")
    out.append(head("h_est"))
    out.extend(_est_lines(estimate(open_items, profile), lang, x["open"]))
    out.extend(_est_lines(estimate(closed_items, profile), lang, x["next"]))
    out.append("")
    out.append(x["caveat"])
    windows = [(name_of(r, lang), window_text(r, lang)) for r in closed_items]
    windows = [(nm, w) for nm, w in windows if w]
    if windows:
        out.append("")
        out.append(head("h_next"))
        out.append(x["next_note"])
        out.extend(f"- {nm}: {w}" for nm, w in windows)
    out.append("")
    out.append(head("h_tips"))
    if open_items:
        out.append("- " + x["tip_open"])
    if closed_items:
        out.append("- " + x["tip_closed"])
    if profile.get("status") == "尚未來臺":
        out.append("- " + x["tip_abroad"])
    if not open_items and not closed_items:
        out.append("- " + x["tip_none"])
    out.append("")
    out.append(x["cheer"])
    return "\n".join(out)


# ---------- AI ----------
def build_prompt(open_items, closed_items, profile, lang):
    def pack(items):
        listed, common = collect_docs(items, lang)
        est = estimate(items, profile)
        return {
            "programs": [{
                "name": name_of(r, lang),
                "status": r["status"],
                "date_status": S.status_text(r["status_info"], lang) if r.get("status_info") else None,
                "amount_text": pick(r, "amount", lang),
                "estimate_per_year_NTD": est_range(r, profile),
                "things_to_verify": reasons_text(r, lang),
                "usual_window_inferred_from_past_rounds": window_text(r, lang),
                "how_to_apply": pick(r, "apply_via", lang) or None,
            } for r in items],
            "documents_named_in_announcements": listed,
            "commonly_required_documents": common,
            "computed_single_best_NTD": est["single_best"],
            "computed_combined_upper_NTD": est["combined_upper"],
            "programs_without_published_amount": est["unknown"],
        }
    data = {"open_now": pack(open_items), "closed_prepare_for_next_round": pack(closed_items),
            "student_is_abroad": profile.get("status") == "尚未來臺"}
    language = "English" if lang == "en" else "Traditional Chinese (繁體中文)"
    return (
        f"You are a warm, honest scholarship advisor for university students. Write in {language}.\n"
        "Use ONLY the JSON data below. Never add programs, amounts, dates, conditions or documents that are not in it.\n"
        "Use the computed NTD figures exactly as given; do not do your own arithmetic.\n"
        "Write short sections with these headings:\n"
        "Number the sections 1, 2, 3, 4 in order.\n"
        "### Documents checklist: merge duplicates into one checklist. Say which documents are named in announcements and which are only commonly required.\n"
        "### Estimated amount: give the single-best and combined-upper figures for open programs, and separately for the next round if any. "
        "Mention that places are limited, results are not guaranteed, and many government scholarships cannot be combined.\n"
        "### When the next round may open: ONLY for closed programs, list usual_window_inferred_from_past_rounds and say it is inferred from past rounds, not official. Skip this section if none.\n"
        "### Tips and encouragement: at most 3 short tips (check anything in things_to_verify; closed programs = prepare now for the next round; "
        "if student_is_abroad, contact the nearest Taiwan representative office), then 1-2 warm, sincere encouraging sentences.\n"
        "Programs marked closed must never be suggested for immediate application.\n\n"
        + json.dumps(data, ensure_ascii=False, indent=2)
    )


def llm_plan(open_items, closed_items, profile, lang, model="qwen2.5:7b", timeout=90):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": build_prompt(open_items, closed_items, profile, lang)}],
        "stream": False,
        "options": {"temperature": 0.3},
    }).encode("utf-8")
    req = urllib.request.Request(OLLAMA_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            text = json.loads(resp.read())["message"]["content"].strip()
        return text or None
    except Exception:
        return None


def make_plan(result, profile, lang, use_llm=False, model="qwen2.5:7b"):
    """回傳 (文字, 來源, 預估金額)。來源為 'llm' 或 'template'。"""
    open_items, closed_items = split_items(result)
    est_open, est_next = estimate(open_items, profile), estimate(closed_items, profile)
    if use_llm and (open_items or closed_items):
        text = llm_plan(open_items, closed_items, profile, lang, model=model)
        if text:
            return text, "llm", est_open, est_next
    return template_plan(open_items, closed_items, profile, lang), "template", est_open, est_next
