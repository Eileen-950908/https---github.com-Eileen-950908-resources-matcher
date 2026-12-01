import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gaps as G  # noqa: E402
import status as S  # noqa: E402

st.set_page_config(page_title="Exclusion & Gap Analysis", page_icon="🕳️", layout="wide")
AI_PATH = ROOT / "ai_tags.json"

L = {
    "zh": {
        "title": "排除與縫隙分析", "lang": "語言 / Language",
        "intro": "哪些人最容易被擋在獎助學金之外？這個頁面做兩件事：(1) 把每個項目的限制條件分類，統計哪幾種排除最常見；(2) 用上千種「典型學生」逐一比對，找出可申請項目特別少的族群。統計數字全部由程式計算，AI 只負責分類與寫政策簡報。",
        "s1": "1. 排除類型", "s1_note": "兩種方法看到的輸入完全相同（名稱、摘要、需人工確認的條件）：規則式用關鍵字，AI 用語意判斷。", "rules": "規則式", "ai": "AI",
        "ai_run": "🤖 用 AI 分類（每筆約數秒到數十秒）", "ai_n": "這次處理幾筆", "ai_done": "完成 {n} 筆，已存到 ai_tags.json。目前共有 {m} 筆 AI 標籤。", "ai_fail": "AI 沒有回應，已停止。已完成的不會白費。",
        "count": "筆數", "share": "占比", "type": "排除類型",
        "s2": "2. 人工抽樣核對", "s2_note": "隨機抽 {n} 個項目，由你判斷正確的標籤。算出規則式與 AI 各自的準確度，這就是影片裡可以報告的評估數字。", "s2_need": "需要先有這 {n} 個項目的 AI 標籤才能比較；目前只有規則式。", "s2_pick": "正確的標籤", "s2_submit": "計算準確度",
        "s2_res": "對照你的人工標籤", "prec": "精確率", "rec": "召回率", "f1": "F1", "method": "方法", "s2_dl": "下載核對紀錄（CSV）",
        "s3": "3. 覆蓋缺口", "s3_run": "計算覆蓋缺口", "s3_note": "用 {n} 種典型學生（國籍／身分別、目前狀態、學制、特殊身分、戶籍、是否臺大、所得）逐一比對，計算每種學生目前仍可申請（或日期不明）的項目數。", "s3_wait": "計算中…",
        "k_mean": "平均每位典型學生可申請", "k_zero": "完全沒有項目的比例", "k_le2": "只有 2 個以下的比例", "reg": "普通本國籍大學生：各縣市可申請的平均項目數", "grp": "各國籍／身分別、狀態、學制組合：平均可申請項目數",
        "ident": "特殊身分的影響（本國籍、非臺大）", "inc": "家庭所得的影響（本國籍、非臺大、無特殊身分）", "foreign": "已在臺就學的外籍生、僑生、港澳生：保守假設 {a:.1f} 個，樂觀假設 {b:.1f} 個（真實情況在兩者之間）",
        "group": "組合", "avg": "平均項目數", "zero": "完全沒有的比例", "region": "縣市",
        "s4": "4. 政策簡報", "brief_ai": "🤖 請 AI 寫成政策簡報", "brief_fail": "AI 沒有回應。請確認 Ollama 已啟動且模型已下載。", "brief_warn": "⚠️ 這份簡報含有資料裡找不到的內容：{x}。請以上面的數字為準。",
        "brief_ok": "已核對：簡報裡的數字都出現在計算結果中。", "brief_dl": "下載簡報（Markdown）", "model": "Ollama 模型名稱", "today": "今天的日期", "need_run": "請先按上面的「計算覆蓋缺口」。",
    },
    "en": {
        "title": "Exclusion and Gap Analysis", "lang": "語言 / Language",
        "intro": "Who gets shut out of scholarships and aid? This page does two things: (1) it classifies each program's restrictions and counts which kinds of exclusion are most common; (2) it matches over a thousand archetypal students against the database to find groups with unusually few options. All statistics are computed by code; the AI only classifies and writes the policy brief.",
        "s1": "1. Types of exclusion", "s1_note": "Both methods see exactly the same input (name, summary, manual-check conditions): the rule-based one uses keywords, the AI uses meaning.", "rules": "Rule-based", "ai": "AI",
        "ai_run": "🤖 Classify with AI (several seconds to tens of seconds each)", "ai_n": "How many to process this time", "ai_done": "Done: {n} programs, saved to ai_tags.json. There are now {m} AI-labelled programs.", "ai_fail": "The AI did not respond, so it stopped. Completed work is kept.",
        "count": "Count", "share": "Share", "type": "Exclusion type",
        "s2": "2. Human spot check", "s2_note": "{n} programs are drawn at random and you choose the correct tags. This gives the accuracy of the rules and of the AI, the evaluation numbers to report in your video.", "s2_need": "AI tags for these {n} programs are needed to compare; only the rule-based tags are available now.", "s2_pick": "Correct tags", "s2_submit": "Compute accuracy",
        "s2_res": "Against your human labels", "prec": "Precision", "rec": "Recall", "f1": "F1", "method": "Method", "s2_dl": "Download the check record (CSV)",
        "s3": "3. Coverage gaps", "s3_run": "Compute coverage gaps", "s3_note": "Matches {n} archetypal students (nationality/category, status, level, special category, registered residence, NTU or not, income) and counts the programs each can still apply for (open or with unknown dates).", "s3_wait": "Computing…",
        "k_mean": "Average programs per archetype", "k_zero": "Share with no program", "k_le2": "Share with two or fewer", "reg": "Ordinary Taiwanese undergraduate: average open programs by county/city", "grp": "Average open programs by nationality / status / level",
        "ident": "Effect of special categories (Taiwanese, non-NTU)", "inc": "Effect of household income (Taiwanese, non-NTU, no special category)", "foreign": "International, overseas Chinese and HK/Macau students already in Taiwan: {a:.1f} under the conservative assumption, {b:.1f} under the optimistic one (reality lies in between)",
        "group": "Group", "avg": "Average programs", "zero": "Share with none", "region": "County/city",
        "s4": "4. Policy brief", "brief_ai": "🤖 Ask AI to write a policy brief", "brief_fail": "The AI did not respond. Check that Ollama is running and the model is downloaded.", "brief_warn": "⚠️ This brief contains items not found in the data: {x}. Rely on the numbers above.",
        "brief_ok": "Checked: every number in the brief appears in the computed results.", "brief_dl": "Download the brief (Markdown)", "model": "Ollama model name", "today": "Today's date", "need_run": "Press “Compute coverage gaps” above first.",
    },
}
import pandas as pd  # noqa: E402

