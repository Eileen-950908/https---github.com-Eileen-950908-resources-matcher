"""介面文字與選項的中英文對照。資料裡的選項值一律用中文，顯示時才轉成英文。"""

LANGS = {"zh": "中文", "en": "English"}

OPTIONS = {
    "nationality": {
        "本國籍": "Taiwanese national",
        "外國籍": "International student (non-Taiwanese; not Mainland/HK/Macau)",
        "僑生": "Overseas Chinese student (僑生)",
        "港澳生": "Hong Kong / Macau student",
    },
    "status": {
        "已在臺就學": "Already studying in Taiwan",
        "尚未來臺": "Not yet in Taiwan (applying from abroad)",
    },
    "level": {"大學": "Bachelor's", "碩士": "Master's", "博士": "Doctoral"},
    "year": {"不適用": "N/A", "大一": "Year 1", "大二": "Year 2", "大三": "Year 3", "大四以上": "Year 4+"},
    "major": {"理工": "Science / Engineering", "人文社會": "Humanities / Social sciences",
              "醫農": "Medicine / Agriculture", "其他": "Other"},
    "income": {
        "50 萬以下": "Under NT$500,000",
        "50–100 萬": "NT$500,000–1,000,000",
        "100–150 萬": "NT$1,000,000–1,500,000",
        "150–200 萬": "NT$1,500,000–2,000,000",
        "200 萬以上": "Over NT$2,000,000",
        "不確定／不想填": "Not sure / prefer not to say",
    },
    "region": {
        "台北市": "Taipei City", "新北市": "New Taipei City", "基隆市": "Keelung City",
        "桃園市": "Taoyuan City", "新竹市": "Hsinchu City", "新竹縣": "Hsinchu County",
        "苗栗縣": "Miaoli County", "台中市": "Taichung City", "彰化縣": "Changhua County",
        "南投縣": "Nantou County", "雲林縣": "Yunlin County", "嘉義市": "Chiayi City",
        "嘉義縣": "Chiayi County", "台南市": "Tainan City", "高雄市": "Kaohsiung City",
        "屏東縣": "Pingtung County", "宜蘭縣": "Yilan County", "花蓮縣": "Hualien County",
        "台東縣": "Taitung County", "澎湖縣": "Penghu County", "金門縣": "Kinmen County",
        "連江縣": "Lienchiang County", "其他": "Other / no household registration in Taiwan",
    },
    "identity": {
        "原住民": "Indigenous Peoples", "身心障礙": "Disability", "低收入戶": "Low-income household",
        "中低收入戶": "Middle-low-income household", "特殊境遇家庭": "Special-circumstance family",
        "新住民子女": "Child of a new immigrant",
    },
    "type": {"獎學金": "Scholarship", "補助": "Grant / aid"},
    "result": {"符合": "Eligible", "可能符合": "Possibly eligible", "不符合": "Not eligible"},
    "source_type": {
        "official": "Official", "reprint": "Reprinted by a school or agency",
        "news": "News report", "aggregator": "Aggregator site",
    },
}
OPTIONS_ZH_EXTRA = {
    "source_type": {
        "official": "官方原文", "reprint": "學校或機關轉載", "news": "新聞報導", "aggregator": "彙整網站",
    }
}

