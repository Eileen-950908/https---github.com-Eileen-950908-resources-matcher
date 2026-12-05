import json
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import status as S  # noqa: E402
import village as VL  # noqa: E402
from advisor import name_of, pick, reasons_text  # noqa: E402
from matcher import match_one  # noqa: E402

st.set_page_config(page_title="Check a specific scholarship", page_icon="🔎", layout="wide")

L = {
    "zh": {
        "lang": "語言 / Language", "title": "查詢特定獎學金：我符不符合？",
        "intro": "挑你有興趣的獎學金／獎助金，逐一看你符不符合、差哪一項、什麼時候受理、怎麼申請。比對用的是你在主頁填的條件。",
        "no_profile": "你還沒有在主頁填寫條件。請先回主頁填好並按送出，再回到這一頁查詢。",
        "pick": "選擇想查詢的獎學金（可複選，可輸入關鍵字搜尋）", "pick_none": "還沒有選。選幾個看看吧。",
        "sec2": "里長／里級獎學金", "sec2_intro": "有些里會用殯葬設施的回饋金，發獎助學金給設籍在該里的學生，金額不大（我讀到的是 1,000 到 1,500 元），但幾乎沒有競爭。",
        "ask": "你想了解里級獎學金嗎？", "yes": "想了解", "no": "不用了",
        "city": "你的戶籍在哪個縣市？", "district": "哪一區？", "vill": "哪一個里？（戶口名簿或身分證背面的地址裡有「○○里」）",
        "other": "不在清單裡／我不確定", "months": "你在這個里設籍多久了？（多數辦法要求滿 1 年，有的 6 個月；期間不能中斷）", "m_12": "滿 1 年", "m_6": "6 個月到不滿 1 年", "m_0": "不到 6 個月", "m_unk": "不確定",
        "covered": "目前只收錄有公開辦法的里：{lst}。",
        "lead_tag": "有線索，辦法沒讀到", "lead_msg": "{v}：{n}。所以我無法替你比對。請向里辦公處確認今年是否還有、條件為何。", "lead_src": "看原公告",
        "not_listed": "這個里目前不在我們的資料裡。**這不代表它沒有獎學金**，只是我沒找到或還沒收錄。建議：(1) 打電話或到區公所、里辦公處問「有沒有勤學獎助學金」；(2) 看你所在縣市政府的殯葬管理單位網站，通常有「回饋金」專區；(3) 每年大約 9 月受理，可以提前問。",
        "other_city": "我目前只收錄新北市板橋區的里級獎學金，其他縣市還沒有資料。可以向你所在的區公所或里辦公處詢問。",
        "result": "比對結果", "status": {"符合": "✅ 符合", "可能符合": "🟡 可能符合（有幾點要自己確認）", "不符合": "❌ 不符合"},
        "reasons_fail": "不符合的原因", "reasons_unsure": "要自己確認的地方", "manual": "公告列出的其他條件", "when": "受理時間", "amount": "金額", "docs": "要準備的文件", "how": "怎麼申請", "src": "資料來源", "open": "開啟官方公告",
        "note": "備註", "no_docs": "公告沒有列出文件，請看原公告。",
    },
    "en": {
        "lang": "語言 / Language", "title": "Check specific scholarships: am I eligible?",
        "intro": "Pick the scholarships and grants you are curious about and see, one by one, whether you qualify, what you are missing, when they open and how to apply. Matching uses the details you entered on the main page.",
        "no_profile": "You have not filled in your details on the main page. Please fill them in and submit first, then come back here.",
        "pick": "Choose scholarships to check (multiple allowed; type to search)", "pick_none": "Nothing chosen yet. Pick a few to see.",
        "sec2": "Village-level scholarships", "sec2_intro": "Some villages use reinvestment funds from funeral facilities to give awards to students registered in the village. The amounts are small (NT$1,000–1,500 in the ones I read) but competition is minimal.",
        "ask": "Do you want to look at village-level scholarships?", "yes": "Yes", "no": "No thanks",
        "city": "Which city or county is your household registered in?", "district": "Which district?", "vill": "Which village (里)? It is in the address on your household registration or the back of your ID card",
        "other": "Not in the list / not sure", "months": "How long have you been registered in this village? (most rules need 1 year, some 6 months; no break allowed)", "m_12": "1 year or more", "m_6": "6 months to under 1 year", "m_0": "Under 6 months", "m_unk": "Not sure",
        "covered": "Only villages with published rules are included for now: {lst}.",
        "lead_tag": "lead only; rules not read", "lead_msg": "{v}: {n}. So I cannot check you against it. Ask the village office whether it still runs and on what terms.", "lead_src": "See the original notice",
        "not_listed": "This village is not in our data yet. **That does not mean it has no scholarship**; I just have not found or added it. Try: (1) call or visit the district or village office and ask about a “diligent-study scholarship” (勤學獎助學金); (2) check your city's funeral-management office website, which often has a reinvestment-fund section; (3) rounds are around September, so you can ask early.",
        "other_city": "I only cover village scholarships in Banqiao District, New Taipei City for now. Ask your district or village office.",
        "result": "Result", "status": {"符合": "✅ Eligible", "可能符合": "🟡 Possibly eligible (a few points to confirm)", "不符合": "❌ Not eligible"},
        "reasons_fail": "Why not", "reasons_unsure": "To confirm yourself", "manual": "Other conditions in the announcement", "when": "When it opens", "amount": "Amount", "docs": "Documents to prepare", "how": "How to apply", "src": "Source", "open": "Open the official notice",
        "note": "Note", "no_docs": "The announcement lists no documents; check the original.",
    },
}
choice = st.radio(L["zh"]["lang"], ["中文", "English"], horizontal=True, key="cs_lang", index=0 if st.session_state.get("lang_saved", "zh") == "zh" else 1)
lang = "zh" if choice == "中文" else "en"
T = L[lang]
st.title(T["title"])
st.write(T["intro"])

