import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import cliff as C  # noqa: E402
import status as S  # noqa: E402
from advisor import name_of  # noqa: E402

st.set_page_config(page_title="Welfare Cliff Simulator", page_icon="📉", layout="wide")

L = {
    "zh": {
        "title": "福利懸崖模擬器", "lang": "語言 / Language",
        "intro": "很多補助有「所得上限」：家庭年所得只要多一點點，整筆補助就消失，這叫**福利懸崖**。它等於對所得徵了很高的「隱含邊際稅率」，是公共經濟學討論福利設計的經典問題。這裡用你的條件，逐一計算家庭年所得從 0 到 300 萬時，你能領到多少，並模擬「逐步退場」的改革。",
        "no_profile": "你還沒有在主頁填寫條件，下面先用預設的學生（本國籍、臺大電機系大二、戶籍台北市）示範。回主頁填寫後再來，就會用你自己的條件。",
        "assump": "模擬假設", "hh": "家庭人數（用來換算「每人每月所得」門檻）", "closed": "包含目前已截止的項目（它們明年還會再開）",
        "width": "逐步退場的寬度（萬元；0 = 維持現行的一刀切）", "today": "今天的日期", "inc": "我的家庭年所得（萬元）",
        "chart": "家庭年所得與你能領到的金額（若獲選；名額有限）", "now": "現行制度（可兼領的全部，上限）", "single": "現行制度（只領最高一項）", "ref": "改革：逐步退場",
        "progs": "納入模擬的項目", "p_name": "項目", "p_limit": "所得上限（萬）", "p_amt": "預估年額（NT$）", "p_none": "（無所得上限）",
        "noamt": "有所得上限，但金額沒公布，所以沒有計入", "cliffs": "斷崖在哪裡", "c_thr": "門檻（萬）", "c_drop": "一次少領（NT$）", "c_rate": "隱含邊際稅率", "c_progs": "受影響項目",
        "c_none": "沒有懸崖。", "pos": "你在這個所得的位置", "keep": "還領得到", "next": "下一個懸崖：家庭年所得超過 {t:g} 萬時，會一次少領 NT$ {d:,.0f}（距離你還有 {g:g} 萬）。",
        "next_none": "再往上沒有更多懸崖了。", "stepmax": "家庭年所得每多 1 萬元，最多一次少領：現行 NT$ {a:,.0f}；改革後 NT$ {b:,.0f}。",
        "ai_btn": "🤖 請 AI 用白話說明", "ai_off": "AI 沒有回應。請確認 Ollama 已啟動且模型已下載。", "ai_warn": "⚠️ 這段說明含有資料裡找不到的內容：{x}。請以上面的表格為準。",
        "ai_ok": "已核對：說明裡的數字都出現在上面的計算結果中。", "limits": "**限制**：(1) 只有公告明確寫出所得上限的項目才會產生懸崖，目前共 {n} 個；(2) 低收入戶、中低收入戶證明本身也有所得門檻（依縣市與人口數而定），這裡沒有納入；(3) 金額是「若獲選」的上限，名額有限且需審查；(4) 所得上限指的是家庭所得，不同項目的所得認定方式可能不同。",
        "caveat_cur": "現行", "model": "Ollama 模型名稱",
    },
    "en": {
        "title": "Welfare Cliff Simulator", "lang": "語言 / Language",
        "intro": "Many aid programs have an **income ceiling**: earn a little more and the whole benefit disappears. This is a **welfare cliff**. It acts like a very high implicit marginal tax rate, a classic problem in public economics. Using your details, this page computes what you could receive at every household income from 0 to NT$3,000,000 and simulates a phase-out reform.",
        "no_profile": "You have not filled in your details on the main page yet, so this uses a default student (Taiwanese, NTU Electrical Engineering year 2, registered in Taipei). Fill in the main page first to use your own details.",
        "assump": "Simulation assumptions", "hh": "Household size (used to convert per-capita monthly income limits)", "closed": "Include programs that are currently closed (they reopen next year)",
        "width": "Phase-out width (NT$10,000 units; 0 = keep today's hard cutoff)", "today": "Today's date", "inc": "My household annual income (NT$10,000 units)",
        "chart": "Household income vs. what you could receive (if selected; places are limited)", "now": "Current rules (everything combinable, upper bound)", "single": "Current rules (only the largest one)", "ref": "Reform: phase-out",
        "progs": "Programs in the simulation", "p_name": "Program", "p_limit": "Income ceiling (10k)", "p_amt": "Estimated per year (NT$)", "p_none": "(no income ceiling)",
        "noamt": "Has an income ceiling but no published amount, so it is not counted", "cliffs": "Where the cliffs are", "c_thr": "Threshold (10k)", "c_drop": "Loss at once (NT$)", "c_rate": "Implicit marginal tax rate", "c_progs": "Programs affected",
        "c_none": "No cliffs.", "pos": "Where you stand at this income", "keep": "Still receivable", "next": "Next cliff: above NT${t:g}0,000 of household income you lose NT$ {d:,.0f} at once ({g:g} x NT$10,000 away from you).",
        "next_none": "There are no more cliffs above this.", "stepmax": "For each extra NT$10,000 of household income, the largest one-step loss is NT$ {a:,.0f} today and NT$ {b:,.0f} after the reform.",
        "ai_btn": "🤖 Ask AI to explain in plain words", "ai_off": "The AI did not respond. Check that Ollama is running and the model is downloaded.", "ai_warn": "⚠️ This explanation contains items not found in the data: {x}. Rely on the tables above.",
        "ai_ok": "Checked: every number in the explanation appears in the calculations above.", "limits": "**Limits**: (1) only programs whose notices state an income ceiling create cliffs; there are {n} right now; (2) low-income and middle-low-income certificates have their own income thresholds (by county and household size), which are not modelled; (3) amounts are upper bounds if you are selected, and places are limited; (4) ceilings refer to household income, and each program may define income differently.",
        "caveat_cur": "Current", "model": "Ollama model name",
    },
}
choice = st.radio(L["zh"]["lang"], ["中文", "English"], horizontal=True, key="cl_lang", index=0 if st.session_state.get("lang_saved", "zh") == "zh" else 1)
lang = "zh" if choice == "中文" else "en"
T = L[lang]
st.title(T["title"])
st.write(T["intro"])

