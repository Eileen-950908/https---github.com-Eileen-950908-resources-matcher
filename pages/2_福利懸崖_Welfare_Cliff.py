import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_ui  # noqa: E402
import cliff as C  # noqa: E402
import llm  # noqa: E402
import status as S  # noqa: E402
from advisor import name_of  # noqa: E402

st.set_page_config(page_title="Welfare Cliff Simulator", page_icon="📉", layout="wide")

L = {
    "zh": {
        "title": "福利懸崖模擬器", "lang": "語言 / Language",
        "intro": "很多補助規定「家庭年所得不能超過某個數字」。問題是：**只要超過一點點，整筆補助就全部沒了**。這就像走在路上突然踩空，所以叫「福利懸崖」。這個頁面用你的條件，算出家庭年所得從 0 到 300 萬時，你最多能領多少，並看看「慢慢減少，而不是一刀切」會不會比較公平。",
        "tldr": "**一句話看懂**：多賺 1 萬元，有時不只是沒有多拿，反而會少拿好幾萬。下面四步帶你看：① 填你家的所得，看多賺會少拿多少 ② 圖上哪裡掉下去 ③ 懸崖清單 ④ 如果補助慢慢減少會怎樣。",
        "no_profile": "你還沒有在主頁填寫條件，下面先用一位示範學生（本國籍、臺大電機系大二、戶籍台北市）。回主頁填寫後再來，就會用你自己的條件。",
        "assump": "設定（不確定就維持預設）", "hh": "家庭人數（有些補助用「每人每月所得」算，需要這個）", "closed": "也算進目前已截止的項目（它們明年還會再開）",
        "width": "改成「慢慢減少」要用多寬的範圍（萬元；0 = 維持現在的一刀切）", "today": "今天的日期", "inc": "拖拉看看：我的家庭年所得（萬元）",
        "chart": "① 家庭年所得越高，你最多能領多少？（曲線往下掉的地方就是懸崖）", "now": "現在的規定（所有可兼領的加總，最多）", "single": "現在的規定（只領最高的一項）", "ref": "如果改成慢慢減少",
        "progs": "有哪些補助被算進來", "p_name": "項目", "p_limit": "所得上限（萬）", "p_amt": "預估年額（NT$）", "p_none": "（無所得上限）",
        "mt_h": "隱含邊際稅率：多賺 1 萬元，補助少拿多少？", "mt_y": "隱含邊際稅率（%）", "mt_say": "稅率的算法：（多賺 1 萬元時少掉的補助）÷ 1 萬元。超過 100% 代表**多賺 1 元反而少拿超過 1 元**。在目前規則下，最高的一步是 **{m:.0f}%**（所得 {i} 萬元附近）。這是把每項補助「若符合就拿滿」算進去的上限，不是預測。", "mt_none": "目前規則下沒有任何一步會讓補助減少。", "noamt": "有所得上限，但金額沒公布，所以沒有計入", "cliffs": "② 懸崖在哪裡？", "c_thr": "所得超過（萬元）", "c_drop": "一次少拿（NT$）", "c_rate": "等於多賺 1 萬被扣", "c_progs": "會消失的補助",
        "c_none": "沒有懸崖。", "pos": "③ 你家現在站在哪？", "keep": "以這個所得，最多還能領", "next": "再往上一步就是懸崖：家庭年所得超過 {t:g} 萬，會一次少拿 NT$ {d:,.0f}（距離你家還有 {g:g} 萬）。",
        "next_none": "再往上沒有更多懸崖了。", "stepmax": "家庭年所得多 1 萬元，最多一次少拿的錢：現在 NT$ {a:,.0f}；改成慢慢減少後 NT$ {b:,.0f}。",
        "ai_btn": "🤖 請 AI 用白話說明", "ai_off": "AI 沒有回應。請檢查左側的金鑰與模型設定（和主頁同一組設定）。", "ai_need": "請先在左側貼上你的 AI 金鑰（例如 Gemini）並開啟「用 AI 產生申請計畫」；設定和主頁共用，貼一次就好。", "ai_warn": "⚠️ 這段說明含有資料裡找不到的內容：{x}。請以上面的表格為準。",
        "ai_ok": "已核對：說明裡的數字都出現在上面的計算結果中。", "limits": "**要注意**：(1) 只有公告明確寫出所得上限的補助才會有懸崖，目前有 {n} 個；(2) 低收入戶、中低收入戶的證明本身也有所得門檻（依縣市與人口數而定），這裡沒有算進去；(3) 金額是「如果獲選」的最高數字，名額有限、還要審查，不保證拿得到；(4) 所得是指「家庭所得」，每個補助的算法可能不同。",
        "caveat_cur": "現行", "model": "模型名稱",
        "s1": "① 先填你家的情況", "extra": "如果家人多賺（萬元／年）", "m_now": "現在最多可領", "m_after": "多賺之後最多可領", "m_diff": "差額",
        "lost_msg": "⚠️ 家庭年所得從 **{a:g} 萬**增加到 **{b:g} 萬**（多 {x:g} 萬），你會少拿 **NT$ {d:,.0f}**。會消失的補助：{names}", "safe_msg": "✅ 家庭年所得從 {a:g} 萬增加到 {b:g} 萬，不會跨過任何懸崖，最多可領的金額沒有減少。",
        "s2": "② 看圖：哪裡會掉下去", "mine": "你現在", "mine_after": "多賺之後", "s3": "③ 懸崖清單（白話版）", "s4": "④ 如果改成慢慢減少", "adv": "進階：隱含邊際稅率、完整表格與限制",
        "pick_note": "這個頁面用的條件來自主頁（沒填就用示範學生）。金額是「如果獲選」的最高數字，不保證拿得到。",
    },
    "en": {
        "title": "Welfare Cliff Simulator", "lang": "語言 / Language",
        "intro": "Many aid programs say household income must stay under a limit. The catch: **go just over it and the whole benefit disappears**, like stepping off a cliff. Using your details, this page shows the most you could receive at each household income from 0 to NT$3,000,000, and what would change if aid faded out gradually instead.",
        "tldr": "**In one line**: earning NT$10,000 more can sometimes cost you tens of thousands. Four steps: (1) enter your household income and see what extra earnings cost, (2) where the curve drops, (3) the cliff list, (4) what a gradual fade-out would do.",
        "no_profile": "You have not filled in your details on the main page yet, so this uses a default student (Taiwanese, NTU Electrical Engineering year 2, registered in Taipei). Fill in the main page first to use your own details.",
        "assump": "Simulation assumptions", "hh": "Household size (used to convert per-capita monthly income limits)", "closed": "Include programs that are currently closed (they reopen next year)",
        "width": "Phase-out width (NT$10,000 units; 0 = keep today's hard cutoff)", "today": "Today's date", "inc": "My household annual income (NT$10,000 units)",
        "chart": "Household income vs. what you could receive (if selected; places are limited)", "now": "Current rules (everything combinable, upper bound)", "single": "Current rules (only the largest one)", "ref": "Reform: phase-out",
        "progs": "Programs in the simulation", "p_name": "Program", "p_limit": "Income ceiling (10k)", "p_amt": "Estimated per year (NT$)", "p_none": "(no income ceiling)",
        "mt_h": "Implicit marginal tax rate: what an extra NT$10,000 of income costs in aid", "mt_y": "Implicit marginal tax rate (%)", "mt_say": "Rate = (aid lost when income rises by NT$10,000) ÷ NT$10,000. Above 100% means **earning one more dollar leaves you with less than before**. Under current rules the highest single step is **{m:.0f}%** (near NT${i}0,000). This counts each program at its full amount if you are selected, so it is an upper bound, not a forecast.", "mt_none": "Under current rules no step reduces aid.", "noamt": "Has an income ceiling but no published amount, so it is not counted", "cliffs": "Where the cliffs are", "c_thr": "Threshold (10k)", "c_drop": "Loss at once (NT$)", "c_rate": "Implicit marginal tax rate", "c_progs": "Programs affected",
        "c_none": "No cliffs.", "pos": "Where you stand at this income", "keep": "Still receivable", "next": "Next cliff: above NT${t:g}0,000 of household income you lose NT$ {d:,.0f} at once ({g:g} x NT$10,000 away from you).",
        "next_none": "There are no more cliffs above this.", "stepmax": "For each extra NT$10,000 of household income, the largest one-step loss is NT$ {a:,.0f} today and NT$ {b:,.0f} after the reform.",
        "ai_btn": "🤖 Ask AI to explain in plain words", "ai_off": "The AI did not respond. Check the API key, balance and model name in the sidebar.", "ai_need": "Paste your AI key (e.g. Gemini) in the sidebar and turn AI on first; the settings are shared with the main page.", "ai_warn": "⚠️ This explanation contains items not found in the data: {x}. Rely on the tables above.",
        "ai_ok": "Checked: every number in the explanation appears in the calculations above.", "limits": "**Limits**: (1) only programs whose notices state an income ceiling create cliffs; there are {n} right now; (2) low-income and middle-low-income certificates have their own income thresholds (by county and household size), which are not modelled; (3) amounts are upper bounds if you are selected, and places are limited; (4) ceilings refer to household income, and each program may define income differently.",
        "caveat_cur": "Current", "model": "Model name",
        "s1": "1. Tell us about your household", "extra": "If the family earns more (NT$10,000 per year)", "m_now": "Most you could receive now", "m_after": "Most after earning more", "m_diff": "Difference",
        "lost_msg": "⚠️ Household income rises from **NT${a:g}0,000** to **NT${b:g}0,000** (+{x:g} x NT$10,000), and you lose **NT$ {d:,.0f}**. Aid that disappears: {names}", "safe_msg": "✅ Going from NT${a:g}0,000 to NT${b:g}0,000 crosses no cliff, so the most you could receive does not fall.",
        "s2": "2. The chart: where you fall off", "mine": "You now", "mine_after": "After earning more", "s3": "3. The cliffs in plain words", "s4": "4. If aid faded out gradually", "adv": "Advanced: implicit marginal tax rate, full table and limits",
        "pick_note": "This page uses the details from the main page (or the default student). Amounts are upper bounds if selected, not guaranteed.",
    },
}
choice = st.radio(L["zh"]["lang"], ["中文", "English"], horizontal=True, key="cl_lang", index=0 if st.session_state.get("lang_saved", "zh") == "zh" else 1)
lang = "zh" if choice == "中文" else "en"
T = L[lang]
st.title(T["title"])
st.write(T["intro"])
st.info(T["tldr"])

