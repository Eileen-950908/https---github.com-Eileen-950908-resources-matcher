"""資格比對：純規則，不用 LLM 判斷。
每個條件回傳 (結果, 原因)。結果為 True（符合）、False（不符合）、None（無法確定）。
原因是 {"zh": ..., "en": ...}，介面再依語言挑選。
"""
from i18n import join_labels

INCOME_BRACKETS = {
    "50 萬以下": (0, 50),
    "50–100 萬": (50, 100),
    "100–150 萬": (100, 150),
    "150–200 萬": (150, 200),
    "200 萬以上": (200, 9999),
    "不確定／不想填": None,
}


def R(zh, en, kind=None):
    return {"zh": zh, "en": en, "kind": kind}


def check_nationality(cond, profile):
    explicit = "nationalities" in cond
    allowed = cond.get("nationalities", ["本國籍"])
    if profile.get("nationality", "本國籍") in allowed:
        return True, None
    if explicit:
        return False, R("此項目僅適用：" + join_labels("nationality", allowed, "zh"),
                        "Only open to: " + join_labels("nationality", allowed, "en"), kind="nationality")
    return False, R("資料庫預設此項目僅適用本國籍（來源未說明外籍生、僑生、港澳生是否適用）",
                    "Assumed to be for Taiwanese nationals only (the source does not say whether other students may apply)", kind="nationality")


def check_school(cond, profile):
    if not cond.get("ntu_only"):
        return True, None
    ok = profile.get("school") == "臺大"
    return ok, None if ok else R("限臺大學生（請在「科系」欄選擇你的系所）",
                                 "NTU students only (choose your department in the department field)", kind="school")


def check_dept(cond, profile):
    colleges, depts = cond.get("colleges"), cond.get("departments")
    if not colleges and not depts:
        return True, None
    if profile.get("school") != "臺大":
        return False, R("限臺大特定學院或系所的學生", "Only for students of specific NTU colleges or departments", kind="dept")
    if colleges and profile.get("college") not in colleges:
        return False, R("限學院：" + "、".join(colleges), "Only for colleges: " + ", ".join(colleges), kind="dept")
    if depts and profile.get("dept") not in depts:
        return False, R("限系所：" + "、".join(depts), "Only for departments: " + ", ".join(depts), kind="dept")
    return True, None


def check_status(cond, profile):
    need = cond.get("status")
    if not need:
        return True, None
    ok = profile.get("status", "已在臺就學") in need
    return ok, None if ok else R("目前狀態需為：" + join_labels("status", need, "zh"),
                                 "Your status must be: " + join_labels("status", need, "en"), kind="status")


def check_level(cond, profile):
    levels = cond.get("levels")
    if not levels:
        return True, None
    ok = profile["level"] in levels
    return ok, None if ok else R("學制需為：" + join_labels("level", levels, "zh"),
                                 "Study level must be: " + join_labels("level", levels, "en"), kind="level")


def check_income(cond, profile):
    limit = cond.get("max_income_wan")
    if limit is None:
        return True, None
    bracket = INCOME_BRACKETS.get(profile["income"])
    usd = f"NT${limit * 10000:,}"
    if bracket is None:
        return None, R(f"需確認家庭年收入是否在 {limit} 萬以下", f"Please confirm household income is under {usd}", kind="income")
    lo, hi = bracket
    if hi <= limit:
        return True, None
    if lo >= limit:
        return False, R(f"家庭年收入需在 {limit} 萬以下", f"Household income must be under {usd}", kind="income")
    return None, R(f"你的收入區間跨過上限 {limit} 萬，需確認實際金額",
                   f"Your income range straddles the {usd} limit; please confirm the exact figure", kind="income")


def check_region(cond, profile):
    regions = cond.get("regions")
    if not regions:
        return True, None
    ok = profile["region"] in regions
    return ok, None if ok else R("戶籍地需為：" + join_labels("region", regions, "zh"),
                                 "Registered residence must be in: " + join_labels("region", regions, "en"), kind="region")


