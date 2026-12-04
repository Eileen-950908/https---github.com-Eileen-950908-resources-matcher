"""側邊欄的 AI 設定。預設用站長放在 Streamlit Secrets 的免費 Gemini 金鑰，訪客什麼都不用做；
想要不受限制的人可以展開「使用我自己的金鑰」貼上 Gemini 或 OpenAI 金鑰。
金鑰來源（依序）：
  1. 訪客自己貼上的金鑰（只存在這個工作階段的記憶體，不寫入任何檔案）
  2. Secrets 的 GEMINI_API_KEY（或 OPENAI_API_KEY、或 LLM_API_KEY + LLM_API_BASE）作為共用金鑰，有次數上限
程式碼裡完全沒有任何金鑰。"""
import streamlit as st

import llm

DEFAULT_MODEL = ""   # 空字串 = 使用該服務的預設模型（llm.PROVIDERS）
TXT = {
    "zh": {
        "title": "🤖 AI 設定", "own": "使用我自己的金鑰（選填）", "prov": "服務", "key": "你的 API 金鑰",
        "key_help": "Gemini：到 aistudio.google.com/apikey 免費建立。OpenAI：platform.openai.com/api-keys（ChatGPT 訂閱不含 API 額度）。金鑰只存在這個瀏覽器工作階段的記憶體，不會寫入檔案。",
        "base": "API 網址（相容 OpenAI 格式）",
        "none": "目前沒有可用的 AI，會顯示內建的備用結果。", "user": "✅ 使用你自己的金鑰（{p}）",
        "shared": "ℹ️ 使用網站提供的免費 AI（Google Gemini）。你這次還剩 {r} 次；全站每日有上限，用完會自動改用內建結果。",
        "model": "模型名稱（留空＝預設）", "load": "載入可用模型", "loaded": "已載入 {n} 個模型。", "load_fail": "載入失敗：{e}",
        "toggle": "用 AI 產生申請計畫", "test": "測試 AI 連線", "ok": "✅ 連線成功，用了 {s:.1f} 秒。", "fail": "❌ 連線失敗：{e}",
        "privacy": "開啟 AI 後，你輸入的描述與比對結果會傳給 {p}。使用免費額度時，Google 可能用這些內容改進其產品，請不要填寫姓名、身分證字號等個人資料。你自己的金鑰會傳到執行這個網頁的伺服器，本程式不會儲存或記錄它；建議用有花費上限的金鑰，用完後刪除。",
    },
    "en": {
        "title": "🤖 AI settings", "own": "Use my own key (optional)", "prov": "Provider", "key": "Your API key",
        "key_help": "Gemini: create one free at aistudio.google.com/apikey. OpenAI: platform.openai.com/api-keys (a ChatGPT subscription has no API credit). The key lives only in this browser session's memory and is never written to a file.",
        "base": "API base URL (OpenAI-compatible)",
        "none": "No AI is available right now, so built-in results are shown.", "user": "✅ Using your own key ({p})",
        "shared": "ℹ️ Using the site's free AI (Google Gemini). You have {r} calls left this visit; there is also a site-wide daily cap, after which built-in results are shown.",
        "model": "Model name (blank = default)", "load": "Load available models", "loaded": "Loaded {n} models.", "load_fail": "Could not load: {e}",
        "toggle": "Use AI to write my application plan", "test": "Test AI connection", "ok": "✅ Connected in {s:.1f} s.", "fail": "❌ Connection failed: {e}",
        "privacy": "When AI is on, what you type and your matches are sent to {p}. On free tiers Google may use inputs to improve its products, so do not enter names, ID numbers or other personal data. Your own key is sent to the server running this page; this program does not store or log it. Use a key with a spending limit and delete it when done.",
    },
}


def _secret(name, default=None):
    try:
        return st.secrets.get(name, default)
    except Exception:  # 沒有 secrets 檔時 Streamlit 會丟例外
        return default


def _shared():
    """站長的共用金鑰設定：回傳 (金鑰, provider, base)；沒有則 ('', None, None)。"""
    for name, prov in (("GEMINI_API_KEY", "gemini"), ("OPENAI_API_KEY", "openai")):
        v = _secret(name)
        if v:
            return str(v).strip(), prov, None
    v = _secret("LLM_API_KEY")
    if v:
        return str(v).strip(), "custom", _secret("LLM_API_BASE")
    return "", None, None


