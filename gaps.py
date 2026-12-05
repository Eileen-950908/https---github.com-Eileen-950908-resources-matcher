"""排除與縫隙分析：哪些人最容易被擋在門外？
(1) 排除類型：把每個項目的限制條件分類，統計哪幾種限制最常見（規則式 vs AI，可抽樣人工核對）。
(2) 覆蓋缺口：用上千種「典型學生」逐一比對，看哪些族群、哪些縣市能申請的項目特別少。
AI 只負責分類與敘述；統計數字全部由程式計算。"""
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

import assistant as A
import status as S
from advisor import estimate
from matcher import match_all

TAGS = {
    "residency": ("設籍或地域限制", "Residency requirement"),
    "certificate": ("需身分證明（低收、原住民、身障等）", "Needs a status certificate (low-income, Indigenous, disability...)"),
    "level": ("學制限制", "Study-level restriction"),
    "enrollment": ("排除延修、在職、進修或空大學生", "Excludes extended-study, in-service, continuing-ed or Open University students"),
    "grades": ("成績或名次門檻", "Grade or rank threshold"),
    "income": ("所得或財產門檻", "Income or asset ceiling"),
    "nationality": ("國籍或身分別限制", "Nationality or category restriction"),
    "quota": ("名額限制", "Limited quota"),
    "tasks": ("額外任務（志工、短文、作品、自傳、論文）", "Extra task (volunteering, essay, portfolio, statement, thesis)"),
    "age": ("年齡限制", "Age limit"),
    "school": ("限特定學校或系所", "Specific school or department only"),
    "stacking": ("兼領限制", "No stacking with other aid"),
}
RULES = {
    "residency": r"設籍|戶籍", "certificate": r"證明|低收|中低收|原住民|身心障礙|身障|特殊境遇|清寒",
    "level": r"不含研究所|研究所|碩士班|博士班|限大學|大學部|碩博士|碩士|博士",
    "enrollment": r"延修|延長修業|在職|進修|推廣|空中大學|夜間|學分班", "grades": r"成績|GPA|平均|名次|排名|PR|前\s*\d+\s*%|操行",
    "income": r"所得|財產|收入|萬元以下|每人每月", "nationality": r"國籍|僑生|外籍|外國|港澳|本國籍",
    "quota": r"名額|每校|一戶一名|\d+\s*名|最多錄取|至多", "tasks": r"志工|短文|自傳|作品|論文|實習|服務學習|推薦信|essay",
    "age": r"\d+\s*歲", "school": r"臺大|本校|限.{0,6}(學校|系所|學院)|校內", "stacking": r"不得兼領|擇一|不可兼領|重複|只能領|僅能領",
}


def program_text(r):
    """分類時兩種方法看到的輸入完全相同：名稱、摘要、需人工確認的條件。"""
    return "。".join([r["name"], r.get("summary", "")] + list(r["conditions"].get("manual_review") or []))


def classify_rules(r):
    t = program_text(r)
    return {k for k, pat in RULES.items() if re.search(pat, t)}


# ====================== AI 分類 ======================
def classify_prompt(text):
    keys = {k: v[1] for k, v in TAGS.items()}
    return ("You classify the eligibility restrictions of ONE Taiwanese scholarship. Return ONLY JSON: {\"tags\": [ ... ]}.\n"
            f"Allowed tags (key: meaning): {json.dumps(keys, ensure_ascii=False)}\n"
            "Rules: include a tag only if the text actually states that kind of restriction; do not guess; an empty list is fine.\n\n"
            f"Text:\n\"\"\"\n{text[:1800]}\n\"\"\"\n")


def classify_ai(text, model="gpt-4o-mini"):
    raw = A.ollama_chat([{"role": "user", "content": classify_prompt(text)}], model=model, json_mode=True, temperature=0, timeout=90)
    data = A._parse_json(raw)
    if not isinstance(data, dict) or not isinstance(data.get("tags"), list):
        return None
    return sorted({t for t in data["tags"] if t in TAGS})