def check_identity(cond, profile):
    need = cond.get("identities_any")
    if not need:
        return True, None
    ok = any(i in profile["identities"] for i in need)
    return ok, None if ok else R("需具備身分之一：" + join_labels("identity", need, "zh"),
                                 "You need one of these categories: " + join_labels("identity", need, "en"), kind="identity")


def check_major(cond, profile):
    majors = cond.get("majors")
    if not majors:
        return True, None
    ok = profile["major"] in majors
    return ok, None if ok else R("科系類別需為：" + join_labels("major", majors, "zh"),
                                 "Field of study must be: " + join_labels("major", majors, "en"), kind="major")


def check_grade(cond, profile):
    grades = cond.get("grades")
    if not grades:
        return True, None
    ok = profile.get("year") in grades
    shown = [g for g in grades if g != "不適用"] or grades
    return ok, None if ok else R("年級需為：" + join_labels("year", shown, "zh"),
                                 "Year of study must be: " + join_labels("year", shown, "en"), kind="grade")


# 成績區間選項（百分制下限, 上限）— 給不想填精確分數的人；等第與 GPA 對照同下方臺大表
SCORE_BANDS = [(90, 100), (85, 89), (80, 84), (77, 79), (73, 76), (70, 72), (67, 69), (63, 66), (60, 62), (0, 59)]


def band_label(b, lang="zh"):
    lo, hi = b
    g = pct_to_gpa(lo)
    return f"{lo}–{hi}（GPA {g:g}）" if lang == "zh" else f"{lo}–{hi} (GPA {g:g})"


# 臺大成績對照（教務處 Academic Grading Guide）：(百分制下限, GPA)
NTU_BANDS = [(0, 0.0), (60, 1.7), (63, 2.0), (67, 2.3), (70, 2.7), (73, 3.0), (77, 3.3), (80, 3.7), (85, 4.0), (90, 4.3)]


def pct_to_gpa(p):
    """百分制 → 臺大 GPA：直接查等第（A+ 90–100 … C- 60–62，59 以下為 F）。"""
    g = 0.0
    for lo, v in NTU_BANDS:
        if p >= lo:
            g = v
    return g


def gpa_to_pct(g):
    """臺大 GPA → 百分制：在各等第下限之間線性內插。GPA 是各科等第加權平均，所以只是估計。"""
    if g <= 0:
        return 0.0
    pts = NTU_BANDS[1:]
    if g <= pts[0][1]:
        return float(pts[0][0])
    for (p0, g0), (p1, g1) in zip(pts, pts[1:]):
        if g <= g1:
            return p0 + (g - g0) / (g1 - g0) * (p1 - p0)
    return 100.0


def check_gpa(cond, profile):
    """學業門檻：只比對使用者有填的數字；沒填就不影響結果（原公告的成績條件仍會列在「需要自己確認」）。
    只填另一種成績時，用臺大對照表換算成估計值：換算後達標算符合；換算後沒達標只算「可能符合」，
    因為 GPA 與百分制平均不是一對一，不能只靠換算就判定不符合。"""
    min_score, min_gpa = cond.get("min_score"), cond.get("min_gpa")
    if min_score is None and min_gpa is None:
        return True, None
    score, gpa = profile.get("avg_score"), profile.get("gpa")
    strict = cond.get("score_strict", True)
    rng = profile.get("score_range")
    if rng and score is None and gpa is None:
        lo, hi = rng
        if min_score is not None:
            need, a, b = min_score, lo, hi
        else:
            need, a, b = min_gpa, pct_to_gpa(lo), pct_to_gpa(hi)
        if a >= need:
            return True, None
        txt = f"{lo}–{hi}"
        if b < need:
            return (False if strict else None), R(f"成績需 {need:g} 以上（你選的區間是 {txt}）", f"Needs {need:g}+ (your range is {txt})", kind="gpa")
        return None, R(f"成績門檻 {need:g}，你選的區間 {txt} 跨過門檻，要看精確成績", f"The threshold is {need:g} and your range {txt} straddles it; check your exact grade", kind="gpa")
    if min_score is not None:
        if score is not None:
            if score >= min_score:
                return True, None
            return (False if strict else None), R(f"平均成績需 {min_score} 分以上（你填 {score:g}）", f"Average must be {min_score}+ (you entered {score:g})", kind="gpa")
        if gpa is None:
            return True, None
        est = gpa_to_pct(gpa)
        if est >= min_score:
            return True, None
        return None, R(f"需要平均成績 {min_score} 分以上；你的 GPA {gpa:g} 換算後約 {est:.0f} 分（估計），請對照成績單",
                       f"Needs an average of {min_score}+; your GPA of {gpa:g} converts to roughly {est:.0f} (an estimate), so check your transcript", kind="gpa")
    if gpa is not None:
        if gpa >= min_gpa:
            return True, None
        return (False if strict else None), R(f"GPA 需 {min_gpa} 以上（你填 {gpa:g}）", f"GPA must be {min_gpa}+ (you entered {gpa:g})", kind="gpa")
    if score is None:
        return True, None
    est = pct_to_gpa(score)
    if est >= min_gpa:
        return True, None
    return None, R(f"需要 GPA {min_gpa} 以上；你的平均 {score:g} 分換算後約 {est:g}（估計），請對照成績單",
                   f"Needs a GPA of {min_gpa}+; your average of {score:g} converts to roughly {est:g} (an estimate), so check your transcript", kind="gpa")


