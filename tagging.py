"""從每筆資料已有的文字（條件、文件清單、摘要、備註）判斷「需要的文件」和「其他要求」標籤。
這是關鍵字判斷，只代表資料裡寫到的；沒寫到不代表不需要。資料裡若有 doc_tags / req_tags（人工讀過公告後填的），以它為準。"""

DOCS = {  # 標籤: (中文, English, 關鍵字)
    "autobio": ("自傳／自述", "Autobiography / statement", ("自傳", "自述", "個人陳述", "申請動機")),
    "plan": ("計畫書／未來規劃", "Plan / proposal", ("計畫書", "未來規劃", "生涯規劃", "研究計畫", "企畫書", "論文計畫")),
    "transcript": ("成績單", "Transcript", ("成績單", "成績證明", "歷年成績")),
    "rank": ("名次／排名證明", "Class-rank proof", ("名次", "排名", "班排", "系排", "校排")),
    "poverty": ("清寒／低收入證明", "Poverty / low-income proof", ("清寒證明", "低收入戶證明", "中低收入戶證明", "低收證明", "低收或中低收證明", "清寒證明文件")),
    "income": ("家戶所得／財產證明", "Household income / assets proof", ("所得", "財產清冊", "稅務", "國稅局")),
    "household": ("戶籍謄本／戶口名簿", "Household registration", ("戶籍", "戶口名簿", "設籍")),
    "recommend": ("推薦信／推薦函", "Recommendation letter", ("推薦信", "推薦函", "推薦書", "師長推薦", "推薦表")),
    "language": ("英檢／語言證明", "Language certificate", ("英檢", "英文檢定", "多益", "托福", "語言能力", "外語能力", "外國語文")),
    "works": ("作品／成果／論文", "Portfolio / outputs / papers", ("作品", "論文", "著作", "專利", "實體作品")),
    "awards": ("得獎／證照證明", "Award / certificate proof", ("得獎", "獎項", "證照", "競賽")),
    "bank": ("存摺封面", "Bank passbook cover", ("存摺", "帳戶封面")),
}
REQS = {
    "ceremony": ("需出席頒獎典禮", "Must attend the award ceremony", ("出席頒獎", "頒獎典禮", "親自出席", "頒發活動")),
    "service": ("需做志工／服務", "Volunteer / service duty", ("志工", "志願服務", "服務時數", "回饋時數", "學習與服務")),
    "interview": ("需面談／面試", "Interview", ("面談", "面試", "訪視")),
    "school": ("由學校統一送件", "Submitted through your school", ("學校統一", "學校彙", "由學校", "學校初審", "學校代", "學校推薦", "學校統辦", "學校先")),
    "no_double": ("不得兼領其他獎學金", "No double receipt", ("不得兼領", "兼領", "不得重複", "未領其他", "未兼領", "未接受其他", "不得同時")),
    "online": ("線上申請", "Online application", ("線上", "網路申請", "表單")),
    "repay": ("有服務或返還義務", "Service or repayment duty", ("服務義務", "返還", "契約", "簽約")),
}


def _text(e):
    c = e.get("conditions", {})
    parts = [e.get("name", ""), e.get("summary", ""), e.get("note", ""), e.get("apply_via", ""), e.get("amount", "")]
    parts += c.get("manual_review") or []
    parts += e.get("documents") or []
    return " ".join(str(p) for p in parts)


def derive(e):
    txt = _text(e)
    c = e.get("conditions", {})
    docs = [k for k, (_, _, kws) in DOCS.items() if any(w in txt for w in kws)]
    if c.get("identities_any") and "poverty" not in docs:
        docs.append("poverty")
    if c.get("max_income_wan") is not None and "income" not in docs:
        docs.append("income")
    if (c.get("min_score") or c.get("min_gpa") or c.get("grades")) and "transcript" not in docs:
        docs.append("transcript")
    reqs = [k for k, (_, _, kws) in REQS.items() if any(w in txt for w in kws)]
    order = list(DOCS)
    return sorted(docs, key=order.index), sorted(reqs, key=list(REQS).index)


def tags_of(e):
    """人工填的優先；否則用文字判斷。回傳 (docs, reqs, 是否人工)。"""
    if e.get("doc_tags") is not None or e.get("req_tags") is not None:
        return e.get("doc_tags") or [], e.get("req_tags") or [], True
    d, r = derive(e)
    return d, r, False


def label(kind, key, lang):
    z, en, _ = (DOCS if kind == "doc" else REQS)[key]
    return en if lang == "en" else z
