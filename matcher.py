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


def check_manual(cond, profile):
    notes = cond.get("manual_review")
    if not notes:
        return True, None
    notes_en = cond.get("manual_review_en") or notes
    return None, R("；".join(notes), "; ".join(notes_en), kind="manual")


CHECKS = [
    check_nationality, check_school, check_dept, check_status, check_level, check_income, check_region,
    check_identity, check_major, check_grade, check_manual,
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
        return {"status": "可能符合", "reasons": unsure}
    return {"status": "符合", "reasons": []}


def match_all(resources, profile):
    out = {"符合": [], "可能符合": [], "不符合": []}
    for r in resources:
        res = match_one(r, profile)
        out[res["status"]].append({**r, **res})
    return out