DEFAULT = dict(nationality="本國籍", status="已在臺就學", level="大學", year="大二", major="理工", school="臺大", college="電機資訊學院", dept="電機工程學系",
               income="50 萬以下", region="台北市", identities=[])
profile = st.session_state.get("saved_profile")
if not profile:
    st.info(T["no_profile"])
    profile = DEFAULT
resources = json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))

with st.expander(T["assump"], expanded=False):
    c1, c2, c3 = st.columns(3)
    household = c1.slider(T["hh"], 1, 8, 4, key="cl_hh")
    width = c2.slider(T["width"], 0, 60, 20, key="cl_w")
    today = c3.date_input(T["today"], value=date.today(), key="cl_today")
    include_closed = st.checkbox(T["closed"], value=True, key="cl_closed")
use_llm, model = ai_ui.sidebar(lang)

annotated = [S.annotate(r, today) for r in resources]
rows, no_amount = C.candidates(annotated, profile, household, include_closed)
cl = C.cliffs(rows)
cur_pts, ref_pts = C.curve(rows, 0), C.curve(rows, width) if width > 0 else None
cur_max, ref_max = C.max_step_loss(cur_pts), (C.max_step_loss(ref_pts) if ref_pts else 0.0)

# ---------- ① 你家的情況 ----------
import pandas as pd  # noqa: E402
import gaps as _G  # noqa: E402