choice = st.radio(L["zh"]["lang"], ["中文", "English"], horizontal=True, key="gp_lang", index=0 if st.session_state.get("lang_saved", "zh") == "zh" else 1)
lang = "zh" if choice == "中文" else "en"
T = L[lang]
zh = lang == "zh"
tag_name = lambda k: G.TAGS[k][0 if zh else 1]
st.title(T["title"])
st.write(T["intro"])

model = st.sidebar.text_input(T["model"], value=st.session_state.get("model", "qwen2.5:7b"), key="gp_model")
today = st.sidebar.date_input(T["today"], value=date.today(), key="gp_today")
resources = json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))
annotated = [S.annotate(r, today) for r in resources]
rules = {r["id"]: G.classify_rules(r) for r in resources}
ai_tags = G.load_tags(AI_PATH)

# ---------- 1. 排除類型 ----------
st.header(T["s1"])
st.caption(T["s1_note"])
rs = {x["tag"]: x for x in G.tag_stats(list(rules.values()))}
ais = {x["tag"]: x for x in G.tag_stats([set(v) for v in ai_tags.values()])} if ai_tags else {}
order = sorted(G.TAGS, key=lambda k: -rs[k]["count"])
df = pd.DataFrame({T["rules"]: [rs[k]["share"] * 100 for k in order]}, index=[tag_name(k) for k in order])
if ais:
    df[f"{T['ai']} ({len(ai_tags)})"] = [ais[k]["share"] * 100 for k in order]
st.bar_chart(df)
st.table([{T["type"]: tag_name(k), T["count"]: rs[k]["count"], T["share"]: f"{rs[k]['share'] * 100:.0f}%"} for k in order])

c1, c2 = st.columns([1, 3])
n_batch = c1.number_input(T["ai_n"], 1, len(resources), 10, key="gp_n")
if c2.button(T["ai_run"], key="gp_ai"):
    bar = st.progress(0.0)
    done = G.run_ai_batch(resources, model, AI_PATH, limit=int(n_batch), progress=lambda p: bar.progress(min(p, 1.0)))
    ai_tags = G.load_tags(AI_PATH)
    if done:
        st.success(T["ai_done"].format(n=done, m=len(ai_tags)))
    else:
        st.error(T["ai_fail"])

# ---------- 2. 人工抽樣核對 ----------
st.header(T["s2"])
N = 10
ids = G.sample_ids([r["id"] for r in resources], N)
by_id = {r["id"]: r for r in resources}
st.caption(T["s2_note"].format(n=N))
have_ai = all(i in ai_tags for i in ids)
if not have_ai:
    st.info(T["s2_need"].format(n=N))
