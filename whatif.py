"""「我差哪一項才符合？」與「如果情況不同會怎樣？」
程式用同一個比對引擎，逐一改變一個條件，算出會多出幾項、預估多多少；AI 只負責用白話說明。"""
import json

import assistant as A
import status as S
from advisor import estimate, name_of, reasons_text
from i18n import label
from matcher import INCOME_BRACKETS, match_all

HINT = {
    "identity": ("若你確實具備這個身分，可向區公所等單位申請證明；不符合就不要為了申請而勉強。", "If you truly hold this status, you can ask the district office for the certificate; do not stretch the facts to qualify."),
    "grade": ("年級到了才能申請。", "You can apply once you reach that year."),
    "village": ("取決於你的戶籍所在的里。", "Depends on which village your household is registered in."),
    "gpa": ("取決於成績；請以學校成績單的數字為準。", "Depends on your grades; use the numbers on your transcript."),
    "income": ("取決於家庭所得，通常無法調整。", "Depends on household income; usually not something you can change."),
    "region": ("取決於戶籍所在地。", "Depends on where your household is registered."),
    "nationality": ("取決於國籍或身分別。", "Depends on nationality or student category."),
    "status": ("取決於你目前是否已在臺就學。", "Depends on whether you are already studying in Taiwan."),
    "level": ("取決於學制。", "Depends on your study level."),
    "school": ("限特定學校的學生。", "Open only to students of a specific school."),
    "dept": ("限特定學院或系所。", "Open only to specific colleges or departments."),
    "major": ("限特定科系類別。", "Open only to specific fields of study."),
}
FIXABLE = {"identity", "grade"}
YEAR_ORDER = ["大一", "大二", "大三", "大四以上"]
IDENTITIES = ["原住民", "身心障礙", "低收入戶", "中低收入戶", "特殊境遇家庭", "新住民子女"]
REGIONS = [r for r in A.REGIONS if r != "其他"]


def _grade_reachable(r, profile):
    """要求的年級裡，有沒有比你現在更晚的（也就是等到了就能申請）。"""
    cur = profile.get("year")
    if cur not in YEAR_ORDER:
        return False
    return any(g in YEAR_ORDER and YEAR_ORDER.index(g) > YEAR_ORDER.index(cur) for g in r["conditions"].get("grades") or [])


def near_misses(not_items, profile):
    """只差一項條件的項目。可補救的（身分、還沒到的年級）排前面，其次是目前還在受理的。"""
    out = []
    for r in not_items:
        fails = [x for x in r["reasons"] if x.get("kind") != "manual"]
        if len(fails) == 1:
            kind = fails[0].get("kind") or "other"
            fixable = kind == "identity" or (kind == "grade" and _grade_reachable(r, profile))
            out.append({"r": r, "reason": fails[0], "kind": kind, "fixable": fixable})
    out.sort(key=lambda x: (not x["fixable"], S.ORDER[x["r"]["status_info"]["state"]]))
    return out


def _score(annotated, profile):
    res = match_all(annotated, profile)
    items = [r for r in res["符合"] + res["可能符合"] if r["status_info"]["state"] not in S.CLOSED_STATES]
    return len(items), estimate(items, profile)["combined_upper"]