st.caption(T["pick_note"])
st.subheader(T["s1"])
q1, q2 = st.columns(2)
inc = q1.slider(T["inc"], 0, 300, 85, key="cl_inc")
extra = q2.slider(T["extra"], 1, 60, 5, key="cl_extra")
inc2 = min(300, inc + extra)
pos0, pos1 = C.position(rows, inc, 0), C.position(rows, inc2, 0)
t0, t1 = pos0["total"]["combined_hi"], pos1["total"]["combined_hi"]
m1, m2, m3 = st.columns(3)
m1.metric(T["m_now"], f"NT$ {t0:,.0f}")
m2.metric(T["m_after"], f"NT$ {t1:,.0f}")
m3.metric(T["m_diff"], f"NT$ {t1 - t0:,.0f}", delta=f"{t1 - t0:,.0f}", delta_color="inverse" if t1 - t0 < 0 else "off")
_sep = "、" if lang == "zh" else ", "
if t1 < t0:
    _lost = [x["r"] for x in pos0["keep"] if x not in pos1["keep"]]
    st.error(T["lost_msg"].format(a=inc, b=inc2, x=inc2 - inc, d=t0 - t1, names=_sep.join(name_of(r, lang) for r in _lost) or "—"))
else:
    st.success(T["safe_msg"].format(a=inc, b=inc2))