def resolve():
    """回傳 (金鑰, 來源, provider, base)。來源是 'user'、'shared' 或 None。"""
    user = (st.session_state.get("api_key_saved") or "").strip()
    if user:
        return user, "user", st.session_state.get("provider_saved", "gemini"), st.session_state.get("base_saved") or None
    key, prov, base = _shared()
    if key:
        return key, "shared", prov, base
    return "", None, None, None


def apply():
    """每次執行頁面（以及每個 callback）都要呼叫：把這位使用者的金鑰設到 llm 模組。回傳 (金鑰, 來源)。"""
    llm.configure_limits(daily=_secret("SHARED_DAILY_LIMIT"), per_minute=_secret("SHARED_PER_MINUTE"))
    key, src, prov, base = resolve()
    try:
        cap = int(_secret("SHARED_KEY_MAX_CALLS", 20))
    except Exception:
        cap = 20
    budget = st.session_state.setdefault("shared_budget", {"used": 0, "max": cap})
    llm.use_key(key, shared=(src == "shared"), budget=budget, provider=prov or "gemini", base=base)
    return key, src


def sidebar(lang):
    """畫出 AI 設定，回傳 (use_llm, model)。"""
    T = TXT[lang]
    with st.sidebar:
        st.markdown(f"**{T['title']}**")
        with st.expander(T["own"]):
            names = {k: v["label"] for k, v in llm.PROVIDERS.items()}
            prov = st.selectbox(T["prov"], list(names), format_func=names.get, key="provider_widget")
            st.session_state["provider_saved"] = prov
            entered = st.text_input(T["key"], value=st.session_state.get("api_key_saved", ""), type="password", key="api_key_widget", help=T["key_help"])
            st.session_state["api_key_saved"] = (entered or "").strip()
            if prov == "custom":
                st.session_state["base_saved"] = st.text_input(T["base"], value=st.session_state.get("base_saved", ""), key="base_widget").strip()
            else:
                st.session_state["base_saved"] = ""
        key, src = apply()
        _, _, cur_prov, _ = resolve()
        pname = llm.PROVIDERS.get(cur_prov or "gemini", llm.PROVIDERS["gemini"])["label"]
        if src == "user":
            st.caption(T["user"].format(p=pname))
        elif src == "shared":
            b = st.session_state["shared_budget"]
            st.caption(T["shared"].format(r=max(0, b["max"] - b["used"])))
        else:
            st.caption(T["none"])

        choices = st.session_state.get("model_choices")
        cur = st.session_state.get("model_saved") or _secret("LLM_MODEL", DEFAULT_MODEL)
        if choices:
            choices = choices if cur in choices else [cur] + list(choices)
            model = st.selectbox(T["model"], choices, index=choices.index(cur), key="model_select")
        else:
            model = st.text_input(T["model"], value=cur, key="model_input")
        st.session_state["model_saved"] = model
        if key and st.button(T["load"], key="load_models_btn"):
            ids, err = llm.list_models()
            if ids:
                st.session_state["model_choices"] = ids
                st.success(T["loaded"].format(n=len(ids)))
            else:
                st.error(T["load_fail"].format(e=err))
        # 第一次有金鑰（自己貼的或站長共用的）時自動開啟 AI；之後使用者想關就關
        if key and not st.session_state.get("_ai_had_key"):
            st.session_state["use_llm"] = True
        st.session_state["_ai_had_key"] = bool(key)
        use_llm = bool(st.toggle(T["toggle"], value=bool(key), key="use_llm", disabled=not key) and key)
        if st.button(T["test"], key="ai_ping"):
            with st.spinner("…"):
                ok, secs, msg = llm.ping(model or None)
            if ok:
                st.success(T["ok"].format(s=secs))
            else:
                st.error(T["fail"].format(e=msg))
                if llm.hint(msg, lang):
                    st.caption(llm.hint(msg, lang))
        st.caption(T["privacy"].format(p=pname))
    return use_llm, (model or None)
