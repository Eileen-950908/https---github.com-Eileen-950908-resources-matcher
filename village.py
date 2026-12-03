"""里級獎學金：從 villages.json 讀資料，提供「縣市 → 區 → 里」的選項，並做比對。
目前只收錄新北市板橋區有公開辦法的里；沒有收錄不代表那個里沒有獎學金。"""
import json
from pathlib import Path

PATH = Path(__file__).resolve().parent / "villages.json"


def load():
    try:
        return json.loads(PATH.read_text(encoding="utf-8"))
    except Exception:
        return []


def tree(entries):
    """{縣市: {區: [里, ...]}}"""
    out = {}
    for e in entries:
        v = e["conditions"]["village"]
        out.setdefault(v["city"], {}).setdefault(v["district"], [])
        if v["name"] not in out[v["city"]][v["district"]]:
            out[v["city"]][v["district"]].append(v["name"])
    return out


def find(entries, city, district, name):
    for e in entries:
        v = e["conditions"]["village"]
        if (v["city"], v["district"], v["name"]) == (city, district, name):
            return e
    return None


def with_village(profile, city, district, name, months):
    return dict(profile, village=dict(city=city, district=district, name=name, months=months))


# 曾在公告出現、但我沒讀到近年辦法的里。只做提示，不做比對。
# {(縣市, 區): [{"name", "note", "note_en", "url"}]}
KKES = "https://www.kkes.ntpc.edu.tw/p/406-1000-1235,r23.php"
_OLD = ("2021 年（110 年度）公告列有這個里，近年辦法我沒找到", "Listed in a 2021 notice; I could not find a recent one")
LEADS = {
    ("新北市", "板橋區"): [dict(name=n, note=_OLD[0], note_en=_OLD[1], url=KKES) for n in ("宏翠里", "新海里", "德翠里")],
    ("台中市", "和平區"): [dict(name="平等里", note="太魯閣國家公園管理處對園區周邊 16 個村里（花蓮秀林、南投仁愛、臺中和平平等里）發獎助學金，大專以上約 5,000–8,000 元，要設籍滿 2 年，2025 年 9/1–9/30 受理；這不是里辦公處辦的，今年辦法我沒讀到",
                           note_en="Taroko National Park gives awards to 16 villages around the park (in Xiulin, Ren'ai and Heping's Pingdeng); college and above about NT$5,000–8,000, 2 years of registration, accepted 9/1–9/30 in 2025. It is run by the park, not the village office; I did not read this year's rules",
                           url="https://www.ctee.com.tw/news/20250831700350-431401")],
    ("台北市", "中山區"): [dict(name="松江里", note="里辦公處在 2024 年（113 學年度）公告過獎助學金，受理 9/11–10/6；金額與資格在附件 PDF，我沒讀到",
                           note_en="The village office posted an award for the 2024/25 year (accepted 9/11–10/6); amounts and rules are in an attached PDF I could not read",
                           url="https://li.taipei/News_Content.aspx?n=E65643BA03A6A48B&s=603E65120DC1BA2B")],
    ("台北市", "內湖區"): [dict(name="週美里", note="2024 年（113 年）公告過「週美里獎學金」，申請書到里辦公處索取；金額與資格我沒讀到",
                           note_en="A “Zhoumei Village scholarship” was posted in 2024; get the form at the village office; amounts and rules not read",
                           url="https://li.taipei/News_Content.aspx?n=1F67FE03CD4D717C&s=ADD4B6AA826D230C")],
    ("台北市", "松山區"): [dict(name="民福里", note="2020 年（109 年）公告過松山機場回饋金獎助學金辦法，內容在 PDF，我沒讀到，也不知道現在還有沒有",
                           note_en="A Songshan Airport reinvestment-fund award was posted in 2020; the rules are in a PDF I could not read, and I do not know if it still runs",
                           url="https://li.taipei/News_Content.aspx?n=1D05723DA5C95FE5&sms=EF042250E10B7F6C&s=211B9F34EE98AA3F")],
    ("台北市", "萬華區"): [dict(name="華中里", note="2019 年（108 年度）公告過獎學金辦法，太舊，我不知道現在還有沒有",
                           note_en="A scholarship notice was posted in 2019; too old to know whether it still runs",
                           url="https://whdo.gov.taipei/News_Content.aspx?n=16B2CB1B675D53DF&sms=EF042250E10B7F6C&s=0F34E725180D88E2")],
}


def merged_tree(entries):
    """可比對的里 + 只有線索的里（供下拉選單用）。"""
    t = tree(entries)
    for (city, dist) in LEADS:
        t.setdefault(city, {}).setdefault(dist, [])
    return t
