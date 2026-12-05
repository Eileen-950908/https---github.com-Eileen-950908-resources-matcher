import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import ai_ui  # noqa: E402
import llm  # noqa: E402

st.set_page_config(page_title="How it works", page_icon="⚙️", layout="wide")

FLOW = """digraph G {
  rankdir=LR; bgcolor="transparent"; node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#888888"]; edge [color="#888888"];
  U [label="__U__", fillcolor="#f2f2f2"];
  R [label="__R__", fillcolor="#dbeafe"];
  D [label="__D__", fillcolor="#dbeafe"];
  A [label="__A__", fillcolor="#fde9c9"];
  C [label="__C__", fillcolor="#dbeafe"];
  O [label="__O__", fillcolor="#f2f2f2"];
  U -> R -> D -> A -> C -> O;
}"""

L = {
    "zh": {
        "lang": "語言 / Language", "title": "怎麼運作：流程、模型、速度與成本",
        "intro": "這一頁老實說明系統裡 AI 做什麼、不做什麼，以及目前用量。藍色是程式（規則），橘色才是 AI。用量數字是這個網站啟動以來累計的（重啟會歸零），只記次數、秒數和 token 數，不記任何人問了什麼。",
        "s0": "1. 一次查詢的流程", "flow": ("你的條件", "規則比對\n（程式）", "日期狀態與金額\n（程式）", "AI 用白話整理\n（只看上一步的結果）", "查核回答\n（程式）", "顯示結果與來源"),
        "s0n": "AI 只出現在中間一格，而且只能用前面程式算好的資料。沒有 AI（或 AI 失敗）時，會直接顯示內建範本，功能不會壞。",
        "s1": "2. 哪些事由程式做、哪些交給 AI",
        "rows": [("判斷符不符合、算金額、算截止日、算斷崖與基尼係數", "程式（規則）", "不用 AI：答案要可驗證，錯一個日期就會害人錯過申請"),
                 ("一句話填表、摘要、申請計畫、斷崖與缺口的白話說明", "AI（可選）", "沒有 AI 時改用規則和關鍵字，功能不會壞"),
                 ("問答", "資料檢索 ＋ AI 整理", "先由程式選出你符合的項目當唯一資料來源，AI 只能根據這些回答"),
                 ("回答查核", "程式", "回答裡的網址、日期、金額若不在提供的資料裡，會被標出來")],
        "cols": ("工作", "誰做", "為什麼"),
        "s2": "3. 系統裡的 AI 呼叫（共 8 種）",
        "calls_cols": ("用途", "AI 拿到什麼", "怎麼防止亂說"),
        "calls_rows": [("自然語言填個人資料表", "學生自己寫的一段話", "只能填允許清單裡的值；沒寫的欄位填空白，程式再驗證一次"),
                       ("申請計畫", "程式算好的符合項目、文件、日期狀態", "標題固定；全部用中文；禁止自己算金額；已截止的不得建議立即申請"),
                       ("問答", "只含你符合的項目", "不知道就說沒有這項資訊；事後比對網址、日期、金額是否出現在資料中"),
                       ("限制條件分類（排除缺口）", "單一獎學金的條文", "只能從封閉標籤清單選；沒寫就不選"),
                       ("政策建議簡報（排除缺口）", "程式統計好的數字", "只能引用 JSON 的數字；必須聲明原型未加權、資料庫不完整"),
                       ("福利斷崖白話說明", "程式算好的斷崖與邊際稅率", "不得建議隱藏或降低所得"),
                       ("「再差一個條件」說明", "程式算好的差一個條件清單", "不得建議不實申報"),
                       ("預先產生的摘要與 FAQ", "單一項目的事實欄位", "離線一次產生，使用者開頁面時不用即時呼叫")],
        "s3": "4. 為什麼用小而快的模型",
        "model": ["目前預設模型：**{m}**（Google Gemini 的輕量版）。你也可以在左側貼自己的金鑰並改模型名稱。",
                  "原因：每次呼叫都是「把已經算好的資料改寫成白話」，需要的是快和便宜，不是強推理。判斷對不對由程式負責，所以不需要大模型來保證正確。",
                  "推理程度設為低，換取更快的回應；溫度設低，讓同樣輸入的輸出穩定。",
                  "**我們沒有做的事**：沒有拿不同模型比較準確度，也沒有系統性的錯誤率測試。上面是設計理由，不是實驗結果。"],
        "s4": "5. 目前用量", "calls": "AI 呼叫次數", "hits": "快取命中率", "lat": "平均回應秒數（實際打 API 的）", "err": "失敗次數",
        "tok": "平均每次 token（輸入／輸出）", "none": "還沒有任何 AI 呼叫。到主頁開啟 AI 問一個問題後再回來看。",
        "no_usage": "此服務沒有回傳 token 數，無法估算費用。",
        "s5": "6. 費用估算", "cost_note": "價格請自己填（單位：美元／每百萬 token，請看你所用服務目前的官方定價）。我不預設任何價格，因為價格會變。",
        "pin": "輸入價格", "pout": "輸出價格", "est": "累計估計費用（美元）", "per": "平均每次呼叫（美元）",
        "s6": "7. 延遲與費用怎麼控制", "ctl": ["相同問題直接用快取，不重複呼叫", "站長共用金鑰有每位訪客、每分鐘、每日三道上限", "推理程度調低，換取更快回應", "遇到速率限制只重試一次，不無限重試", "會重複的內容（摘要、FAQ）離線預先產生"],
        "s7": "8. AI 回答怎麼標出依據", "cite": "問答完成後，回答下方會列出「這個回答提到的資料」（程式比對回答裡出現的項目名稱與網址，不是 AI 自己說的），同時保留「數字／日期已與資料核對」的查核提示。",
        "s8": "9. 已知限制", "lim": ["資料庫約一半是轉載或彙整網站，版本年份可能較舊，金額與日期請以原公告為準", "縣市層級的資料偏少，離島與偏鄉可能找不到資源", "沒有實際領取率的資料，金額是「如果獲選」的上限", "AI 的說明品質沒有經過系統性評測"],
    },
    "en": {
        "lang": "語言 / Language", "title": "How it works: flow, model, latency and cost",
        "intro": "An honest account of what the AI does here and what it costs. Blue boxes are code (rules); only the orange one is AI. Usage numbers are cumulative since this server started (they reset on restart) and count only calls, seconds and tokens, never what anyone asked.",
        "s0": "1. The flow of one query", "flow": ("Your details", "Rule matching\n(code)", "Dates and amounts\n(code)", "AI writes it up in plain words\n(sees only the previous step)", "Answer check\n(code)", "Results and sources"),
        "s0n": "The AI appears only in the middle box, and it can use only data the code has already computed. With no AI (or if it fails) the built-in template is shown, so nothing breaks.",
        "s1": "2. What code does and what the AI does",
        "rows": [("Eligibility, amounts, deadlines, cliffs and the Gini coefficient", "Code (rules)", "No AI: answers must be verifiable; one wrong date can make someone miss a deadline"),
                 ("Fill-the-form sentence, summaries, plans, plain-words explanations of cliffs and gaps", "AI (optional)", "Without AI the app falls back to rules and keywords"),
                 ("Q&A", "Retrieval + AI wording", "Code selects the student's matches as the only source; the AI may answer only from them"),
                 ("Answer check", "Code", "URLs, dates and amounts not present in the supplied data are flagged")],
        "cols": ("Task", "Done by", "Why"),
        "s2": "3. The AI calls in the system (8 kinds)",
        "calls_cols": ("Purpose", "What the AI receives", "How it is kept from making things up"),
        "calls_rows": [("Fill the profile from free text", "The student's own paragraph", "Only values from an allowed list; blank if not stated; validated again by code"),
                       ("Application plan", "Matches, documents and date status computed by code", "Fixed headings; no arithmetic; closed programs never suggested for immediate application"),
                       ("Q&A", "Only the student's matches", "Says so if the data lacks the answer; URLs, dates and amounts are checked against the data afterwards"),
                       ("Restriction tagging (Exclusion Gaps)", "The text of one scholarship", "Only from a closed tag list; none if not stated"),
                       ("Policy brief (Exclusion Gaps)", "Numbers computed by code", "Quote only the JSON numbers; must state that archetypes are unweighted and the database incomplete"),
                       ("Welfare cliff explanation", "Cliffs and marginal rates computed by code", "Never advises hiding or lowering income"),
                       ("“One condition away” explanation", "The list computed by code", "Never advises misrepresenting facts"),
                       ("Pre-generated summaries and FAQ", "Fact fields of one program", "Generated once offline, so no live call when a page opens")],
        "s3": "4. Why a small, fast model",
        "model": ["Default model: **{m}** (a lightweight Google Gemini model). You can paste your own key and change the model name in the sidebar.",
                  "Why: every call rewrites already-computed data in plain words, which needs speed and low cost, not deep reasoning. Correctness is the code's job, so a large model is not needed to guarantee it.",
                  "Reasoning effort is set low for faster replies, and temperature is low so the same input gives stable output.",
                  "**What we did not do**: we did not compare models on accuracy or run a systematic error-rate test. The above is design rationale, not experimental results."],
        "s4": "5. Usage so far", "calls": "AI calls", "hits": "Cache hit rate", "lat": "Avg latency (s, real API calls)", "err": "Failures",
        "tok": "Avg tokens per call (in / out)", "none": "No AI calls yet. Ask a question on the main page with AI on, then come back.",
        "no_usage": "The provider returned no token counts, so cost cannot be estimated.",
        "s5": "6. Cost estimate", "cost_note": "Enter prices yourself (USD per million tokens, from your provider's current price list). No default price is assumed because prices change.",
        "pin": "Input price", "pout": "Output price", "est": "Estimated total cost (USD)", "per": "Avg per API call (USD)",
        "s6": "7. How latency and cost are controlled", "ctl": ["Identical questions are served from cache", "The owner's shared key has per-visitor, per-minute and per-day caps", "Low reasoning effort for faster replies", "Only one retry on rate limits", "Repeated content (summaries, FAQ) is generated offline"],
        "s7": "8. How answers show their basis", "cite": "After each answer the app lists “Entries this answer refers to” (matched by code from names and URLs in the answer, not self-reported by the AI) and keeps the number/date verification note.",
        "s8": "9. Known limits", "lim": ["About half of the database is reposts or aggregators whose version year may be old; check amounts and dates against the original announcement", "County-level data is thin, so remote areas and outlying islands may find nothing", "There is no actual take-up data; amounts are upper bounds if selected", "The quality of the AI's wording has not been systematically evaluated"],
    },
}
choice = st.radio("語言 / Language", ["繁體中文", "English"], horizontal=True, key="hiw_lang", index=0 if st.session_state.get("lang_saved", "zh") == "zh" else 1)
lang = "zh" if choice == "繁體中文" else "en"
T = L[lang]
ai_ui.sidebar(lang)
st.title(T["title"])
st.write(T["intro"])

