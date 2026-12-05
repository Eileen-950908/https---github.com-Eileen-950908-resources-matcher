import json
from datetime import date, timedelta
from pathlib import Path

import streamlit as st

import ai_ui
import assistant as A
import faq as FAQ
import tagging as TG
import llm
import status as S
import whatif as W
from advisor import est_range, make_plan, money, name_of, pick, reasons_text
from i18n import LANGS, label, t
from matcher import INCOME_BRACKETS, SCORE_BANDS, band_label, match_all
from ntu import DEPT_OPTIONS, dept_info

st.set_page_config(page_title="Scholarship & Aid Matcher", page_icon="🎓", layout="wide")

resources = json.loads((Path(__file__).parent / "resources.json").read_text(encoding="utf-8"))

REGIONS = ["台北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣", "苗栗縣", "台中市", "彰化縣", "南投縣", "雲林縣",
           "嘉義市", "嘉義縣", "台南市", "高雄市", "屏東縣", "宜蘭縣", "花蓮縣", "台東縣", "澎湖縣", "金門縣", "連江縣", "其他"]
NATIONALITIES = ["本國籍", "外國籍", "僑生", "港澳生"]
STATUSES = ["已在臺就學"]
LEVELS = ["大學", "碩士", "博士"]
YEARS = ["不適用", "大一", "大二", "大三", "大四以上"]
MAJORS = ["理工", "人文社會", "醫農", "其他"]
IDENTITIES = ["原住民", "身心障礙", "低收入戶", "中低收入戶", "特殊境遇家庭", "新住民子女"]
TYPES = ["獎學金", "補助"]

# ---------- 語言、側邊欄 ----------
choice = st.radio("語言 / Language", list(LANGS.values()), horizontal=True, key="lang_choice")
lang = "zh" if choice == LANGS["zh"] else "en"
st.session_state["lang_saved"] = lang
st.title(t("title", lang))
st.write(t("intro", lang))

use_llm, model = ai_ui.sidebar(lang)
with st.sidebar:
    today = st.date_input(t("sim_today", lang), value=date.today(), key="sim_today")

annotated = [S.annotate(r, today) for r in resources]
_states = [r["status_info"]["state"] for r in annotated]
n_closed = sum(1 for s in _states if s in S.CLOSED_STATES)
n_unknown = sum(1 for s in _states if s == "unknown")
with st.sidebar:
    st.caption(t("db_count", lang, n=len(resources), c=n_closed))
    st.caption(t("state_stats", lang, a=len(_states) - n_closed - n_unknown, b=n_unknown, c=n_closed))


# ---------- 用一句話填表 ----------
def apply_nl():
    key, _ = ai_ui.apply()   # callback 也要先設定這位使用者的金鑰
    updates, method = A.parse_profile(st.session_state.get("nl_text", ""), use_llm=bool(st.session_state.get("use_llm", False) and key),
                                      model=st.session_state.get("model_saved", ai_ui.DEFAULT_MODEL))
    for k, v in A.to_widget_state(updates).items():
        st.session_state[k] = v
    st.session_state["nl_msg"] = (method, updates)


def sel(kind, key, options):
    return st.selectbox(t(key, lang), options, format_func=lambda v: label(kind, v, lang), key=f"w_{key}")


# ---------- 範例學生 ----------
DEMOS = {
    "d4": dict(nationality="本國籍", status="已在臺就學", level="大學", year="大二", major="人文社會", dept="文學院｜中國文學系", income="50 萬以下",
               region="台北市", identities=["低收入戶"], grade=None, band=(80, 84)),
    "d1": dict(nationality="本國籍", status="已在臺就學", level="大學", year="大二", major="理工", dept="其他學校／不在清單中", income="50 萬以下",
               region="新北市", identities=["低收入戶"], grade=None, band=(80, 84)),
    "d2": dict(nationality="外國籍", status="已在臺就學", level="大學", year="大三", major="人文社會", dept="其他學校／不在清單中", income="不確定／不想填",
               region="其他", identities=[], grade=None, band=(85, 89)),
}


