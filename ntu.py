"""臺大系所清單。學系共 56 個，取自臺大校友總會優秀學生獎學金辦法的「臺灣大學學系一覽表」；
研究所只列出我在臺大公告中核對到的名稱，臺大實際有約 100 個研究所，這裡沒有全部收錄。"""

NONE = "其他學校／不在清單中"

# (學院, 英文學院名, 科系類別, [學系 (中, 英)], [研究所 (中, 英)])
COLLEGES = [
    ("文學院", "College of Liberal Arts", "人文社會",
     [("中國文學系", "Chinese Literature"), ("外國語文學系", "Foreign Languages and Literatures"),
      ("歷史學系", "History"), ("哲學系", "Philosophy"), ("人類學系", "Anthropology"),
      ("圖書資訊學系", "Library and Information Science"), ("日本語文學系", "Japanese Language and Literature"),
      ("戲劇學系", "Drama and Theatre")],
     [("藝術史研究所", "Graduate Institute of Art History"), ("語言學研究所", "Graduate Institute of Linguistics"),
      ("音樂學研究所", "Graduate Institute of Musicology"), ("臺灣文學研究所", "Graduate Institute of Taiwan Literature")]),
    ("理學院", "College of Science", "理工",
     [("數學系", "Mathematics"), ("物理學系", "Physics"), ("化學系", "Chemistry"), ("地質科學系", "Geosciences"),
      ("心理學系", "Psychology"), ("地理環境資源學系", "Geography"), ("大氣科學系", "Atmospheric Sciences")],
     [("海洋研究所", "Institute of Oceanography"), ("天文物理研究所", "Graduate Institute of Astrophysics"),
      ("應用物理研究所", "Graduate Institute of Applied Physics"), ("應用數學科學研究所", "Institute of Applied Mathematical Sciences"),
      ("統計與數據科學研究所", "Graduate Institute of Statistics and Data Science")]),
    ("社會科學院", "College of Social Sciences", "人文社會",
     [("政治學系", "Political Science"), ("經濟學系", "Economics"), ("社會學系", "Sociology"), ("社會工作學系", "Social Work")],
     [("國家發展研究所", "Graduate Institute of National Development"), ("新聞研究所", "Graduate Institute of Journalism"),
      ("公共事務研究所", "Graduate Institute of Public Affairs")]),
    ("醫學院", "College of Medicine", "醫農",
     [("臨床醫學研究所(醫學系)", "Medicine"), ("臨床牙醫學研究所(牙醫學系)", "Dentistry"), ("藥學系", "Pharmacy"),
      ("醫學檢驗暨生物技術學系", "Medical Laboratory Science and Biotechnology"), ("護理學系", "Nursing"),
      ("學士後護理學系", "Post-baccalaureate Nursing"), ("物理治療學系", "Physical Therapy"), ("職能治療學系", "Occupational Therapy")],
     [("分子醫學研究所", "Graduate Institute of Molecular Medicine"), ("病理學研究所", "Graduate Institute of Pathology"),
      ("生理學研究所", "Graduate Institute of Physiology"), ("藥理學研究所", "Graduate Institute of Pharmacology"),
      ("生化暨分子生物學研究所", "Graduate Institute of Biochemistry and Molecular Biology")]),
    ("法律學院", "College of Law", "人文社會", [("法律學系", "Law")], []),
    ("工學院", "College of Engineering", "理工",
     [("土木工程學系", "Civil Engineering"), ("機械工程學系", "Mechanical Engineering"), ("化學工程學系", "Chemical Engineering"),
      ("工程科學及海洋工程學系", "Engineering Science and Ocean Engineering"), ("材料科學與工程學系", "Materials Science and Engineering"),
      ("醫學工程學系", "Biomedical Engineering")], []),
    ("生物資源暨農學院", "College of Bioresources and Agriculture", "醫農",
     [("農藝學系", "Agronomy"), ("生物環境系統工程學系", "Bioenvironmental Systems Engineering"), ("農業化學系", "Agricultural Chemistry"),
      ("森林環境暨資源學系", "Forestry and Resource Conservation"), ("動物科學技術學系", "Animal Science and Technology"),
      ("農業經濟學系", "Agricultural Economics"), ("園藝暨景觀學系", "Horticulture and Landscape Architecture"),
      ("獸醫學系", "Veterinary Medicine"), ("生物產業傳播暨發展學系", "Bio-Industry Communication and Development"),
      ("生物機電工程學系", "Biomechatronics Engineering"), ("昆蟲學系", "Entomology"),
      ("植物病理與微生物學系", "Plant Pathology and Microbiology")], []),
    ("管理學院", "College of Management", "人文社會",
     [("會計學系", "Accounting"), ("財務金融學系", "Finance"), ("國際企業學系", "International Business"),
      ("資訊管理學系", "Information Management"), ("商學研究所(工商管理學系)", "Business Administration")], []),
    ("公共衛生學院", "College of Public Health", "醫農", [("公共衛生學系", "Public Health")], []),
    ("電機資訊學院", "College of Electrical Engineering and Computer Science", "理工",
     [("電機工程學系", "Electrical Engineering"), ("資訊工程學系", "Computer Science and Information Engineering")], []),
    ("生命科學院", "College of Life Science", "理工",
     [("生命科學系", "Life Science"), ("生化科技學系", "Biochemical Science and Technology")], []),
]

_INFO, DEPT_OPTIONS = {}, [NONE]
for col, col_en, cat, depts, insts in COLLEGES:
    for zh, en in depts:
        v = f"{col}｜{zh}"
        _INFO[v] = dict(college=col, dept=zh, category=cat, label_en=f"{col_en} | {en}", grad_only=False)
        DEPT_OPTIONS.append(v)
    for zh, en in insts:
        v = f"{col}｜{zh}"
        _INFO[v] = dict(college=col, dept=zh, category=cat, label_en=f"{col_en} | {en} (graduate)", grad_only=True)
        DEPT_OPTIONS.append(v)


def dept_info(value):
    return _INFO.get(value)


def dept_label(value, lang):
    if value == NONE:
        return NONE if lang == "zh" else "Other school / not listed"
    info = _INFO.get(value)
    if not info:
        return value
    if lang == "en":
        return info["label_en"]
    return value + ("（研究所）" if info["grad_only"] else "")


N_UNDERGRAD = sum(1 for v in _INFO.values() if not v["grad_only"])
N_GRAD = sum(1 for v in _INFO.values() if v["grad_only"])
