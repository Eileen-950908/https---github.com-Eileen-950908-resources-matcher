import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_ui  # noqa: E402
import gaps as G  # noqa: E402
import llm  # noqa: E402
import status as S  # noqa: E402

st.set_page_config(page_title="Exclusion & Gap Analysis", page_icon="🕳️", layout="wide")
AI_PATH = ROOT / "ai_tags.json"

L = {
    "zh": {
        "title": "排除與縫隙分析", "lang": "語言 / Language",
        "intro": "獎助學金這麼多，為什麼還是有人申請不到？這個頁面用資料庫回答兩個問題：**① 最常見的限制是什麼？** **② 哪一種學生能申請的項目最少？** 所有數字都是程式算出來的，AI 只負責幫忙分類和寫摘要。",
        "tldr": "**怎麼看**：先看第 1 節，知道「大家最常被什麼條件擋住」；再看第 2 節，知道「哪些人最吃虧」；最後第 3 節是可以直接放進報告的一頁重點。",
        "s1": "1. 最常見的限制是什麼？", "s1_note": "我們把每個獎助學金的限制條件分成幾類（例如要設籍、要有清寒證明、有成績門檻…），算出每一類佔多少比例。比例越高，代表越多項目有這種限制。「規則式」是用關鍵字判斷，「AI」是讓 AI 讀文字判斷，兩個看到的資料一樣，可以互相對照。", "rules": "規則式", "ai": "AI",
        "ai_run": "🤖 用 AI 幫忙分類（每筆約數秒）", "ai_n": "這次處理幾筆", "ai_done": "完成 {n} 筆，已存到 ai_tags.json。目前共有 {m} 筆 AI 標籤。", "ai_fail": "AI 沒有回應，已停止。已完成的不會白費。",
        "count": "有幾個項目", "share": "佔全部的比例", "type": "限制的種類",
        "s2": "進階（選用）：檢查分類準不準", "s2_note": "隨機抽 {n} 個項目，由你自己判斷正確的分類。系統會算出「規則式」和「AI」各自答對多少，這個準確度數字可以放進報告當作評估。不想做可以跳過。", "s2_need": "需要先有這 {n} 個項目的 AI 標籤才能比較；目前只有規則式。", "s2_pick": "正確的標籤", "s2_submit": "計算準確度",
        "s2_res": "對照你的人工標籤", "prec": "精確率", "rec": "召回率", "f1": "F1", "method": "方法", "s2_dl": "下載核對紀錄（CSV）",
        "s3": "2. 哪一種學生能申請的最少？", "s3_run": "▶ 開始計算", "s3_note": "我們設計了 {n} 種「虛擬學生」（不同國籍、學制、身分、戶籍、所得…的各種組合），讓每一種學生去比對資料庫，數數看他現在還能申請（或日期不明）幾個項目。按下面的按鈕開始，大約需要幾秒。", "s3_wait": "計算中…",
        "k_mean": "每種學生平均能申請", "k_zero": "完全沒有可申請項目的比例", "k_le2": "只有 2 個以下的比例", "reg": "一般本國籍大學生：住在各縣市，平均能申請幾個", "grp": "哪些類型的學生能申請的最少（由少到多）",
        "ident": "有特殊身分（例如低收入戶、原住民）的影響", "inc": "家庭所得高低的影響", "foreign": "已在臺就學的外籍生、僑生、港澳生：大約能申請 {a:.1f} 到 {b:.1f} 個。數字小是假設「沒寫國籍限制的項目只給本國籍」，數字大是假設「沒寫就是人人可申請」，真實情況在兩者之間。",
        "lz_h": "取得機會的不平等（洛倫茲曲線與 Gini）", "lz_eq": "完全平等", "lz_cur": "實際（各類虛擬學生）", "lz_x": "學生類型累計比例（由能申請最少排起）", "lz_y": "可申請項目累計比例",
        "lz_g": "Gini 係數", "lz_say": "曲線離對角線越遠，代表「可申請的機會」越集中在少數類型的學生。這裡把每種虛擬學生當作一個人，Gini ＝ **{g:.2f}**；最少的那一半類型，合計只握有 **{h:.0f}%** 的申請機會。",
        "lz_warn": "⚠️ 這是示意，不是真實人口的 Gini：虛擬學生是我們列舉的各種組合，**沒有依各類學生的實際人數加權**，所以不能說「全台灣學生的不平等程度是這個數字」。它的用途是比較「機會分布有多不均」的概念，並看出哪些類型落在底部。",
        "group": "學生類型", "avg": "平均可申請幾個", "zero": "完全沒有的比例", "region": "縣市",
        "s4": "3. 一頁重點（政策簡報）", "brief_ai": "🤖 請 AI 寫成更好讀的簡報", "brief_fail": "AI 沒有回應。請檢查左側的金鑰與模型設定（和主頁同一組設定）。", "ai_need": "請先在左側貼上你的 AI 金鑰（例如 Gemini）並開啟「用 AI 產生申請計畫」；設定和主頁共用，貼一次就好。", "brief_warn": "⚠️ 這份簡報含有資料裡找不到的內容：{x}。請以上面的數字為準。",
        "brief_ok": "已核對：簡報裡的數字都出現在計算結果中。", "brief_dl": "下載簡報（Markdown 檔）", "model": "模型名稱", "today": "今天的日期", "need_run": "請先按上面的「開始計算」，下面的重點才會出現。",
        "says": "**重點整理**：在這 {n} 種虛擬學生裡，每種平均只能申請 **{m:.1f}** 個項目；有 **{z:.0f}%** 的學生完全沒有可申請的項目，**{l:.0f}%** 只有 2 個以下。能申請最少的類型是：{w}。",
    },
    "en": {
        "title": "Exclusion and Gap Analysis", "lang": "語言 / Language",
        "intro": "With so many scholarships, why do some students still find nothing? This page answers two questions from the database: **(1) what are the most common restrictions?** **(2) which kind of student can apply to the fewest programs?** All numbers are computed by code; the AI only helps classify and summarize.",
        "tldr": "**How to read**: Section 1 shows what blocks people most often; Section 2 shows who is worst off; Section 3 is a one-page summary you can reuse in a report.",
        "s1": "1. What are the most common restrictions?", "s1_note": "Both methods see exactly the same input (name, summary, manual-check conditions): the rule-based one uses keywords, the AI uses meaning.", "rules": "Rule-based", "ai": "AI",
        "ai_run": "🤖 Classify with AI (several seconds to tens of seconds each)", "ai_n": "How many to process this time", "ai_done": "Done: {n} programs, saved to ai_tags.json. There are now {m} AI-labelled programs.", "ai_fail": "The AI did not respond, so it stopped. Completed work is kept.",
        "count": "Count", "share": "Share", "type": "Exclusion type",
        "s2": "Advanced (optional): check classification accuracy", "s2_note": "{n} programs are drawn at random and you choose the correct tags. This gives the accuracy of the rules and of the AI, the evaluation numbers to report in your video.", "s2_need": "AI tags for these {n} programs are needed to compare; only the rule-based tags are available now.", "s2_pick": "Correct tags", "s2_submit": "Compute accuracy",
        "s2_res": "Against your human labels", "prec": "Precision", "rec": "Recall", "f1": "F1", "method": "Method", "s2_dl": "Download the check record (CSV)",
        "s3": "2. Who can apply to the fewest programs?", "s3_run": "Compute coverage gaps", "s3_note": "Matches {n} archetypal students (nationality/category, status, level, special category, registered residence, NTU or not, income) and counts the programs each can still apply for (open or with unknown dates).", "s3_wait": "Computing…",
        "k_mean": "Average programs per archetype", "k_zero": "Share with no program", "k_le2": "Share with two or fewer", "reg": "Ordinary Taiwanese undergraduate: average open programs by county/city", "grp": "Average open programs by nationality / status / level",
        "ident": "Effect of special categories (Taiwanese, non-NTU)", "inc": "Effect of household income (Taiwanese, non-NTU, no special category)", "foreign": "International, overseas Chinese and HK/Macau students already in Taiwan: {a:.1f} under the conservative assumption, {b:.1f} under the optimistic one (reality lies in between)",
        "lz_h": "Inequality of access (Lorenz curve and Gini)", "lz_eq": "Perfect equality", "lz_cur": "Actual (archetypal students)", "lz_x": "Cumulative share of student types (fewest options first)", "lz_y": "Cumulative share of open programs",
        "lz_g": "Gini coefficient", "lz_say": "The further the curve bows from the diagonal, the more access is concentrated in a few student types. Treating each archetype as one person, Gini = **{g:.2f}**; the bottom half of types together hold only **{h:.0f}%** of the access.",
        "lz_warn": "⚠️ Illustrative, not a population Gini: archetypes are combinations we enumerated and are **not weighted by how many real students each represents**, so this is not the inequality of all students in Taiwan. It shows how uneven access is and which types sit at the bottom.",
        "group": "Group", "avg": "Average programs", "zero": "Share with none", "region": "County/city",
        "s4": "3. One-page summary (policy brief)", "brief_ai": "🤖 Ask AI to write a policy brief", "brief_fail": "The AI did not respond. Check the API key, balance and model name in the sidebar.", "ai_need": "Paste your AI key (e.g. Gemini) in the sidebar and turn AI on first; the settings are shared with the main page.", "brief_warn": "⚠️ This brief contains items not found in the data: {x}. Rely on the numbers above.",
        "brief_ok": "Checked: every number in the brief appears in the computed results.", "brief_dl": "Download the brief (Markdown)", "model": "Model name", "today": "Today's date", "need_run": "Press “Compute coverage gaps” above first.",
        "says": "**Key takeaway**: across {n} imaginary students, each can apply to only **{m:.1f}** programs on average; **{z:.0f}%** have none and **{l:.0f}%** have two or fewer. The groups with the fewest: {w}.",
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
st.info(T["tldr"])

use_llm, model = ai_ui.sidebar(lang)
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
    if not use_llm:
        st.warning(T["ai_need"])
    else:
        bar = st.progress(0.0)
        done = G.run_ai_batch(resources, model, AI_PATH, limit=int(n_batch), progress=lambda p: bar.progress(min(p, 1.0)))
        ai_tags = G.load_tags(AI_PATH)
        if done:
            st.success(T["ai_done"].format(n=done, m=len(ai_tags)))
        else:
            st.error(T["ai_fail"] + ((" " + llm.LAST["error"]) if llm.LAST.get("error") else ""))

# ---------- 2. 人工抽樣核對 ----------
with st.expander(T["s2"]):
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
        st.session_state["gp_cache"] = (str(today), G.analyze(rows, rows_opt, resources), [r["n_now"] for r in rows])
cache = st.session_state.get("gp_cache")
if cache and len(cache) > 2 and cache[0] == str(today):
    a = cache[1]
    k1, k2, k3 = st.columns(3)
    k1.metric(T["k_mean"], f"{a['mean_now']:.1f}")
    k2.metric(T["k_zero"], f"{a['zero_share'] * 100:.1f}%")
    k3.metric(T["k_le2"], f"{a['le2_share'] * 100:.1f}%")
    worst = sorted(a["by_group"].items(), key=lambda kv: kv[1]["mean"])[:2]
    st.success(T["says"].format(n=f"{a['n']:,}", m=a["mean_now"], z=a["zero_share"] * 100, l=a["le2_share"] * 100,
                                w=("；" if zh else "; ").join(f"{(', ' if not zh else '、').join(k)}（{v['mean']:.1f}）" for k, v in worst)))
    vals = cache[2]
    st.subheader(T["lz_h"])
    lz = G.lorenz(vals, 50)
    st.line_chart(pd.DataFrame({T["lz_cur"]: [y * 100 for _, y in lz], T["lz_eq"]: [x * 100 for x, _ in lz]}, index=[round(x * 100) for x, _ in lz]))
    g1 = G.gini(vals)
    half = next(y for x, y in lz if x >= 0.5)
    st.caption(f"{T['lz_x']} → {T['lz_y']} (%)")
    st.metric(T["lz_g"], f"{g1:.2f}")
    st.markdown(T["lz_say"].format(g=g1, h=half * 100))
    st.warning(T["lz_warn"])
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
        if not use_llm:
            st.warning(T["ai_need"])
        else:
            with st.spinner("…"):
                txt, bad = G.brief_ai(tag_rows, a, lang, model)
            st.session_state["gp_brief_ai"] = (txt, bad)
    out = st.session_state.get("gp_brief_ai")
    if out:
        if out[0] is None:
            st.error(T["brief_fail"] + ((" " + llm.LAST["error"]) if llm.LAST.get("error") else ""))
        else:
            st.markdown(out[0])
            st.caption(T["brief_warn"].format(x=", ".join(out[1])) if out[1] else T["brief_ok"])
            brief = brief + "\n\n---\n\n" + out[0]
    st.download_button(T["brief_dl"], brief, file_name="policy_brief.md")
else:
    st.info(T["need_run"])