def whatif_moves(annotated, profile, lang, top=8, per_kind=3):
    """每次只改一個條件，看會多出幾項目前受理中的項目、預估上限多多少。"""
    base_n, base_hi = _score(annotated, profile)
    variants = []
    for ident in IDENTITIES:
        if ident not in profile["identities"]:
            variants.append(("identity", (f"若具備身分：{label('identity', ident, 'zh')}", f"If you held the status: {label('identity', ident, 'en')}"),
                             dict(profile, identities=profile["identities"] + [ident])))
    names = [k for k in INCOME_BRACKETS if k != "不確定／不想填"]
    if profile["income"] in names:
        for k in names[:names.index(profile["income"])]:
            variants.append(("income", (f"若家庭年收入在「{label('income', k, 'zh')}」", f"If household income were “{label('income', k, 'en')}”"), dict(profile, income=k)))
    if profile["level"] == "大學" and profile["year"] in YEAR_ORDER:
        for y in YEAR_ORDER[YEAR_ORDER.index(profile["year"]) + 1:]:
            variants.append(("grade", (f"若升上{label('year', y, 'zh')}", f"If you reach {label('year', y, 'en')}"), dict(profile, year=y)))
    for rg in REGIONS:
        if rg != profile["region"]:
            variants.append(("region", (f"若戶籍在{rg}", f"If registered in {label('region', rg, 'en')}"), dict(profile, region=rg)))
    moves = []
    for kind, (zh, en), p in variants:
        n, hi = _score(annotated, p)
        if n > base_n or hi > base_hi:
            moves.append({"kind": kind, "label": zh if lang == "zh" else en, "delta_n": n - base_n, "delta_hi": hi - base_hi, "new_n": n, "new_hi": hi})
    moves.sort(key=lambda m: (-m["delta_hi"], -m["delta_n"]))
    out, cnt = [], {}
    for m in moves:
        if cnt.get(m["kind"], 0) < per_kind:
            out.append(m)
            cnt[m["kind"]] = cnt.get(m["kind"], 0) + 1
    return {"base_n": base_n, "base_hi": base_hi, "moves": out[:top]}


def near_miss_lines(nm, lang, limit=8):
    zh = lang == "zh"
    lines = []
    for x in nm[:limit]:
        if x["kind"] == "grade" and not x["fixable"]:
            hint = "這個項目限特定年級，你已經超過或不在該年級。" if zh else "This program is limited to certain years, and you are past or outside them."
        else:
            hint = HINT.get(x["kind"], ("", ""))[0 if zh else 1]
        lines.append(f"- **{name_of(x['r'], lang)}**　{S.status_text(x['r']['status_info'], lang)}  \n  {'差一項' if zh else 'One condition short'}：{x['reason'][lang]}  \n  {hint}")
    return lines


def move_lines(info, lang):
    zh = lang == "zh"
    rows = []
    for m in info["moves"]:
        parts = []
        if m["delta_n"] > 0:
            parts.append(f"多 {m['delta_n']} 項" if zh else f"{m['delta_n']} more program(s)")
        if m["delta_hi"] > 0:
            parts.append(f"預估上限 +NT$ {m['delta_hi']:,}" if zh else f"estimated upper bound +NT$ {m['delta_hi']:,}")
        tag = "" if m["kind"] in FIXABLE else (" （僅供了解，通常無法改變）" if zh else " (for understanding only; usually not changeable)")
        rows.append(f"- {m['label']}：" + ("、" if zh else ", ").join(parts) + tag)
    return rows


def explain_prompt(nm, info, lang):
    language = "English" if lang == "en" else "Traditional Chinese (繁體中文)"
    data = {
        "one_condition_short": [{"program": name_of(x["r"], lang), "date_status": S.status_text(x["r"]["status_info"], lang),
                                 "missing": x["reason"][lang], "can_be_fixed": x["fixable"]} for x in nm[:8]],
        "what_if": info["moves"], "currently_open_matches": info["base_n"], "estimated_upper_bound_NTD": info["base_hi"],
    }
    blob = json.dumps(data, ensure_ascii=False, indent=1)
    return (f"You are a warm, honest scholarship advisor. Write in {language}, at most 160 words.\n"
            "Use ONLY the JSON below. Do not invent programs, amounts or dates; do not do your own arithmetic. "
            "Explain in plain words which programs the student is closest to qualifying for and what would change that. "
            "Only suggest applying for a certificate (e.g. low-income) if the student truly holds that status; never suggest misrepresenting facts. "
            "Finish with one sincere encouraging sentence.\n\nDATA:\n" + blob), blob


def explain(nm, info, lang, model="gpt-4o-mini"):
    prompt, blob = explain_prompt(nm, info, lang)
    raw = A.ollama_chat([{"role": "user", "content": prompt}], model=model, timeout=120)
    if raw is None:
        return None, []
    return raw, A.unsupported(raw, blob)