st.subheader(T["s0"])
_dot = FLOW
for k, v in zip("URDACO", T["flow"]):
    _dot = _dot.replace(f"__{k}__", v.replace("\n", "\\n"))
try:
    st.graphviz_chart(_dot, use_container_width=True)
except Exception:
    st.markdown(" → ".join(x.replace("\n", " ") for x in T["flow"]))
st.caption(T["s0n"])

st.subheader(T["s1"])
st.table([dict(zip(T["cols"], r)) for r in T["rows"]])

st.subheader(T["s2"])
st.table([dict(zip(T["calls_cols"], r)) for r in T["calls_rows"]])

st.subheader(T["s3"])
_m = llm.PROVIDERS["gemini"]["model"]
for x in T["model"]:
    st.markdown("- " + x.format(m=_m) if "{m}" in x else "- " + x)

st.subheader(T["s4"])
S = dict(llm.STATS)
if not S["calls"]:
    st.info(T["none"])
else:
    api = S["api_calls"]
    c = st.columns(5)
    c[0].metric(T["calls"], S["calls"])
    c[1].metric(T["hits"], f"{S['cache_hits'] / S['calls']:.0%}")
    c[2].metric(T["lat"], f"{S['seconds'] / api:.1f}" if api else "—")
    c[3].metric(T["tok"], f"{S['prompt_tokens'] / api:.0f} / {S['completion_tokens'] / api:.0f}" if api and (S["prompt_tokens"] or S["completion_tokens"]) else "—")
    c[4].metric(T["err"], S["errors"])
    st.subheader(T["s5"])
    st.caption(T["cost_note"])
    if not (S["prompt_tokens"] or S["completion_tokens"]):
        st.warning(T["no_usage"])
    else:
        p1, p2 = st.columns(2)
        pin = p1.number_input(T["pin"], min_value=0.0, value=0.0, step=0.01, key="hiw_pin")
        pout = p2.number_input(T["pout"], min_value=0.0, value=0.0, step=0.01, key="hiw_pout")
        total = (S["prompt_tokens"] * pin + S["completion_tokens"] * pout) / 1e6
        m = st.columns(2)
        m[0].metric(T["est"], f"{total:.4f}")
        m[1].metric(T["per"], f"{total / api:.5f}" if api else "—")

st.subheader(T["s6"])
for x in T["ctl"]:
    st.markdown(f"- {x}")
st.subheader(T["s7"])
st.write(T["cite"])
st.subheader(T["s8"])
for x in T["lim"]:
    st.markdown(f"- {x}")