def load_demo(k):
    d = DEMOS[k]
    for wk, v in dict(w_f_nationality=d["nationality"], w_f_status=d["status"], w_f_level=d["level"], w_f_year=d["year"],
                      w_f_major=d["major"], w_f_dept=d["dept"], w_f_income=d["income"], w_f_region=d["region"],
                      w_f_identities=d["identities"], w_f_grade=d["grade"], w_f_band=d["band"]).items():
        st.session_state[wk] = v
    _info = dept_info(d["dept"])
    st.session_state["saved_profile"] = dict(
        nationality=d["nationality"], status=d["status"], level=d["level"], year=d["year"],
        major=_info["category"] if _info else d["major"], school="臺大" if _info else "其他",
        college=_info["college"] if _info else None, dept=_info["dept"] if _info else None,
        income=d["income"], region=d["region"], identities=d["identities"],
        avg_score=None, gpa=None, score_range=list(d["band"]))
    st.session_state["ai_plan"] = None
    st.session_state["chat"] = []
    st.session_state["quick"] = None


st.markdown(f"**{t('demo_title', lang)}**")
_dc = st.columns(3)
for _c, _k in zip(_dc, DEMOS):
    _c.button(t(f"demo_{_k}", lang), on_click=load_demo, args=(_k,), key=f"demo_btn_{_k}", use_container_width=True)


with st.expander(t("your_profile", lang), expanded=("saved_profile" not in st.session_state)):
    st.markdown(f"**{t('nl_title', lang)}**")
    st.text_area("nl", placeholder=t("nl_placeholder", lang), key="nl_text", height=70, label_visibility="collapsed")
    st.button(t("nl_btn", lang), on_click=apply_nl, key="nl_go")
    msg = st.session_state.get("nl_msg")
    if msg:
        method, updates = msg
        if updates:
            st.success(t("nl_done", lang, m=t("nl_m_ai" if method == "ai+rules" else "nl_m_rules", lang)) + "\n" +
                       "\n".join("- " + x for x in A.describe_updates(updates, lang)))
        else:
            st.warning(t("nl_none", lang))
    with st.form("profile"):
        c1, c2 = st.columns(2)
        with c1:
            nationality = sel("nationality", "f_nationality", NATIONALITIES)
            status = STATUSES[0]  # 尚未來臺的學生不在本系統服務範圍
            level = sel("level", "f_level", LEVELS)
            year = sel("year", "f_year", YEARS)
            dept = st.selectbox(t("f_dept", lang), DEPT_OPTIONS, format_func=lambda v: label("dept", v, lang), key="w_f_dept")
        with c2:
            major_pick = sel("major", "f_major", MAJORS)
            income = sel("income", "f_income", list(INCOME_BRACKETS.keys()))
            region = sel("region", "f_region", REGIONS)
            identities = st.multiselect(t("f_identities", lang), IDENTITIES, format_func=lambda v: label("identity", v, lang), key="w_f_identities")
            grade_val = st.number_input(t("f_grade", lang), min_value=0.0, max_value=100.0, value=None, step=0.1, key="w_f_grade", help=t("f_grade_help", lang))
            band_pick = st.selectbox(t("f_band", lang), [None] + SCORE_BANDS, format_func=lambda b: t("f_band_none", lang) if b is None else band_label(b, lang), key="w_f_band")
        submitted = st.form_submit_button(t("submit", lang))

if submitted:
    info = dept_info(dept)
    st.session_state["saved_profile"] = dict(
        nationality=nationality, status=status, level=level, year=year,
        major=info["category"] if info else major_pick, school="臺大" if info else "其他",
        college=info["college"] if info else None, dept=info["dept"] if info else None,
        income=income, region=region, identities=identities,
        avg_score=(grade_val if grade_val is not None and grade_val > 4.3 else None), gpa=(grade_val if grade_val is not None and grade_val <= 4.3 else None),
        score_range=(list(band_pick) if band_pick is not None and grade_val is None else None))
    st.session_state["ai_plan"] = None
    st.session_state["chat"] = []
    st.session_state["quick"] = None