def _months_text(n, lang):
    if n % 12 == 0:
        y = n // 12
        return (f"{y} 年", f"{y} year" + ("s" if y > 1 else ""))[lang == "en"]
    return (f"{n} 個月", f"{n} months")[lang == "en"]


def check_village(cond, profile):
    """里級獎學金：要設籍在該里（通常要滿一段時間）。profile["village"] 是 None（沒問或不確定），
    或 {"city","district","name","months"}；months 是已設籍的月數下限（0、6、12）或 None（不確定）。"""
    need = cond.get("village")
    if not need:
        return True, None
    where = f"{need['district']}{need['name']}"
    need_m = need.get("min_months", 12)
    v = profile.get("village")
    if not v or not v.get("name"):
        return None, R(f"需要確認你的戶籍是否在{where}", f"Check whether your household registration is in {where}", kind="village")
    if (v.get("city"), v.get("district"), v.get("name")) != (need["city"], need["district"], need["name"]):
        return False, R(f"限設籍在{where}的學生（你選的是{v.get('district') or ''}{v['name']}）", f"Only for students registered in {where} (you chose {v.get('district') or ''}{v['name']})", kind="village")
    months = v.get("months")
    if months is None:
        return None, R(f"需確認在{where}是否設籍滿 {_months_text(need_m, 0)}", f"Check whether you have been registered in {where} for {_months_text(need_m, 1)}", kind="village")
    if months < need_m:
        return False, R(f"需在{where}設籍滿 {_months_text(need_m, 0)}", f"Needs {_months_text(need_m, 1)} of registration in {where}", kind="village")
    return True, None


def check_manual(cond, profile):
    notes = cond.get("manual_review")
    if not notes:
        return True, None
    notes_en = cond.get("manual_review_en") or notes
    return None, R("；".join(notes), "; ".join(notes_en), kind="manual")


CHECKS = [
    check_nationality, check_school, check_dept, check_status, check_level, check_income, check_region,
    check_identity, check_major, check_grade, check_gpa, check_village, check_manual,
]


def match_one(resource, profile):
    cond = resource["conditions"]
    failed, unsure = [], []
    for fn in CHECKS:
        result, reason = fn(cond, profile)
        if result is False:
            failed.append(reason)
        elif result is None:
            unsure.append(reason)
    if failed:
        return {"status": "不符合", "reasons": failed}
    if unsure:
        # basic_ok：能自動檢查的條件都過了，只剩公告細節（成績、文件、短文等）要自己確認
        basic_ok = all((u or {}).get("kind") == "manual" for u in unsure)
        return {"status": "可能符合", "reasons": unsure, "basic_ok": basic_ok}
    return {"status": "符合", "reasons": []}


def match_all(resources, profile):
    out = {"符合": [], "可能符合": [], "不符合": []}
    for r in resources:
        res = match_one(r, profile)
        out[res["status"]].append({**r, **res})
    return out