profile = st.session_state.get("saved_profile")
if not profile:
    st.info(T["no_profile"])
    st.stop()

today = date.today()
resources = [S.annotate(r, today) for r in json.loads((ROOT / "resources.json").read_text(encoding="utf-8"))]
by_label = {name_of(r, lang): r for r in resources}


def show(r, p, key):
    res = match_one(r, p)
    st.markdown(f"### {name_of(r, lang)}")
    st.markdown(f"**{T['status'][res['status']]}**")
    if res["reasons"]:
        st.markdown(f"**{T['reasons_fail'] if res['status'] == '不符合' else T['reasons_unsure']}**\n" + "\n".join(f"- {x[lang]}" for x in res["reasons"]))
    cond = r["conditions"]
    notes = cond.get("manual_review_en") if lang == "en" and cond.get("manual_review_en") else cond.get("manual_review")
    if notes and res["status"] != "不符合" and not any(x.get("kind") == "manual" for x in res["reasons"]):
        st.markdown(f"**{T['manual']}**\n" + "\n".join(f"- {x}" for x in notes))
    st.markdown(f"**{T['when']}**")
    for line in S.status_lines(r["status_info"], lang):
        st.markdown(line)
    st.markdown(f"**{T['amount']}**: {pick(r, 'amount', lang)}")
    docs = r.get("documents_en") if (lang == "en" and r.get("documents_en")) else r.get("documents")
    st.markdown(f"**{T['docs']}**\n" + ("\n".join(f"- {d}" for d in docs) if docs else f"- {T['no_docs']}"))
    if pick(r, "apply_via", lang):
        st.markdown(f"**{T['how']}**: {pick(r, 'apply_via', lang)}")
    if pick(r, "note", lang):
        st.caption(f"{T['note']}: {pick(r, 'note', lang)}")
    st.link_button(T["open"], r["url"])
    st.caption(f"{T['src']}: {r.get('source_label_en') if lang == 'en' and r.get('source_label_en') else r.get('source_label', '')}")


# ---------- 1. 自己挑 ----------
chosen = st.multiselect(T["pick"], sorted(by_label), key="cs_pick")
if not chosen:
    st.caption(T["pick_none"])
for i, label in enumerate(chosen):
    with st.container(border=True):
        show(by_label[label], profile, f"r{i}")

# ---------- 2. 里級獎學金 ----------
st.divider()
st.subheader(T["sec2"])
st.write(T["sec2_intro"])
if st.radio(T["ask"], [T["yes"], T["no"]], horizontal=True, index=1, key="cs_v_ask") == T["yes"]:
    entries = [S.annotate(e, today) for e in VL.load()]
    tree = VL.merged_tree(entries)
    matched_names = {(c, d): vs for c, ds in VL.tree(entries).items() for d, vs in ds.items()}
    covered = VL.tree(entries)
    st.caption(T["covered"].format(lst="、".join(f"{c}{d}{'、'.join(vs)}" for c, ds in covered.items() for d, vs in ds.items()) if lang == "zh"
                                     else "; ".join(f"{c} {d}: {', '.join(vs)}" for c, ds in covered.items() for d, vs in ds.items())))
    cities = list(tree) + [T["other"]]
    city = st.selectbox(T["city"], cities, key="cs_v_city")
    if city == T["other"]:
        st.info(T["other_city"])
    else:
        district = st.selectbox(T["district"], list(tree[city]) + [T["other"]], key="cs_v_dist")
        if district == T["other"]:
            st.info(T["not_listed"])
        else:
            leads = {x["name"]: x for x in VL.LEADS.get((city, district), [])}
            lead_label = {f"{n}（{T['lead_tag']}）": n for n in leads}
            vname = st.selectbox(T["vill"], matched_names.get((city, district), []) + list(lead_label) + [T["other"]], key="cs_v_name")
            if vname in lead_label:
                lead = leads[lead_label[vname]]
                st.info(T["lead_msg"].format(v=lead_label[vname], n=lead["note_en"] if lang == "en" else lead["note"]))
                st.link_button(T["lead_src"], lead["url"])
            elif vname == T["other"]:
                st.info(T["not_listed"])
            else:
                months = st.radio(T["months"], [T["m_12"], T["m_6"], T["m_0"], T["m_unk"]], horizontal=True, key="cs_v_months")
                months_ok = {T["m_12"]: 12, T["m_6"]: 6, T["m_0"]: 0, T["m_unk"]: None}[months]
                entry = VL.find(entries, city, district, vname)
                with st.container(border=True):
                    show(entry, VL.with_village(profile, city, district, vname, months_ok), "village")