with st.form("humancheck"):
    picks = {}
    for i in ids:
        r = by_id[i]
        st.markdown(f"**{r['name_en'] if not zh else r['name']}**")
        st.caption(G.program_text(r)[:300])
        default = sorted(ai_tags[i]) if i in ai_tags else sorted(rules[i])
        picks[i] = st.multiselect(T["s2_pick"], list(G.TAGS), default=default, format_func=tag_name, key=f"hl_{i}")
    submitted = st.form_submit_button(T["s2_submit"])
if submitted:
    gold = {i: set(v) for i, v in picks.items()}
    table = []
    for name, pred in ((T["rules"], rules), (T["ai"], {i: ai_tags.get(i, []) for i in ids})):
        if name == T["ai"] and not have_ai:
            continue
        p, r_, f = G.micro_f1(pred, gold)
        table.append({T["method"]: name, T["prec"]: f"{p:.2f}", T["rec"]: f"{r_:.2f}", T["f1"]: f"{f:.2f}"})
    st.subheader(T["s2_res"])
    st.table(table)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "human", "rules", "ai"])
    for i in ids:
        w.writerow([i, "|".join(sorted(gold[i])), "|".join(sorted(rules[i])), "|".join(sorted(ai_tags.get(i, [])))])
    st.download_button(T["s2_dl"], buf.getvalue(), file_name="exclusion_spotcheck.csv")

# ---------- 3. 覆蓋缺口 ----------
st.header(T["s3"])
n_arch = sum(1 for _ in G.archetypes())
st.caption(T["s3_note"].format(n=f"{n_arch:,}"))
if st.button(T["s3_run"], key="gp_cov"):
    with st.spinner(T["s3_wait"]):
        rows, rows_opt = G.coverage(annotated), G.coverage(annotated, assume_open=True)
        st.session_state["gp_cache"] = (str(today), G.analyze(rows, rows_opt, resources))
cache = st.session_state.get("gp_cache")
if cache and cache[0] == str(today):
    a = cache[1]
    k1, k2, k3 = st.columns(3)
    k1.metric(T["k_mean"], f"{a['mean_now']:.1f}")
    k2.metric(T["k_zero"], f"{a['zero_share'] * 100:.1f}%")
    k3.metric(T["k_le2"], f"{a['le2_share'] * 100:.1f}%")
    reg = sorted(a["by_region"].items(), key=lambda kv: kv[1]["mean"])
    st.subheader(T["reg"])
    st.bar_chart(pd.DataFrame({T["avg"]: [v["mean"] for k, v in reg]}, index=[k for k, v in reg]))
    st.subheader(T["grp"])
    st.table([{T["group"]: (", " if not zh else "、").join(k), T["avg"]: f"{v['mean']:.1f}", T["zero"]: f"{v['zero'] * 100:.0f}%"}
              for k, v in sorted(a["by_group"].items(), key=lambda kv: kv[1]["mean"])])
    if a["foreign_opt"] is not None:
        st.info(T["foreign"].format(a=a["foreign_pess"], b=a["foreign_opt"]))
    c1, c2 = st.columns(2)
    with c1:
        st.subheader(T["ident"])
        st.table([{T["group"]: (", " if not zh else "、").join(k), T["avg"]: f"{v['mean']:.1f}"} for k, v in a["by_ident"].items()])
    with c2:
        st.subheader(T["inc"])
        st.table([{T["group"]: k, T["avg"]: f"{v['mean']:.1f}"} for k, v in a["by_income"].items()])

    # ---------- 4. 政策簡報 ----------
    st.header(T["s4"])
    tag_rows = G.tag_stats(list(rules.values()))
    brief = G.brief_template(tag_rows, a, lang)
    st.markdown(brief)
    if st.button(T["brief_ai"], key="gp_brief"):
        with st.spinner("…"):
            txt, bad = G.brief_ai(tag_rows, a, lang, model)
        st.session_state["gp_brief_ai"] = (txt, bad)
    out = st.session_state.get("gp_brief_ai")
    if out:
        if out[0] is None:
            st.error(T["brief_fail"])
        else:
            st.markdown(out[0])
            st.caption(T["brief_warn"].format(x=", ".join(out[1])) if out[1] else T["brief_ok"])
            brief = brief + "\n\n---\n\n" + out[0]
    st.download_button(T["brief_dl"], brief, file_name="policy_brief.md")
else:
    st.info(T["need_run"])