# ---------- 共用顯示函式 ----------
def sources_of(r):
    return [{"label": r.get("source_label", r["provider"]), "label_en": r.get("source_label_en"), "url": r["url"], "type": r.get("source_type", "reprint")}] + list(r.get("extra_sources", []))


def render_sources(items):
    seen, rows = set(), []
    for r in items:
        for s in sources_of(r):
            if s["url"] in seen:
                continue
            seen.add(s["url"])
            lab = s.get("label_en") if lang == "en" and s.get("label_en") else s["label"]
            rows.append(f"- **{lab}**（{label('source_type', s['type'], lang)}）  \n  {s['url']}" if lang == "zh" else f"- **{lab}** ({label('source_type', s['type'], lang)})  \n  {s['url']}")
    return rows


import json as _json
from pathlib import Path as _Path


@st.cache_data
def load_ai_content():
    """離線產生的 AI 摘要（build_ai_content.py）；檔案不存在就當作沒有。"""
    try:
        return _json.loads((_Path(__file__).parent / "ai_content.json").read_text(encoding="utf-8")).get("items", {})
    except Exception:
        return {}


AI_LANG_NAMES = {"zh": "中文", "en": "English", "vi": "Tiếng Việt", "id": "Bahasa Indonesia", "th": "ไทย", "ja": "日本語"}


def render_ai_summary(r, scope):
    item = load_ai_content().get(r["id"])
    if not item:
        return
    sums = item.get("summaries", {})
    codes = [c for c in AI_LANG_NAMES if sums.get(c)]
    if not codes:
        return
    default = lang if lang in codes else codes[0]
    pick_code = st.selectbox("🤖 " + ("AI 白話摘要語言" if lang == "zh" else "AI plain-language summary"), codes, index=codes.index(default),
                             format_func=AI_LANG_NAMES.get, key=f"aisum_{scope}_{r['id']}")
    st.write(sums[pick_code])
    st.caption(("AI 生成，" + ("已人工檢查" if item.get("reviewed") else "尚未經人工逐筆檢查") + "；金額與期限請以官方公告為準。") if lang == "zh"
               else ("AI-generated, " + ("human-reviewed" if item.get("reviewed") else "not yet reviewed item by item") + "; confirm amounts and deadlines with the official announcement."))


def render_tags(r):
    docs, reqs, hand = TG.tags_of(r)
    if not docs and not reqs:
        return
    if docs:
        st.caption(t("tag_docs", lang) + "、".join(TG.label("doc", k, lang) for k in docs))
    if reqs:
        st.caption(t("tag_reqs", lang) + "、".join(TG.label("req", k, lang) for k in reqs))
    st.caption(t("tag_hand", lang) if hand else t("tag_auto", lang))


def render_card(r, scope):
    info = r["status_info"]
    with st.container(border=True):
        st.markdown(f"**{name_of(r, lang)}**　`{label('type', r['type'], lang)}`" + (f"　{t('basic_badge', lang)}" if r.get("basic_ok") else ""))
        for line in S.status_lines(info, lang):
            st.markdown(line)
        st.caption(f"{pick(r, 'provider', lang)} · {pick(r, 'amount', lang)}")
        render_tags(r)
        if r["reasons"]:
            st.caption("⚠️ " + t("verify", lang) + reasons_text(r, lang))
        with st.expander(t("details", lang)):
            if lang == "en" and not r.get("summary_en"):
                st.caption(t("chinese_only", lang))
            st.write(pick(r, "summary", lang))
            render_ai_summary(r, scope)
            st.markdown(f"**{t('deadline', lang)}**: {pick(r, 'deadline', lang)}　|　**{t('updated', lang)}**: {r['updated']}")
            if pick(r, "note", lang):
                st.caption(t("closed_note_label", lang) + pick(r, "note", lang))
            hist = r.get("history") or []
            if hist:
                st.markdown(f"**{t('hist_label', lang)}**\n" + "\n".join(f"- {h['term_en'] if lang == 'en' else h['term']}: {h['period_en'] if lang == 'en' else h['period']}" for h in hist))
            else:
                st.caption(t("hist_none", lang))
            if pick(r, "pattern", lang):
                st.markdown(f"**{t('pattern_label', lang)}**: " + pick(r, "pattern", lang))
            if pick(r, "apply_via", lang):
                st.markdown(f"**{t('apply_via_label', lang)}**: " + pick(r, "apply_via", lang))
            docs = r.get("documents_en") if (lang == "en" and r.get("documents_en")) else r.get("documents")
            if docs:
                st.markdown("**" + ("公告列明的文件" if lang == "zh" else "Documents named in the announcement") + "**\n" + "\n".join(f"- {d}" for d in docs))
            st.markdown(f"**{t('src_label', lang)}**  \n" + "\n".join(render_sources([r])))
        st.link_button(t("view_source", lang), r["url"], help=name_of(r, lang))


