"""福利懸崖：家庭所得只要稍微超過門檻，整筆補助就消失。
程式逐一計算「家庭年所得從 0 到 300 萬」每個點能領到多少、找出斷崖，並模擬「逐步退場」的改革。
AI 只負責用白話說明這些計算結果。"""
import json

import assistant as A
import status as S
from advisor import est_range, name_of
from matcher import match_all

INCOME_FREE = "不確定／不想填"


def income_limit_wan(r, household):
    """這個項目的家庭年所得上限（萬元）。每人每月所得門檻會依家庭人數換算成全家年所得。"""
    c, lims = r["conditions"], []
    if c.get("max_income_wan") is not None:
        lims.append(float(c["max_income_wan"]))
    if c.get("max_per_capita_monthly") is not None:
        lims.append(c["max_per_capita_monthly"] * 12 * household / 10000.0)
    return min(lims) if lims else None


def candidates(annotated, profile, household, include_closed=True):
    """其他條件都通過、只有所得還沒判斷的項目。回傳 (有金額的列, 有所得上限但金額沒公布的項目)。"""
    res = match_all(annotated, dict(profile, income=INCOME_FREE))
    items = res["符合"] + res["可能符合"]
    if not include_closed:
        items = [r for r in items if r["status_info"]["state"] not in S.CLOSED_STATES]
    rows, no_amount = [], []
    for r in items:
        lim, rng = income_limit_wan(r, household), est_range(r, profile)
        if rng is None:
            if lim is not None:
                no_amount.append({"r": r, "limit": lim})
            continue
        rows.append({"r": r, "limit": lim, "lo": rng[0], "hi": rng[1], "group": r.get("exclusive_group") or r["id"]})
    return rows, no_amount


def factor(limit, income, width):
    """沒有上限或未超過上限＝全額；width>0 時，超過上限後在 width 萬元內線性退場；否則整筆消失。"""
    if limit is None or income <= limit:
        return 1.0
    if width > 0 and income < limit + width:
        return (limit + width - income) / width
    return 0.0


def totals(rows, income, width=0):
    hi, lo, best = {}, {}, 0.0
    for x in rows:
        f = factor(x["limit"], income, width)
        hi[x["group"]] = max(hi.get(x["group"], 0.0), x["hi"] * f)
        lo[x["group"]] = max(lo.get(x["group"], 0.0), x["lo"] * f)
        best = max(best, x["hi"] * f)
    return {"combined_hi": sum(hi.values()), "combined_lo": sum(lo.values()), "single": best}


def curve(rows, width=0, top=300, step=1):
    return [dict(income=i, **totals(rows, i, width)) for i in range(0, top + 1, step)]


def cliffs(rows):
    """所得剛超過門檻時，會一次少領多少。rate = 家庭年所得多 NT$10,000 時少領的金額（隱含邊際稅率，以倍數表示）。"""
    out = []
    for L in sorted({x["limit"] for x in rows if x["limit"] is not None}):
        a, b = totals(rows, L, 0), totals(rows, L + 0.001, 0)
        drop = a["combined_hi"] - b["combined_hi"]
        if drop > 0:
            out.append({"threshold": round(L, 2), "drop": drop, "rate": drop / 10000.0,
                        "programs": [x["r"] for x in rows if x["limit"] is not None and abs(x["limit"] - L) < 1e-9]})
    return out


def max_step_loss(points):
    """曲線上，家庭年所得每多 1 萬元，最多一次少領多少。"""
    return max((points[i - 1]["combined_hi"] - points[i]["combined_hi"] for i in range(1, len(points))), default=0.0)


def position(rows, income, width=0):
    """你在這個所得時：還領得到哪些、下一個懸崖在哪。"""
    keep = [x for x in rows if factor(x["limit"], income, width) > 0]
    ahead = [c for c in cliffs(rows) if c["threshold"] > income]
    return {"keep": keep, "total": totals(rows, income, width), "next": ahead[0] if ahead else None}