UI = {
    "title": ("資源配對器", "Scholarship & Aid Matcher"),
    "intro": ("填寫你的情況，找出你可能符合的獎學金與補助。你的輸入不會被儲存。",
              "Tell us about yourself to find scholarships and grants you may qualify for. Your answers are not stored."),
    "lang_label": ("語言 / Language", "語言 / Language"),
    "ai_toggle": ("用 AI 產生申請計畫", "Use AI to write my application plan"),
    "model_label": ("Ollama 模型名稱", "Ollama model name"),
    "db_count": ("資料庫目前收錄 {n} 筆，其中 {c} 筆已截止。", "The database has {n} programs; {c} are closed."),
    "f_nationality": ("國籍／身分別", "Nationality / student category"),
    "f_status": ("目前狀態", "Current status"),
    "f_level": ("目前（或預計申請）的學制", "Current (or intended) study level"),
    "f_year": ("年級（大學部填寫，其他選「不適用」）", "Year (bachelor's students only; otherwise N/A)"),
    "f_dept": ("科系（臺大學生請選系所）", "Department (NTU students: choose yours)"),
    "f_major": ("科系類別（非臺大學生填寫）", "Field of study (for non-NTU students)"),
    "f_income": ("家庭年收入（外籍生、僑生可選「不確定」）", "Household annual income (international students may choose “Not sure”)"),
    "f_region": ("戶籍所在縣市（沒有臺灣戶籍請選「其他」）", "Registered residence in Taiwan (choose “Other” if none)"),
    "f_identities": ("特殊身分（可複選）", "Special categories (multiple allowed)"),
    "submit": ("開始配對", "Find my matches"),
    "closed_badge": ("已截止", "Closed"),
    "closed_note_label": ("備註：", "Note: "),
    "verify": ("需再確認：", "Please verify: "),
    "hist_title": ("📅 過往申請時間與申請方式", "📅 Past application windows and how to apply"),
    "hist_label": ("過往申請時間", "Past application windows"),
    "hist_none": ("我沒查到過往申請時間。", "I did not find past application windows."),
    "pattern_label": ("規律（依往年推估，非官方公告）", "Usual pattern (inferred from past rounds; not official)"),
    "apply_via_label": ("申請方式", "How to apply"),
    "src_label": ("來源網址", "Source URLs"),
    "view_source": ("查看原始公告", "View original announcement"),
    "deadline": ("截止", "Deadline"),
    "updated": ("資料更新", "Data updated"),
    "chinese_only": ("此項目的詳細說明只有中文版。", "Detailed description of this program is available in Chinese only."),
    "details_zh": ("中文詳細說明", "Details (Chinese)"),
    "plan_title": ("你的申請計畫", "Your application plan"),
    "plan_spinner": ("整理中…", "Preparing your plan…"),
    "ai_fallback": ("AI 沒有回應，已改用內建模板。請確認 Ollama 已啟動且模型已下載。",
                    "The AI did not respond, so the built-in template is shown. Check that Ollama is running and the model is downloaded."),
    "ai_used": ("以上文字由 AI 根據比對結果產生；金額與文件清單由程式整理，AI 只負責排版與說明。",
                "This text was written by AI from the matching results. Amounts and document lists are compiled by code; the AI only organizes and explains them."),
    "disclaimer": ("結果僅供參考，實際資格與金額以官方公告為準。", "Results are for reference only. Always confirm eligibility and amounts with the official announcement."),
    "est_title": ("預估一年可能獲得的金額", "Estimated amount you might receive per year"),
    "est_open": ("目前可申請的項目", "Programs open now"),
    "est_next": ("下一輪受理時（目前已截止）", "Next round (currently closed)"),
    "est_single": ("只申請到金額最高的一項", "If you win only the single largest one"),
    "est_combined": ("可兼領的全部都申請到（上限）", "If you win every combinable one (upper bound)"),
    "est_caveat": ("只計算金額已公布的項目；名額有限、需審查，不保證獲得；許多政府獎學金不可重複請領，所以實際金額通常低於上限。",
                   "Only programs with published amounts are counted. Places are limited and subject to review, so nothing is guaranteed. Many government scholarships cannot be combined, so actual totals are usually below the upper bound."),
    "est_unknown": ("另有 {n} 項金額未公布，沒有計入。", "{n} more program(s) have no published amount and are not counted."),
    "est_none": ("這一組沒有可估算金額的項目。", "No programs with a known amount in this group."),
    "sources_title": ("資料來源與網址", "Sources and URLs"),
    "sources_intro": ("以下是本次結果用到的來源。來源類型不同，可信度也不同，請以官方原文為準。",
                      "These are the sources behind your results. Source types differ in reliability; the official text always prevails."),
    "sources_all": ("資料庫所有來源", "All sources in the database"),
    "st_eligible": ("符合", "Eligible"),
    "st_maybe": ("可能符合", "Possibly eligible"),
    "st_not": ("不符合", "Not eligible"),
    "no_ai_hint": ("尚未啟用 AI，顯示的是內建模板。可在左側開啟 AI 開關。",
                   "AI is off, so the built-in template is shown. You can switch AI on in the sidebar."),
}