DEFAULT = dict(nationality="本國籍", status="已在臺就學", level="大學", year="大二", major="理工", school="臺大", college="電機資訊學院", dept="電機工程學系",
               income="50 萬以下", region="台北市", identities=[])
profile = st.session_state.get("saved_profile")
if not profile:
    st.info(T["no_profile"])
    profile = DEFAULT
resources = json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))

with st.expander(T["assump"], expanded=True):
    c1, c2, c3 = st.columns(3)
    household = c1.slider(T["hh"], 1, 8, 4, key="cl_hh")
    width = c2.slider(T["width"], 0, 60, 20, key="cl_w")
    today = c3.date_input(T["today"], value=date.today(), key="cl_today")
    include_closed = st.checkbox(T["closed"], value=True, key="cl_closed")
model = st.sidebar.text_input(T["model"], value=st.session_state.get("model", "qwen2.5:7b"), key="cl_model")

annotated = [S.annotate(r, today) for r in resources]
rows, no_amount = C.candidates(annotated, profile, household, include_closed)
cl = C.cliffs(rows)
cur_pts, ref_pts = C.curve(rows, 0), C.curve(rows, width) if width > 0 else None
cur_max, ref_max = C.max_step_loss(cur_pts), (C.max_step_loss(ref_pts) if ref_pts else 0.0)

# ---------- 圖 ----------
import pandas as pd  # noqa: E402

st.subheader(T["chart"])
df = pd.DataFrame({T["now"]: [p["combined_hi"] for p in cur_pts], T["single"]: [p["single"] for p in cur_pts]}, index=[p["income"] for p in cur_pts])
if ref_pts:
    df[T["ref"]] = [p["combined_hi"] for p in ref_pts]
df.index.name = "NT$10,000" if lang == "en" else "家庭年所得（萬元）"
st.line_chart(df)
if ref_pts:
    st.caption(T["stepmax"].format(a=cur_max, b=ref_max))

# ---------- 懸崖表 ----------
st.subheader(T["cliffs"])
if cl:
    st.table([{T["c_thr"]: f"{c['threshold']:g}", T["c_drop"]: f"{c['drop']:,.0f}", T["c_rate"]: f"{c['rate'] * 100:,.0f}%",
               T["c_progs"]: ("、" if lang == "zh" else ", ").join(name_of(r, lang) for r in c["programs"])} for c in cl])
else:
    st.info(T["c_none"])
if no_amount:
    st.caption(T["noamt"] + "：" + ("、" if lang == "zh" else ", ").join(f"{name_of(x['r'], lang)}（{x['limit']:g}）" for x in no_amount))

# ---------- 位置 ----------
st.subheader(T["pos"])
inc = st.slider(T["inc"], 0, 300, 85, key="cl_inc")
pos = C.position(rows, inc, width)
st.markdown(f"**{T['keep']}**：NT$ {pos['total']['combined_hi']:,.0f}")
if pos["next"]:
    st.warning(T["next"].format(t=pos["next"]["threshold"], d=pos["next"]["drop"], g=pos["next"]["threshold"] - inc))
else:
    st.success(T["next_none"])

# ---------- 說明 ----------
st.markdown(C.template_text(cl, lang, household, width, cur_max, ref_max))
if st.button(T["ai_btn"], key="cl_ai"):
    with st.spinner("…"):
        txt, bad = C.explain(cl, rows, no_amount, width, cur_max, ref_max, household, lang, model)
    st.session_state["cl_ai_out"] = (txt, bad)
out = st.session_state.get("cl_ai_out")
if out:
    if out[0] is None:
        st.error(T["ai_off"])
    else:
        st.markdown(out[0])
        st.caption(T["ai_warn"].format(x=", ".join(out[1])) if out[1] else T["ai_ok"])

with st.expander(T["progs"]):
    st.table([{T["p_name"]: name_of(x["r"], lang), T["p_limit"]: f"{x['limit']:g}" if x["limit"] is not None else T["p_none"],
               T["p_amt"]: (f"{x['lo']:,.0f}" if x["lo"] == x["hi"] else f"{x['lo']:,.0f} – {x['hi']:,.0f}")} for x in rows])
st.caption(T["limits"].format(n=sum(1 for x in rows if x["limit"] is not None) + len(no_amount)))
