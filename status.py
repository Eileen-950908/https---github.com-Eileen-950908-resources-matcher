"""受理狀態：依「今天」與資料裡的受理時間自動判斷，不再靠手動標記。
資料裡兩種時間資訊：
  windows    = 查證過的實際受理期間（有明確日期）
  recurrence = 依往年推估的年度規律（月-日，可跨年），會標示依幾次紀錄推估
"""
from datetime import date, datetime, timedelta

CLOSED_STATES = {"closed", "closed_est", "closed_hint"}
ORDER = {"open": 0, "open_est": 1, "open_unknown_end": 2, "upcoming": 3, "upcoming_est": 4,
         "rolling": 5, "unknown": 6, "closed_hint": 7, "closed_est": 8, "closed": 9}
STALE_DAYS = 366      # 最近一次實際截止超過一年，就不再當作「剛截止」
NO_END_DAYS = 90      # 只知道開始日、不知道截止日：開始後 90 天內視為「已開始受理」
UPCOMING_EST_DAYS = 60


def _d(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def _md(s, year):
    m, d = (int(x) for x in s.split("-"))
    return date(year, m, d)


def predicted(rec, today):
    """列出前一年到後一年的推估視窗 [(start, end, label)]，支援跨年。"""
    out = []
    for yr in (today.year - 1, today.year, today.year + 1):
        for w in rec.get("windows", []):
            s, e = _md(w["start"], yr), _md(w["end"], yr)
            if e < s:
                e = _md(w["end"], yr + 1)
            out.append((s, e, w.get("label")))
    return sorted(out)


def _overlaps(ps, pe, actual):
    """推估視窗若與某個已查證的實際視窗重疊，就以實際為準。"""
    for s, e, _ in actual:
        a_s = s or (e - timedelta(days=45) if e else None)
        a_e = e or (s + timedelta(days=45) if s else None)
        if a_s and a_e and a_s <= pe and ps <= a_e:
            return True
    return False


def compute(entry, today):
    info = dict(state="unknown", start=None, end=None, days=None, next_est=None, basis_n=None,
                official=False, approx=False, last_end=None)
    if entry.get("rolling"):
        info["state"] = "rolling"
        return info
    rec = entry.get("recurrence")
    if rec:
        info["basis_n"], info["official"] = rec.get("basis_n"), rec.get("official", False)

    active, future, past = [], [], []
    for w in entry.get("windows") or []:
        s, e = _d(w.get("start")), _d(w.get("end"))
        if e is not None:
            if e < today:
                past.append((s, e, w))
            elif s is not None and s > today:
                future.append((s, e, w))
            else:
                active.append((s, e, w))
        elif s is not None and s > today:
            future.append((s, e, w))
        elif s is not None and (today - s).days <= NO_END_DAYS:
            active.append((s, e, w))
        else:
            past.append((s, e, w))

    with_end = sorted([a for a in active if a[1]], key=lambda a: a[1])
    if with_end:
        s, e, w = with_end[0]
        info.update(state="open", start=s, end=e, days=(e - today).days, approx=w.get("approx", False))
        return info
    if active:
        s, _, w = active[0]
        info.update(state="open_unknown_end", start=s, approx=w.get("approx", False))
        return info
    if future:
        s, e, w = sorted(future, key=lambda a: a[0])[0]
        info.update(state="upcoming", start=s, end=e, days=(s - today).days, approx=w.get("approx", False))
        return info

    ends = [e for _, e, _ in past if e]
    last_end = max(ends) if ends else None
    info["last_end"] = last_end
    if rec:
        pred = [p for p in predicted(rec, today) if not _overlaps(p[0], p[1], past)]
        cur = [p for p in pred if p[0] <= today <= p[1]]
        fut = [p for p in pred if p[0] > today]
        if cur:
            s, e, lab = cur[0]
            info.update(state="open_est", start=s, end=e, days=(e - today).days)
            return info
        if fut:
            info["next_est"] = fut[0]
            if (fut[0][0] - today).days <= UPCOMING_EST_DAYS:
                info.update(state="upcoming_est", start=fut[0][0], end=fut[0][1], days=(fut[0][0] - today).days)
                return info
        info["state"] = "closed" if (last_end and (today - last_end).days <= STALE_DAYS) else "closed_est"
        return info
    if last_end:
        info["state"] = "closed" if (today - last_end).days <= STALE_DAYS else "unknown"
        return info
    info["state"] = "closed_hint" if entry.get("closed") else "unknown"
    return info


def annotate(entry, today):
    info = compute(entry, today)
    return dict(entry, status_info=info, closed=info["state"] in CLOSED_STATES)


def sort_key(info):
    d = info.get("end") or info.get("start") or date.max
    return (ORDER[info["state"]], d)


# ---------- 文字 ----------
def _basis(info, zh):
    if info.get("official"):
        return "（官方規則）" if zh else " (official rule)"
    n = info.get("basis_n")
    if n:
        return f"（依 {n} 次紀錄推估）" if zh else f" (estimated from {n} past round{'s' if n > 1 else ''})"
    return "（推估）" if zh else " (estimated)"


def status_text(info, lang):
    zh, s = lang == "zh", info["state"]
    ap = ("（約）" if zh else " (approx.)") if info.get("approx") else ""
    if s == "open":
        d, e = info["days"], info["end"].isoformat()
        left = ("今天截止" if zh else "closes today") if d == 0 else (f"剩 {d} 天" if zh else f"{d} days left")
        if d <= 14:
            return f"🟠 即將截止：{e}（{left}）{ap}" if zh else f"🟠 Closing soon: {e} ({left}){ap}"
        return f"🟢 受理中：截止 {e}（{left}）{ap}" if zh else f"🟢 Open: closes {e} ({left}){ap}"
    if s == "open_unknown_end":
        return "🟡 已開始受理，截止日不明，請看原公告" if zh else "🟡 Applications have started; the closing date is unknown, see the original notice"
    if s == "open_est":
        return (f"🟡 可能受理中：預計 {info['start']} 至 {info['end']}{_basis(info, zh)}，今年公告未確認" if zh
                else f"🟡 Possibly open: expected {info['start']} to {info['end']}{_basis(info, zh)}; this year's notice not confirmed")
    if s == "upcoming":
        return (f"🔵 即將開放：{info['start'].isoformat()} 起（{info['days']} 天後）{ap}" if zh
                else f"🔵 Opens soon: from {info['start'].isoformat()} (in {info['days']} days){ap}")
    if s == "upcoming_est":
        return (f"🔵 預計即將開放：{info['start']} 至 {info['end']}{_basis(info, zh)}" if zh
                else f"🔵 Expected to open soon: {info['start']} to {info['end']}{_basis(info, zh)}")
    if s == "rolling":
        return "🟣 隨時受理（有條件限制，見詳細說明）" if zh else "🟣 Accepted year-round (with conditions; see details)"
    if s == "closed":
        le = f"（{info['last_end'].isoformat()}）" if info.get("last_end") else ""
        return f"🔴 已截止{le}" if zh else f"🔴 Closed{le.replace('（', ' (').replace('）', ')')}"
    if s == "closed_est":
        return "🔴 預計已結束（依往年推估）" if zh else "🔴 Probably closed (estimated from past rounds)"
    if s == "closed_hint":
        return "🔴 可能已截止（日期未結構化，依查證時的判斷）" if zh else "🔴 Possibly closed (dates not structured; judged when I checked)"
    return "⚪ 受理日期不明，請看原公告" if zh else "⚪ Application dates unknown; see the original notice"


def next_text(info, lang):
    ne = info.get("next_est")
    if not ne or info["state"] in ("open", "open_est", "upcoming", "upcoming_est"):
        return None
    zh = lang == "zh"
    s, e, lab = ne
    tail = f"，{lab}" if (lab and zh) else (f", {lab}" if lab else "")
    return (f"📅 預計下次受理：{s} 至 {e}{_basis(info, zh)}{tail}" if zh
            else f"📅 Next expected window: {s} to {e}{_basis(info, zh)}{tail}")


def status_lines(info, lang):
    return [x for x in (status_text(info, lang), next_text(info, lang)) if x]


# ---------- 時程與行事曆 ----------
def timeline(items, today):
    """回傳 [(類型 'deadline'|'opens', 日期, 項目, 是否推估)]，依日期排序。"""
    ev = []
    for r in items:
        i, s = r["status_info"], r["status_info"]["state"]
        if s == "open":
            ev.append(("deadline", i["end"], r, False))
        elif s == "open_est":
            ev.append(("deadline", i["end"], r, True))
        elif s == "upcoming":
            ev.append(("opens", i["start"], r, False))
        elif s == "upcoming_est":
            ev.append(("opens", i["start"], r, True))
        elif i.get("next_est"):
            ev.append(("opens", i["next_est"][0], r, True))
    ev.sort(key=lambda x: x[1])
    return ev


def _esc(s):
    return (s or "").replace("\\", "\\\\").replace(",", "\\,").replace(";", "\\;").replace("\n", "\\n")


def build_ics(events, name_fn, lang, today):
    zh = lang == "zh"
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Scholarship Matcher//EN", "CALSCALE:GREGORIAN"]
    stamp = today.strftime("%Y%m%d") + "T000000Z"
    for kind, d, r, est in events:
        verb = (("截止：" if kind == "deadline" else "預計開始受理：") if zh else ("Deadline: " if kind == "deadline" else "Expected to open: "))
        title = verb + name_fn(r) + (("（推估）" if zh else " (estimated)") if est else "")
        desc = ("日期依來源或往年推估，請以官方公告為準。\n" if zh else "Dates come from sources or past rounds; confirm with the official notice.\n") + r["url"]
        lines += ["BEGIN:VEVENT", f"UID:{r['id']}-{kind}-{d.isoformat()}@scholarship-matcher", f"DTSTAMP:{stamp}",
                  f"DTSTART;VALUE=DATE:{d.strftime('%Y%m%d')}", f"SUMMARY:{_esc(title)}", f"DESCRIPTION:{_esc(desc)}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