# ---------- ② 圖 ----------
st.subheader(T["s2"])
_idx = [p["income"] for p in cur_pts]
df = pd.DataFrame({T["now"]: [p["combined_hi"] for p in cur_pts]}, index=_idx)
if ref_pts:
    df[T["ref"]] = [p["combined_hi"] for p in ref_pts]
_xl = "NT$10,000" if lang == "en" else "家庭年所得（萬元）"
df.index.name = _xl
try:
    import altair as alt
    _long = df.reset_index().melt(_xl, var_name="line", value_name="NT$")
    _base = alt.Chart(_long).mark_line(interpolate="step-after").encode(
        x=alt.X(_xl + ":Q"), y=alt.Y("NT$:Q"), color=alt.Color("line:N", legend=alt.Legend(orient="bottom", title=None)))
    _marks = alt.Chart(pd.DataFrame({_xl: [inc, inc2], "label": [T["mine"], T["mine_after"]]})).mark_rule(strokeDash=[5, 4]).encode(
        x=alt.X(_xl + ":Q"), color=alt.value("#888"), tooltip=["label:N"])
    st.altair_chart(_base + _marks, use_container_width=True)
except Exception:
    st.line_chart(df)
st.caption(f"{T['mine']}：{inc:g}　→　{T['mine_after']}：{inc2:g}")

# ---------- ③ 懸崖（白話） ----------
st.subheader(T["s3"])
st.markdown(C.template_text(cl, lang, household, 0, cur_max, ref_max))

# ---------- ④ 慢慢減少 ----------
if ref_pts:
    st.subheader(T["s4"])
    st.markdown(T["stepmax"].format(a=cur_max, b=ref_max))

# ---------- 進階 ----------
with st.expander(T["adv"]):
    st.markdown("**" + T["mt_h"] + "**")
    _mt_cur = _G.implicit_marginal_rates(cur_pts)
    _mt = pd.DataFrame({T["now"]: [r * 100 for _, r in _mt_cur]}, index=[i for i, _ in _mt_cur])
    if ref_pts:
        _mt[T["ref"]] = [r * 100 for _, r in _G.implicit_marginal_rates(ref_pts)]
    _mt.index.name = _xl
    st.line_chart(_mt)
    _i, _m = max(_mt_cur, key=lambda x: x[1])
    st.markdown(T["mt_say"].format(m=_m * 100, i=_i) if _m > 0 else T["mt_none"])
    if cl:
        st.table([{T["c_thr"]: f"{c['threshold']:g}", T["c_drop"]: f"{c['drop']:,.0f}", T["c_rate"]: f"{c['rate'] * 100:,.0f}%",
                   T["c_progs"]: _sep.join(name_of(r, lang) for r in c["programs"])} for c in cl])
    else:
        st.info(T["c_none"])
    if no_amount:
        st.caption(T["noamt"] + "：" + _sep.join(f"{name_of(x['r'], lang)}（{x['limit']:g}）" for x in no_amount))

# ---------- 說明 ----------
if st.button(T["ai_btn"], key="cl_ai"):
    if not use_llm:
        st.warning(T["ai_need"])
    else:
        with st.spinner("…"):
            txt, bad = C.explain(cl, rows, no_amount, width, cur_max, ref_max, household, lang, model)
        st.session_state["cl_ai_out"] = (txt, bad)
out = st.session_state.get("cl_ai_out")
if out:
    if out[0] is None:
        st.error(T["ai_off"] + ((" " + llm.LAST["error"]) if llm.LAST.get("error") else ""))
    else:
        st.markdown(out[0])
        st.caption(T["ai_warn"].format(x=", ".join(out[1])) if out[1] else T["ai_ok"])

with st.expander(T["progs"]):
    st.table([{T["p_name"]: name_of(x["r"], lang), T["p_limit"]: f"{x['limit']:g}" if x["limit"] is not None else T["p_none"],
               T["p_amt"]: (f"{x['lo']:,.0f}" if x["lo"] == x["hi"] else f"{x['lo']:,.0f} – {x['hi']:,.0f}")} for x in rows])
st.caption(T["limits"].format(n=sum(1 for x in rows if x["limit"] is not None) + len(no_amount)))