def render_list(items, scope):
    if not items:
        st.info(t("no_results", lang))
        return
    lim = st.session_state.setdefault(f"lim_{scope}", 8)
    for r in items[:lim]:
        render_card(r, scope)
    if len(items) > lim and st.button(t("show_more", lang, n=len(items) - lim), key=f"more_{scope}"):
        st.session_state[f"lim_{scope}"] = lim + 8
        st.rerun()


def priority_items(matched, today, limit=6):
    """正在受理的優先，依離截止日由近到遠；其次是 30 天內即將開始的；最後是隨時可申請的。"""
    rows = []
    for r in matched:
        info = r["status_info"]
        s = info["state"]
        if s in ("open", "open_est") and info.get("end"):
            rows.append((0 if (r in result["符合"] or r.get("basic_ok")) else 1, info["end"], r))
        elif s == "open_unknown_end":
            rows.append((2, today + timedelta(days=999), r))
        elif s in ("upcoming", "upcoming_est") and info.get("days") is not None and info["days"] <= 30:
            rows.append((3, info["start"], r))
        elif s == "rolling":
            rows.append((4, today + timedelta(days=9999), r))
    # 受理中：不論符合與否，都先按截止日排；同日再看符合程度
    rows.sort(key=lambda x: (x[0] >= 2, x[1], x[0], x[2]["name"]))
    return [r for _, _, r in rows[:limit]]


def render_priority(items):
    st.markdown(t("prio_intro", lang))
    if not items:
        st.info(t("prio_none", lang))
        return
    for i, r in enumerate(items, 1):
        info = r["status_info"]
        s = info["state"]
        est = t("prio_est", lang) if s.endswith("_est") else ""
        if s in ("open", "open_est") and info.get("end"):
            n = info["days"]
            when = t("prio_today", lang, d=info["end"].strftime("%m/%d")) if n <= 0 else t("prio_left", lang, n=n, d=info["end"].strftime("%m/%d"))
        elif s in ("upcoming", "upcoming_est"):
            when = t("prio_soon", lang, n=info["days"], d=info["start"].strftime("%m/%d"))
        elif s == "rolling":
            when = t("prio_rolling", lang)
        else:
            when = t("prio_open_end_unknown", lang)
        fit = "✅" if r in result["符合"] else ("☑️" if r.get("basic_ok") else "❓")
        with st.container(border=True):
            st.markdown(f"**{i}. {fit} {name_of(r, lang)}**")
            st.markdown(f"⏳ **{when}**{est}")
            st.caption(f"{pick(r, 'provider', lang)} · {pick(r, 'amount', lang)}")
            if pick(r, "apply_via", lang):
                st.caption(t("prio_how", lang) + pick(r, "apply_via", lang))
            if r["reasons"]:
                st.caption("⚠️ " + t("prio_todo", lang) + reasons_text(r, lang))
            st.link_button(t("view_source", lang), r["url"], key=f"prio_{i}_{r['id']}")