UI.update({
    "ai_test": ("測試 AI 連線", "Test AI connection"),
    "ai_test_ok": ("✅ 連線成功，用了 {s:.1f} 秒。", "✅ Connected in {s:.1f} s."),
    "ai_test_fail": ("❌ 連線失敗：{e}", "❌ Connection failed: {e}"),
    "nl_title": ("✨ 用一句話描述你自己，AI 幫你填表", "✨ Describe yourself in a sentence and let AI fill in the form"),
    "nl_placeholder": ("例：我是臺大電機系大三，家裡是低收入戶，戶籍在高雄", "e.g. I am an international student planning to study a master's in Taiwan"),
    "nl_btn": ("幫我填表", "Fill the form for me"),
    "nl_done": ("已填入以下欄位（方式：{m}），請確認後按「開始配對」：", "Filled these fields (method: {m}). Please check them, then press “Find my matches”:"),
    "nl_none": ("我沒能從這句話判斷出任何欄位。", "I could not read any field from that sentence."),
    "nl_m_ai": ("AI＋規則", "AI + rules"),
    "nl_m_rules": ("規則（AI 沒開或沒有回應）", "rules (AI off or no response)"),
    "your_profile": ("你的條件", "Your details"),
    "sim_today": ("今天的日期（可調整，預覽其他日期的狀態）", "Today's date (adjust to preview other dates)"),
    "state_stats": ("受理狀態：開放或即將開放 {a}｜日期不明 {b}｜已截止或預計已結束 {c}", "Status: open or opening soon {a} | dates unknown {b} | closed or probably closed {c}"),
    "search": ("搜尋名稱或單位", "Search name or provider"),
    "only_open": ("只看還能申請或日期不明的", "Only programs still open or with unknown dates"),
    "type_all": ("全部類型", "All types"),
    "sort_label": ("排序", "Sort by"),
    "sort_fit": ("受理狀態與截止日", "Status and deadline"),
    "sort_amount": ("金額由高到低", "Amount, high to low"),
    "sort_name": ("名稱", "Name"),
    "summary_line": ("共 {n} 筆結果：符合 {a}、可能符合 {b}、不符合 {c}", "{n} results: {a} eligible, {b} possibly eligible, {c} not eligible"),
    "tab_plan": ("🤖 申請計畫", "🤖 Plan"),
    "tab_time": ("📅 申請時程", "📅 Timeline"),
    "tab_chat": ("💬 問 AI", "💬 Ask AI"),
    "tab_src": ("🔗 來源", "🔗 Sources"),
    "details": ("詳細說明、時間與來源", "Details, timing and sources"),
    "show_more": ("顯示更多（還有 {n} 筆）", "Show more ({n} left)"),
    "no_results": ("沒有符合篩選條件的項目。", "No programs match the filters."),
    "plan_ai_btn": ("🤖 請 AI 改寫成更完整的計畫", "🤖 Have AI write a fuller plan"),
    "plan_tpl_note": ("目前顯示的是內建整理；按上方按鈕可請 AI 改寫。", "This is the built-in summary; press the button above to have AI rewrite it."),
    "plan_ai_off": ("請先在左側開啟 AI。", "Turn on AI in the sidebar first."),
    "time_intro": ("依受理狀態整理的日期；標示「推估」的是依往年紀錄推算，不是官方公告。", "Dates come from each program's status; “estimated” ones are projected from past rounds and are not official."),
    "time_soon": ("14 天內", "Within 14 days"),
    "time_60": ("60 天內", "Within 60 days"),
    "time_later": ("更之後", "Later"),
    "time_none": ("目前沒有帶日期的項目。", "No dated programs right now."),
    "ics_btn": ("📥 下載行事曆（.ics）", "📥 Download calendar (.ics)"),
    "kind_deadline": ("截止", "Deadline"),
    "kind_opens": ("開始受理", "Opens"),
    "est_tag": ("推估", "estimated"),
    "rolling_title": ("隨時受理", "Year-round"),
    "unknown_title": ("日期不明，請看原公告", "Dates unknown; see the original notices"),
    "chat_intro": ("我只會根據你上面的比對結果回答。先試試這些快速問題（不需要 AI），或在下方自由提問（需要開啟 AI）。", "I only answer from your matches above. Try these quick questions (no AI needed), or ask freely below (needs AI on)."),
    "chat_q1": ("我該先申請哪個？", "Which should I apply for first?"),
    "chat_q2": ("哪些不能同時領？", "Which can't I combine?"),
    "chat_q3": ("我要準備哪些文件？", "What documents do I need?"),
    "chat_free": ("自由提問", "Ask anything about these results"),
    "chat_ask": ("送出", "Ask"),
    "chat_ai_off": ("自由提問需要先在左側開啟 AI。", "Turn on AI in the sidebar to ask free-form questions."),
    "chat_fail": ("AI 沒有回應。請確認 Ollama 已啟動且模型已下載。", "The AI did not respond. Check that Ollama is running and the model is downloaded."),
    "chat_warn": ("⚠️ 這段回答含有資料裡找不到的內容：{x}。請以原公告為準。", "⚠️ This answer contains items not found in the data: {x}. Rely on the original announcement."),
    "chat_ok": ("已核對：回答裡的金額、日期與網址都出現在你的比對資料中。", "Checked: every amount, date and URL in this answer appears in your matched data."),
    "chat_clear": ("清除對話", "Clear chat"),
    "you": ("你", "You"),
    "advisor": ("顧問", "Advisor"),
})


def t(key, lang, **kw):
    zh, en = UI[key]
    s = zh if lang == "zh" else en
    return s.format(**kw) if kw else s


def label(kind, value, lang):
    if kind == "dept":
        from ntu import dept_label
        return dept_label(value, lang)
    if lang == "en":
        return OPTIONS.get(kind, {}).get(value, value)
    return OPTIONS_ZH_EXTRA.get(kind, {}).get(value, value)


def join_labels(kind, values, lang):
    sep = "、" if lang == "zh" else ", "
    return sep.join(label(kind, v, lang) for v in values)