def load_tags(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return {}


def run_ai_batch(resources, model, path, limit=None, progress=None):
    """只處理還沒有 AI 標籤的項目；每做完一個就存檔，所以中途停止也不會白費。回傳本次完成幾筆。"""
    store = load_tags(path)
    todo = [r for r in resources if r["id"] not in store][: limit or len(resources)]
    done = 0
    for i, r in enumerate(todo):
        tags = classify_ai(program_text(r), model)
        if tags is None:
            break
        store[r["id"]] = tags
        Path(path).write_text(json.dumps(store, ensure_ascii=False, indent=1), encoding="utf-8")
        done += 1
        if progress:
            progress((i + 1) / len(todo))
    return done


# ====================== 統計與評估 ======================
def tag_stats(tagsets):
    n = len(tagsets) or 1
    c = Counter(t for s in tagsets for t in s)
    return [{"tag": k, "count": c.get(k, 0), "share": c.get(k, 0) / n} for k in sorted(TAGS, key=lambda k: -c.get(k, 0))]


def micro_f1(pred, gold):
    """pred、gold：{id: 標籤集合}。回傳 (precision, recall, f1)。"""
    tp = fp = fn = 0
    for k in gold:
        p, g = set(pred.get(k, [])), set(gold[k])
        tp += len(p & g); fp += len(p - g); fn += len(g - p)
    pr = tp / (tp + fp) if tp + fp else 0.0
    rc = tp / (tp + fn) if tp + fn else 0.0
    return pr, rc, (2 * pr * rc / (pr + rc) if pr + rc else 0.0)


def sample_ids(ids, n, seed=7):
    ids = sorted(ids)
    random.Random(seed).shuffle(ids)
    return ids[:n]


# ====================== 覆蓋缺口：典型學生網格 ======================
REGIONS = [r for r in A.REGIONS if r != "其他"] + ["其他"]


def archetypes():
    combos = [("本國籍", "已在臺就學")] + [(n, s) for n in ("外國籍", "僑生", "港澳生") for s in ("已在臺就學",)]
    levels = [("大學", "大三"), ("碩士", "不適用"), ("博士", "不適用")]
    idents = [[], ["低收入戶"], ["原住民"], ["身心障礙"]]
    schools = [("臺大", "電機資訊學院", "電機工程學系"), ("其他", None, None)]
    for nat, st in combos:
        for lv, yr in levels:
            for ide in idents:
                for rg in (REGIONS if nat == "本國籍" else ["其他"]):
                    for sc, col, dp in schools:
                        for inc in ("50 萬以下", "100–150 萬"):
                            yield dict(nationality=nat, status=st, level=lv, year=yr, major="理工", school=sc, college=col, dept=dp,
                                       income=inc, region=rg, identities=ide)


def coverage(annotated, assume_open=False):
    """assume_open=False：資料庫預設未註明國籍的項目只適用本國籍（保守）。
    assume_open=True：這些項目視為對所有國籍開放（樂觀）。兩者之間就是外籍生與僑生缺口的可能範圍。"""
    if assume_open:
        annotated = [dict(r, conditions=dict(r["conditions"], nationalities=["本國籍", "外國籍", "僑生", "港澳生"]))
                     if "nationalities" not in r["conditions"] else r for r in annotated]
    rows = []
    for p in archetypes():
        res = match_all(annotated, p)
        items = res["符合"] + res["可能符合"]
        now = [r for r in items if r["status_info"]["state"] not in S.CLOSED_STATES]
        rows.append(dict(p, n_now=len(now), n_all=len(items), hi_now=estimate(now, p)["combined_upper"]))
    return rows


def _mean(rows, field):
    return sum(r[field] for r in rows) / len(rows) if rows else 0.0


def group_mean(rows, key_fn, field="n_now"):
    g = defaultdict(list)
    for r in rows:
        g[key_fn(r)].append(r)
    return {k: {"n": len(v), "mean": _mean(v, field), "zero": sum(1 for x in v if x["n_now"] == 0) / len(v)} for k, v in g.items()}


def baseline_student(r):
    """典型的「普通」學生：本國籍、在臺、非臺大、沒有特殊身分、50 萬以下。"""
    return r["nationality"] == "本國籍" and r["school"] == "其他" and not r["identities"] and r["income"] == "50 萬以下" and r["level"] == "大學"


def _foreign_in_taiwan(rows):
    sel = [r for r in rows if r["nationality"] != "本國籍" and r["status"] == "已在臺就學" and r["school"] == "其他" and not r["identities"] and r["income"] == "50 萬以下"]
    return _mean(sel, "n_now")


def analyze(rows, rows_opt=None, resources=None):
    n = len(rows)
    by_region = group_mean([r for r in rows if baseline_student(r)], lambda r: r["region"])
    local = sorted({g for r in (resources or []) for g in (r["conditions"].get("regions") or [])})
    with_l = [v["mean"] for k, v in by_region.items() if k in local]
    without_l = [v["mean"] for k, v in by_region.items() if k not in local and k != "其他"]
    return {
        "n": n, "zero_share": sum(1 for r in rows if r["n_now"] == 0) / n, "le2_share": sum(1 for r in rows if r["n_now"] <= 2) / n,
        "mean_now": _mean(rows, "n_now"), "mean_all": _mean(rows, "n_all"),
        "by_region": by_region, "local_regions": local,
        "mean_with_local": sum(with_l) / len(with_l) if with_l else 0.0, "mean_without_local": sum(without_l) / len(without_l) if without_l else 0.0,
        "n_regions_without_local": len(without_l),
        "by_group": group_mean([r for r in rows if r["school"] == "其他" and r["income"] == "50 萬以下" and not r["identities"]], lambda r: (r["nationality"], r["status"], r["level"])),
        "by_ident": group_mean([r for r in rows if r["nationality"] == "本國籍" and r["school"] == "其他" and r["income"] == "50 萬以下"], lambda r: tuple(r["identities"]) or ("無",)),
        "by_income": group_mean([r for r in rows if r["nationality"] == "本國籍" and r["school"] == "其他" and not r["identities"]], lambda r: r["income"]),
        "foreign_pess": _foreign_in_taiwan(rows), "foreign_opt": _foreign_in_taiwan(rows_opt) if rows_opt else None,
    }


def gini(values):
    """Gini 係數（0＝人人一樣多，越接近 1 越不平均）。全部為 0 時回傳 0。"""
    v = sorted(max(0.0, float(x)) for x in values)
    n, tot = len(v), sum(v)
    if n == 0 or tot == 0:
        return 0.0
    return sum((2 * i - n + 1) * x for i, x in enumerate(v)) / (n * tot)


def lorenz(values, points=50):
    """回傳 [(人口累計比例, 申請機會累計比例)]，由少到多排序後內插成 points+1 個點。"""
    v = sorted(max(0.0, float(x)) for x in values)
    n, tot = len(v), sum(v)
    cum = [0.0]
    for x in v:
        cum.append(cum[-1] + x)
    out = []
    for k in range(points + 1):
        pos = k / points * n
        i = int(pos)
        frac = pos - i
        y = cum[i] + (cum[min(i + 1, n)] - cum[i]) * frac
        out.append((k / points, (y / tot) if tot else k / points))
    return out


def implicit_marginal_rates(points):
    """points＝cliff.curve 的結果（每 1 萬一點）。回傳 [(所得, 多賺 1 萬元所損失的補助 ÷ 1 萬元)]；超過 100% 表示多賺反而更少。"""
    out = []
    for a, b in zip(points, points[1:]):
        out.append((a["income"], max(0.0, a["combined_hi"] - b["combined_hi"]) / 10000.0))
    return out


# ====================== 政策簡報 ======================
def brief_data(tag_rows, a, lang):
    zh = lang == "zh"
    names = lambda k: "、".join(k) if zh else ", ".join(k)
    return {
        "top_exclusion_types": [{"type": TAGS[x["tag"]][0 if zh else 1], "share_percent": round(x["share"] * 100)} for x in tag_rows[:5]],
        "archetypes_analysed": a["n"], "share_with_zero_open_programs_percent": round(a["zero_share"] * 100, 1),
        "share_with_two_or_fewer_percent": round(a["le2_share"] * 100, 1), "average_open_programs": round(a["mean_now"], 1),
        "regions_with_a_local_program": len(a["local_regions"]), "regions_without_any_local_program_found": a["n_regions_without_local"],
        "ordinary_undergrad_average_open_programs_in_regions_with_local_program": round(a["mean_with_local"], 1),
        "ordinary_undergrad_average_open_programs_in_regions_without": round(a["mean_without_local"], 1),
        "fewest_by_nationality_status_level": [{"group": names(k), "average_open_programs": round(v["mean"], 1)} for k, v in sorted(a["by_group"].items(), key=lambda kv: kv[1]["mean"])[:3]],
        "international_overseas_hk_students_already_in_taiwan_average_open_programs": {
            "conservative_assumption": round(a["foreign_pess"], 1), "optimistic_assumption": round(a["foreign_opt"], 1) if a["foreign_opt"] is not None else None},
    }


def brief_template(tag_rows, a, lang):
    zh = lang == "zh"
    d = brief_data(tag_rows, a, lang)
    L = ["**最常見的限制**" if zh else "**Most common restrictions**"]
    L += [(f"- {x['type']}：{x['share_percent']}% 的項目" if zh else f"- {x['type']}: {x['share_percent']}% of programs") for x in d["top_exclusion_types"]]
    L += ["", "**哪些人能申請的最少**" if zh else "**Who can apply to the fewest**"]
    L.append((f"- 在 {a['n']:,} 種虛擬學生中，平均每種只有 {d['average_open_programs']} 個目前仍可申請（或日期不明）的項目；{d['share_with_zero_open_programs_percent']}% 完全沒有，{d['share_with_two_or_fewer_percent']}% 只有 2 個以下。" if zh else
              f"- Across {a['n']:,} archetypal students, the average has only {d['average_open_programs']} programs still open (or with unknown dates); {d['share_with_zero_open_programs_percent']}% have none and {d['share_with_two_or_fewer_percent']}% have two or fewer."))
    w, wo = d["ordinary_undergrad_average_open_programs_in_regions_with_local_program"], d["ordinary_undergrad_average_open_programs_in_regions_without"]
    L.append((f"- 地方性獎學金：我只在 {d['regions_with_a_local_program']} 個縣市找到，另外 {d['regions_without_any_local_program_found']} 個縣市沒找到。普通本國籍大學生在有地方項目的縣市平均 {w} 個，沒有的縣市平均 {wo} 個，差距很小，可能是因為多數地方項目要求低收入戶等身分，沒有這些身分的學生用不到。" if zh else
              f"- Local scholarships: I found them in {d['regions_with_a_local_program']} counties/cities and none in {d['regions_without_any_local_program_found']}. An ordinary Taiwanese undergraduate averages {w} open programs where a local one exists and {wo} where none does, a small gap, possibly because most local programs require a low-income certificate that an ordinary student does not hold."))
    f = d["international_overseas_hk_students_already_in_taiwan_average_open_programs"]
    if f["optimistic_assumption"] is not None:
        c, o = f["conservative_assumption"], f["optimistic_assumption"]
        L.append((f"- 已在臺就學的外籍生、僑生與港澳生，平均可申請的項目：保守假設 {c} 個，樂觀假設 {o} 個。保守假設是「沒註明國籍的項目只給本國籍」，樂觀假設是「對所有人開放」，真實情況在兩者之間，所以缺口確實存在，但大小要看各項目是否真的接受他們。" if zh else
                  f"- Overseas, international and Hong Kong/Macau students already in Taiwan average {c} open programs under the conservative assumption and {o} under the optimistic one. Conservative means programs that do not state nationality are for Taiwanese only; optimistic means they are open to all. Reality lies in between, so the gap is real but its size depends on whether those programs actually accept them."))
    L += ["", ("**限制**：典型學生是我設定的組合，不是依真實人口加權；資料庫只收錄我查得到的項目，所以缺口也可能來自「我沒查到」，不全是制度缺口。" if zh else
               "**Limits**: the archetypes are my own grid, not population-weighted, and the database holds only what I could find, so some gaps reflect missing data rather than policy gaps.")]
    return "\n".join(L)


def brief_prompt(tag_rows, a, lang):
    language = "English" if lang == "en" else "Traditional Chinese (繁體中文)"
    blob = json.dumps(brief_data(tag_rows, a, lang), ensure_ascii=False, indent=1)
    return (f"You are a public-economics analyst. Write a policy brief in {language}, at most 220 words, in three short paragraphs: "
            "(1) what kinds of rules exclude students most often, (2) who has the fewest options, (3) two concrete policy suggestions "
            "(for example machine-readable eligibility data, one central portal, covering extended-study students). "
            "Use ONLY the JSON below, quote its numbers exactly, do not invent figures, and state that the archetypes are not population-weighted and the database is incomplete.\n\nDATA:\n" + blob), blob


def brief_ai(tag_rows, a, lang, model="gpt-4o-mini"):
    prompt, blob = brief_prompt(tag_rows, a, lang)
    raw = A.ollama_chat([{"role": "user", "content": prompt}], model=model, timeout=150)
    return (None, []) if raw is None else (raw, A.unsupported(raw, blob))