# ---------- 結果 ----------
if "saved_profile" in st.session_state:
    profile = st.session_state["saved_profile"]
    result = match_all(annotated, profile)

    f1, f2, f3, f4 = st.columns([3, 3, 2, 2])
    q = f1.text_input(t("search", lang), key="flt_q")
    only_open = f2.toggle(t("only_open", lang), key="flt_open")
    type_pick = f3.selectbox(t("type_all", lang), ["all"] + TYPES, format_func=lambda v: t("type_all", lang) if v == "all" else label("type", v, lang), key="flt_type", label_visibility="collapsed")
    sort_pick = f4.selectbox(t("sort_label", lang), ["fit", "amount", "name"], format_func=lambda v: t(f"sort_{v}", lang), key="flt_sort")

    with st.expander(t("flt_avoid", lang)):
        av_docs = st.multiselect(t("flt_avoid_docs", lang), list(TG.DOCS), format_func=lambda k: TG.label("doc", k, lang), key="flt_av_docs")
        av_reqs = st.multiselect(t("flt_avoid_reqs", lang), list(TG.REQS), format_func=lambda k: TG.label("req", k, lang), key="flt_av_reqs")

    AMT_STEPS = [0, 1000, 3000, 5000, 10000, 20000, 50000, 100000, 200000, 500000]
    am1, am2 = st.columns([4, 2])
    amt_lo, amt_hi = am1.select_slider(t("flt_amount", lang), options=AMT_STEPS, value=(0, AMT_STEPS[-1]), format_func=lambda v: f"{v:,}" + ("+" if v == AMT_STEPS[-1] else ""), key="flt_amt")
    amt_unknown = am2.checkbox(t("flt_amount_unknown", lang), value=True, key="flt_amt_unk")

    def amount_ok(r):
        if (amt_lo, amt_hi) == (0, AMT_STEPS[-1]):
            return amt_unknown or est_range(r, profile) is not None
        rng = est_range(r, profile)
        if rng is None:
            return amt_unknown
        top = float("inf") if amt_hi == AMT_STEPS[-1] else amt_hi
        return rng[1] >= amt_lo and rng[0] <= top

    def avoided(r):
        d, q_, _ = TG.tags_of(r)
        return bool(set(d) & set(av_docs)) or bool(set(q_) & set(av_reqs))

    def keep(r):
        hay = " ".join([r["name"], r.get("name_en", ""), r.get("provider", "")]).lower()
        return ((not q.strip() or q.strip().lower() in hay)
                and not (only_open and r["status_info"]["state"] in S.CLOSED_STATES)
                and not avoided(r)
                and amount_ok(r)
                and (type_pick == "all" or r["type"] == type_pick))

    def order(items):
        if sort_pick == "amount":
            return sorted(items, key=lambda r: -((est_range(r, profile) or (0, 0))[1]))
        if sort_pick == "name":
            return sorted(items, key=lambda r: name_of(r, lang))
        return sorted(items, key=lambda r: (0 if r.get("basic_ok") else 1, S.sort_key(r["status_info"])))

    shown = {k: order([r for r in result[k] if keep(r)]) for k in result}
    n_ok, n_maybe, n_not = (len(shown[k]) for k in ("符合", "可能符合", "不符合"))
    n_basic = sum(1 for r in shown["可能符合"] if r.get("basic_ok"))
    st.caption(t("summary_line", lang, n=n_ok + n_maybe + n_not, a=n_ok, b=n_maybe, c=n_not))
    if n_ok:
        st.info(t("mean_ok", lang, a=n_ok))
    elif n_maybe:
        st.info(t("mean_maybe", lang, b=n_maybe))
        if n_basic:
            st.success(t("mean_basic", lang, k=n_basic))
    else:
        st.info(t("mean_none", lang))

    tabs = st.tabs([t("tab_prio", lang), f"✅ {t('st_eligible', lang)} ({n_ok})", f"❓ {t('st_maybe', lang)} ({n_maybe})", f"❌ {t('st_not', lang)} ({n_not})",
                    t("tab_plan", lang), t("tab_time", lang), t("tab_chat", lang), t("tab_src", lang)])
    matched = result["符合"] + result["可能符合"]
    with tabs[0]:
        render_priority(priority_items(matched, today))
    tabs = tabs[1:]

    with tabs[0]:
        render_list(shown["符合"], "ok")
    with tabs[1]:
        render_list(shown["可能符合"], "maybe")
    with tabs[2]:
        nm = W.near_misses(result["不符合"], profile)
        st.markdown("**" + ("🎯 只差一項條件就符合" if lang == "zh" else "🎯 One condition short") + f"（{len(nm)}）**")
        if nm:
            st.markdown("\n".join(W.near_miss_lines(nm, lang, limit=6)))
        else:
            st.caption("沒有只差一項的項目。" if lang == "zh" else "No program is only one condition short.")
        with st.expander("🔀 " + ("如果情況不同會怎樣？" if lang == "zh" else "What if your situation were different?")):
            info = W.whatif_moves(annotated, profile, lang)
            st.caption((f"你目前有 {info['base_n']} 個仍在受理（或日期不明）的項目，預估上限 NT$ {info['base_hi']:,}。每次只改變一個條件：" if lang == "zh"
                        else f"You have {info['base_n']} open (or unknown-date) programs, estimated upper bound NT$ {info['base_hi']:,}. Changing one condition at a time:"))
            st.markdown("\n".join(W.move_lines(info, lang)) or ("沒有改變一個條件就能多出項目的情況。" if lang == "zh" else "No single change unlocks more programs."))
            if st.button(("🤖 請 AI 用白話說明" if lang == "zh" else "🤖 Ask AI to explain"), key="wi_ai"):
                if not use_llm:
                    st.warning(t("plan_ai_off", lang))
                else:
                    with st.spinner(t("plan_spinner", lang)):
                        st.session_state["wi_out"] = W.explain(nm, info, lang, model)
            wo = st.session_state.get("wi_out")
            if wo:
                if wo[0] is None:
                    st.error(t("chat_fail", lang))
                else:
                    st.markdown(wo[0])
                    st.caption(t("chat_warn", lang, x=", ".join(wo[1])) if wo[1] else t("chat_ok", lang))
        st.markdown("---")
        lim = st.session_state.setdefault("lim_not", 15)
        if not shown["不符合"]:
            st.info(t("no_results", lang))
        for r in shown["不符合"][:lim]:
            st.markdown(f"**{name_of(r, lang)}**　{S.status_text(r['status_info'], lang).split('：')[0].split(':')[0]}  \n{reasons_text(r, lang)}")
        if len(shown["不符合"]) > lim and st.button(t("show_more", lang, n=len(shown["不符合"]) - lim), key="more_not"):
            st.session_state["lim_not"] = lim + 15
            st.rerun()

    # ----- 申請計畫 -----
    with tabs[3]:
        sig = json.dumps([profile, lang, str(today), model], ensure_ascii=False, sort_keys=True, default=str)
        tpl, _, _, _ = make_plan(result, profile, lang, use_llm=False)
        if st.button(t("plan_ai_btn", lang), key="plan_ai"):
            if not use_llm:
                st.warning(t("plan_ai_off", lang))
            else:
                with st.spinner(t("plan_spinner", lang)):
                    txt, src, _, _ = make_plan(result, profile, lang, use_llm=True, model=model)
                st.session_state["ai_plan"] = {"sig": sig, "text": txt, "source": src}
        ap = st.session_state.get("ai_plan")
        if ap and ap["sig"] == sig:
            st.markdown(ap["text"])
            st.caption(t("ai_used", lang) if ap["source"] == "llm" else t("ai_fallback", lang) + (f"（{llm.LAST['error']}）" if llm.LAST.get("error") else ""))
        else:
            st.markdown(tpl)
            st.caption(t("plan_tpl_note", lang))

    # ----- 申請時程 -----
    with tabs[4]:
        st.caption(t("time_intro", lang))
        ev = S.timeline(matched, today)
        if not ev:
            st.info(t("time_none", lang))
        for title_key, lo, hi in (("time_soon", -9999, 14), ("time_60", 15, 60), ("time_later", 61, 99999)):
            rows = [e for e in ev if lo <= (e[1] - today).days <= hi]
            if rows:
                st.markdown(f"**{t(title_key, lang)}**")
                for kind, d, r, est in rows:
                    st.markdown(f"- **{d.isoformat()}** · {t('kind_deadline' if kind == 'deadline' else 'kind_opens', lang)}"
                                + (f"（{t('est_tag', lang)}）" if est and lang == "zh" else f" ({t('est_tag', lang)})" if est else "") + f" · {name_of(r, lang)}")
        for title_key, state in (("rolling_title", "rolling"), ("unknown_title", "unknown")):
            rows = [r for r in matched if r["status_info"]["state"] == state]
            if rows:
                st.markdown(f"**{t(title_key, lang)}**")
                st.markdown("\n".join(f"- {name_of(r, lang)}" for r in rows))
        if ev:
            st.download_button(t("ics_btn", lang), S.build_ics(ev, lambda r: name_of(r, lang), lang, today), file_name="scholarship_calendar.ics", mime="text/calendar")

    # ----- 問 AI -----
    with tabs[5]:
        st.caption(t("chat_intro", lang))
        qcols = st.columns(3)
        quick = (("chat_q1", lambda: A.quick_priority(matched, lang)), ("chat_q2", lambda: A.quick_conflicts(matched, lang)), ("chat_q3", lambda: A.quick_docs(matched, lang)))
        for col, (key, fn) in zip(qcols, quick):
            if col.button(t(key, lang), key=f"qa_{key}"):
                st.session_state["quick"] = (t(key, lang), fn())
        if st.session_state.get("quick"):
            with st.container(border=True):
                st.markdown(f"**{st.session_state['quick'][0]}**")
                st.markdown(st.session_state["quick"][1])
        st.divider()
        st.markdown(f"**{t('chat_free', lang)}**")
        history = st.session_state.setdefault("chat", [])
        with st.form("chat_form", clear_on_submit=True):
            question = st.text_input(t("chat_free", lang), label_visibility="collapsed", key="chat_q")
            ask = st.form_submit_button(t("chat_ask", lang))
        if ask and question.strip():
            ans = bad = None
            if use_llm:
                with st.spinner(t("plan_spinner", lang)):
                    ans, bad = A.answer(question.strip(), [(h[0], h[1]) for h in history], matched, profile, lang, model)
                if ans is None:
                    st.warning(t("chat_fail", lang) + (f"（{llm.LAST['error']}）" if llm.LAST.get("error") else ""))
                    if llm.hint(llm.LAST.get("error"), lang):
                        st.caption(llm.hint(llm.LAST.get("error"), lang))
            if ans is None:   # 沒開 AI、沒額度或 AI 失敗：改用不需金鑰的關鍵字問答
                ans, kind = FAQ.search(question.strip(), matched, load_ai_content(), lang, S.status_lines)
                bad = "FAQ_" + kind if ans else None
                if ans is None:
                    st.info(t("chat_nohit", lang))
            if ans is not None:
                cites = [(name_of(r, lang), r["url"]) for r in A.cited_items(ans, matched, lang)] if not isinstance(bad, str) else []
                history.insert(0, (question.strip(), ans, bad, cites))
        for qn, an, bad, *rest in history:
            st.markdown(f"**{t('you', lang)}**: {qn}")
            st.markdown(f"**{t('advisor', lang)}**: {an}")
            if isinstance(bad, str):
                st.caption(t("chat_" + bad.lower(), lang))
            else:
                st.caption(t("chat_warn", lang, x="、".join(bad) if lang == "zh" else ", ".join(bad)) if bad else t("chat_ok", lang))
                if rest and rest[0]:
                    st.caption(t("cite_head", lang) + "；".join(f"[{n}]({u})" for n, u in rest[0]))
        if history and st.button(t("chat_clear", lang), key="chat_clear"):
            st.session_state["chat"] = []
            st.rerun()

    # ----- 來源 -----
    with tabs[6]:
        st.caption(t("sources_intro", lang))
        rows = render_sources(matched)
        st.markdown("\n".join(rows) if rows else "-")
        with st.expander(t("sources_all", lang)):
            st.markdown("\n".join(render_sources(resources)))
    st.info(t("disclaimer", lang))