# ---------- 說明 ----------
def template_text(cl, lang, household, reform_width=0, cur_max=0.0, ref_max=0.0):
    zh = lang == "zh"
    if not cl:
        return "你這組條件下，沒有找到「金額已公布、又有所得上限」的項目，所以沒有懸崖。" if zh else "Under these conditions I found no program with both a published amount and an income ceiling, so there is no cliff."
    lines = ["**哪些地方會突然少拿錢？**" if zh else "**Where do you suddenly lose money?**"]
    for c in cl:
        names = "、".join(name_of(r, lang) for r in c["programs"]) if zh else ", ".join(name_of(r, lang) for r in c["programs"])
        lines.append((f"- 家庭年所得**超過 {c['threshold']:g} 萬**時，一次少拿 **NT$ {c['drop']:,.0f}**。換句話說，多賺 1 萬元，反而少拿約 {c['drop']:,.0f} 元（等於被扣了 {c['rate'] * 100:,.0f}% 的稅）。會消失的補助：{names}" if zh else
                      f"- Once household income is **above NT${c['threshold']:g}0,000**, you lose **NT$ {c['drop']:,.0f}** at once. In other words, earning NT$10,000 more costs you about NT$ {c['drop']:,.0f} (like a {c['rate'] * 100:,.0f}% tax). Aid that disappears: {names}"))
    if reform_width > 0:
        lines.append("")
        lines.append((f"**如果改成「慢慢減少」（{reform_width:g} 萬內逐步遞減）**：多賺 1 萬元最多少拿的錢，從 NT$ {cur_max:,.0f} 降到 NT$ {ref_max:,.0f}，就不會有「差一點點就全沒了」的情況。" if zh else
                      f"**If the aid faded out gradually (over NT${reform_width:g}0,000)**: the most you could lose by earning NT$10,000 more falls from NT$ {cur_max:,.0f} to NT$ {ref_max:,.0f}, so there is no 'just over the line and everything is gone'."))
    return "\n".join(lines)


def explain_prompt(cl, rows, no_amount, width, cur_max, ref_max, household, lang):
    language = "English" if lang == "en" else "Traditional Chinese (繁體中文)"
    data = {
        "household_size": household,
        "cliffs": [{"income_threshold_wan": c["threshold"], "loss_NTD": round(c["drop"]), "loss_per_extra_10000_NTD": round(c["drop"]),
                    "implicit_marginal_tax_rate_percent": round(c["rate"] * 100), "programs": [name_of(r, lang) for r in c["programs"]]} for c in cl],
        "programs_without_published_amount_not_counted": [name_of(x["r"], lang) for x in no_amount],
        "phase_out_reform": {"width_wan": width, "largest_single_step_loss_now_NTD": round(cur_max), "largest_single_step_loss_after_reform_NTD": round(ref_max)} if width > 0 else None,
    }
    blob = json.dumps(data, ensure_ascii=False, indent=1)
    return (f"You are a public-economics tutor. Write in {language}, at most 200 words.\n"
            "Use ONLY the JSON below. Do not invent numbers or programs; do not do your own arithmetic. "
            "Explain in plain words what a welfare cliff is, where this student's cliffs are, why a hard cutoff can create a very high implicit marginal tax rate, "
            "and (if a reform is given) how a phase-out changes it. Mention that programs without published amounts are not counted. "
            "Do not recommend that anyone hide or reduce income.\n\nDATA:\n" + blob), blob


def explain(cl, rows, no_amount, width, cur_max, ref_max, household, lang, model="gpt-4o-mini"):
    prompt, blob = explain_prompt(cl, rows, no_amount, width, cur_max, ref_max, household, lang)
    raw = A.ollama_chat([{"role": "user", "content": prompt}], model=model, timeout=120)
    if raw is None:
        return None, []
    return raw, A.unsupported(raw, blob)
