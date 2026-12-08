import json
import os
import re
import sqlite3
from datetime import date, datetime, timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.environ.get("DATA_DIR", BASE_DIR)
os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.environ.get("BLOG_DB_PATH", os.path.join(DATA_DIR, "blog.db"))


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def calculate_word_count(text: str) -> int:
    """Count CJK characters plus English/numeric word tokens, ignoring Markdown symbols."""
    if not text:
        return 0
    cleaned = re.sub(r"```[\s\S]*?```", " ", text)
    cleaned = re.sub(r"[#>*_`~\-\[\]()!]", " ", cleaned)
    cjk_chars = re.findall(r"[\u4e00-\u9fff\u3400-\u4dbf]", cleaned)
    latin_words = re.findall(r"[A-Za-z0-9]+", cleaned)
    return len(cjk_chars) + len(latin_words)


def estimate_reading_time(word_count: int) -> int:
    return max(1, round(word_count / 350))


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            site_title TEXT NOT NULL DEFAULT '拾光札記',
            subtitle TEXT NOT NULL DEFAULT '校園生活與多元探索的成長實驗室',
            author_name TEXT NOT NULL DEFAULT '林知夏',
            author_role TEXT NOT NULL DEFAULT '大三學生 · 跨領域探索者',
            author_bio TEXT NOT NULL DEFAULT '在圖書館的午後、社團排練的夜晚與獨自旅行的火車上，用文字把每一次微小的好奇與成長留下痕跡。',
            weekly_goal INTEGER NOT NULL DEFAULT 3,
            avatar_text TEXT NOT NULL DEFAULT '夏'
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            excerpt TEXT NOT NULL DEFAULT '',
            content_md TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '校園日常',
            tags TEXT NOT NULL DEFAULT '[]',
            mood TEXT NOT NULL DEFAULT '☀️ 充實',
            cover_theme TEXT NOT NULL DEFAULT 'sage',
            cover_image TEXT NOT NULL DEFAULT '',
            word_count INTEGER NOT NULL DEFAULT 0,
            reading_time INTEGER NOT NULL DEFAULT 1,
            is_featured INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'published',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS writing_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            log_date TEXT NOT NULL,
            word_count INTEGER NOT NULL DEFAULT 0,
            entry_type TEXT NOT NULL DEFAULT 'checkin',
            note TEXT NOT NULL DEFAULT '',
            post_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (post_id) REFERENCES posts(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS explorations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '跨領域技能',
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'planned',
            progress INTEGER NOT NULL DEFAULT 0,
            target_term TEXT NOT NULL DEFAULT '本學期',
            completed_at TEXT,
            reflection_post_id INTEGER,
            created_at TEXT NOT NULL,
            FOREIGN KEY (reflection_post_id) REFERENCES posts(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS milestones (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date_label TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            tag TEXT NOT NULL DEFAULT '成長里程碑',
            icon TEXT NOT NULL DEFAULT '🌱',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """
    )

    # Seed settings if empty
    cur.execute("SELECT COUNT(*) FROM settings")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO settings (id, site_title, subtitle, author_name, author_role, author_bio, weekly_goal, avatar_text)
            VALUES (1, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "拾光札記",
                "校園生活與多元探索的成長實驗室",
                "林知夏",
                "大學生 · 跨領域好奇心實驗者",
                "在圖書館的午後、社團排練的夜晚與獨自搭車的周末裡，用文字把每一次微小的好奇、嘗試與成長留下痕跡。",
                3,
                "夏",
            ),
        )

    # Seed initial content only when posts table is empty
    cur.execute("SELECT COUNT(*) FROM posts")
    if cur.fetchone()[0] == 0:
        seed_sample_data(conn)

    conn.commit()
    conn.close()


def seed_sample_data(conn):
    today = date.today()
    cur = conn.cursor()

    sample_posts = [
        {
            "days_ago": 0,
            "title": "為什麼我決定開始「公開寫作」：給大學下半場的一份溫柔承諾",
            "excerpt": "以前總覺得要等到足夠厲害才能動筆，後來才明白，正是持續記錄的過程，才讓我慢慢長出自己的觀點與節奏。",
            "category": "成長反思",
            "tags": ["輸出習慣", "大學生活", "自我覺察"],
            "mood": "🌱 突破",
            "cover_theme": "sage",
            "is_featured": 1,
            "content_md": """## 從「完美主義」到「先寫再說」

這學期最讓我焦慮的一件事，不是期末考，而是發現自己每天吸收了大量的資訊——Podcast、課堂簡報、電子報、社團討論——但一個月後回頭看，卻幾乎說不出自己真正消化了什麼。

> 「沒有輸出的輸入，就像沒有索引的圖書館，書架很滿，卻找不到真正屬於自己的那一頁。」

於是我在筆記本第一頁寫下了三個原則：

1. **不追求長篇大論**：哪怕今天只有 200 字的課堂靈感，也是一次有效的輸出。
2. **記錄過程而非完美結果**：失敗的專案、半途而廢的嘗試，往往比光鮮的成果更有回顧價值。
3. **每週至少三次打卡**：用溫和的節奏累積複利，而不是靠一時的熱血透支。

## 接下來我想在這裡寫些什麼

- **校園日常**：圖書館窗邊的光影、深夜趕報告的咖啡香、和朋友散步聊出的點子。
- **多元探索**：旁聽外系課程、黑客松初體驗、底片攝影與週末小旅行。
- **讀書與思考**：把打動我的段落轉化成能用在生活裡的行動小實驗。

希望一年後的自己重新打開這個部落格時，能透過這些文字，清楚看見一路走來的軌跡。""",
        },
        {
            "days_ago": 3,
            "title": "首次跨系參加 24 小時黑客松：我們在凌晨三點學會的事",
            "excerpt": "和三位原本不熟的夥伴組隊，從零開始做出一個校園剩食共享原型。沒拿到大獎，卻收穫了滿滿的跨領域溝通經驗。",
            "category": "多元探索",
            "tags": ["黑客松", "跨領域", "團隊合作"],
            "mood": "🔥 熱血",
            "cover_theme": "terracotta",
            "is_featured": 1,
            "content_md": """## 跨出舒適圈的週末冒險

報名黑客松的時候其實很猶豫，畢竟我的程式能力還在摸索階段。但抱著「大不了就去觀摩與交朋友」的心態，我還是在截止前十分鐘按下了送出。

### 隊伍組成與分工

我們這組剛好湊齊了四個不同科系：
- **資工系**：負責後端 API 與即時地圖串接
- **設計系**：負責介面原型與簡報視覺
- **企管系**：負責訪談校園店家與商業模式梳理
- **我**：協助整理使用者旅程、撰寫前端頁面與上台 Demo

### 最難忘的瞬間

凌晨三點，就在大家快被接連不斷的 Bug 擊垮時，設計系夥伴泡了四杯熱可可，我們乾脆把白板擦掉重畫，砍掉三個華而不實的功能，專注把「一鍵領取校內惜食餐盒」的核心流程做到順暢。

```text
MVP 核心原則：
少做三個不確定的功能 > 多做好一個真正解決痛點的流程
```

這次經驗讓我深刻體會到，**多元背景的價值不在於每個人都會同樣的事，而在於能用不同視角把盲點照亮**。""",
        },
        {
            "days_ago": 7,
            "title": "校園秋日散步地圖：五個適合帶著筆記本發呆的秘密角落",
            "excerpt": "當讀書效率降到零的時候，換個空間往往是最好的解藥。整理了五個我私藏的校內靈感基地。",
            "category": "校園日常",
            "tags": ["校園風景", "生活美學", "筆記本"],
            "mood": "☀️ 充實",
            "cover_theme": "ochre",
            "is_featured": 0,
            "content_md": """## 空間會悄悄改變思考的質地

在同樣的書桌前坐久了，思緒很容易變得僵硬。這學期我刻意每週挑一天「換地方寫筆記」，意外收集了一張屬於自己的校園散步地圖：

### 1. 總圖書館四樓西側窗台
下午四點左右陽光會斜斜灑在木桌上，看出去是一排楓香樹。最適合寫反思文章或整理讀書摘錄。

### 2. 舊文學院中庭的石階
下課後人潮散去，中庭特別安靜。帶一杯無糖紅茶和一本科普書，常常一坐就是兩個小時。

### 3. 生態池旁的木棧道
微風吹過水面的聲音有種神奇的鎮定效果，適合在腦袋打結時來這裡散步十分鐘。

### 4. 學生活動中心頂樓陽台
社團練完團後最愛來這裡吹風看夜景，很多瘋狂的活動企劃都是在這張長椅上誕生的。

### 5. 校門口巷內的獨立小咖啡館
雖然嚴格來說在校外三分鐘路程，但老闆選的黑膠爵士樂總能讓我進入心流狀態。""",
        },
        {
            "days_ago": 12,
            "title": "《原子習慣》實踐一個月筆記：如何讓「每天寫 15 分鐘」毫不費力",
            "excerpt": "把書中的提示、渴望、回應、獎賞四法則套用在寫作上，發現關鍵不是意志力，而是降低啟動阻力。",
            "category": "讀書筆記",
            "tags": ["閱讀摘錄", "習慣養成", "效率實驗"],
            "mood": "☕ 沉澱",
            "cover_theme": "slate",
            "is_featured": 0,
            "content_md": """## 為什麼靠熱血維持習慣總是撐不過兩週？

讀完《原子習慣》後，我決定拿「培養寫作輸出習慣」當作第一個實驗對象。過去失敗的原因，是因為我把目標定成「每週寫一篇兩千字長文」，結果每次打開電腦壓力都大到想滑手機。

### 我的四個微調實驗

1. **讓提示顯而易見**：把這個部落格設成瀏覽器開機首頁，每天晚上 10 點設一個溫和提醒。
2. **讓習慣有吸引力**：寫作時一定搭配一杯溫熱的焙茶與固定的 Lo-fi 歌單。
3. **讓行動輕而易舉**：規定自己只要寫滿「三句話」就算打卡成功，反而經常寫著寫著就停不下來。
4. **讓獎賞令人滿足**：每次完成打卡，看著熱力圖亮起一個新的暖色方塊，內心會有很踏實的成就感。

> 兩分鐘法則的精髓在於：你必須先成為「每天都會出現在書桌前的人」，才能談如何寫得更好。""",
        },
        {
            "days_ago": 19,
            "title": "旁聽《視覺傳達與敘事》筆記：原來排版也是說故事的一種語言",
            "excerpt": "身為外系生鼓起勇氣寫信給教授加簽，一學期下來徹底改變了我對留白、字距與資訊層級的敏銳度。",
            "category": "多元探索",
            "tags": ["旁聽課", "設計思考", "美感培養"],
            "mood": "✨ 靈感",
            "cover_theme": "clay",
            "is_featured": 0,
            "content_md": """## 跨系選課帶來的意外視野

這學期最值得的決定，就是去設計學院旁聽《視覺傳達與敘事》。第一堂課老師沒有教軟體操作，而是讓我們帶一本最喜歡的雜誌，用描圖紙把版面上的「留白區域」全部塗黑。

### 三個打破我原有認知的收穫

- **留白不是浪費空間**：適當的呼吸感反而能引導讀者的視線停留。
- **字體有自己的情緒**：明體與襯線字適合敘事與沉澱，無襯線字適合清爽的介面與導航。
- **少即是多**：一張簡報如果每個重點都加粗又換色，等於沒有任何重點。

這堂課不只讓我做分組報告的簡報質感大幅提升，更直接影響了我設計這個個人部落格的視覺方向——溫暖、耐讀、像翻開一本紙本手帳。""",
        },
        {
            "days_ago": 27,
            "title": "用 Python 與 SQLite 親手打造自己的數位花園",
            "excerpt": "比起套用現成的社群平台，我想擁有一個完全屬於自己、資料握在手裡、能隨著需求進化的部落格空間。",
            "category": "專案實驗",
            "tags": ["Python", "SideProject", "數位花園"],
            "mood": "✨ 靈感",
            "cover_theme": "sage",
            "is_featured": 0,
            "content_md": """## 為什麼想自己寫一個部落格後端？

社群媒體的演算法很擅長製造即時回饋，卻不太適合安靜地累積長期思考。我想做一個介於「紙本手帳」與「個人網站」之間的數位花園：

- 所有文章與探索紀錄都存在本地的 `SQLite` 資料庫裡，隨時可以備份與匯出。
- 加入專屬的**寫作熱力圖**，提醒自己保持輸出的節奏。
- 把**多元探索清單**跟部落格整合在一起，完成一項新體驗後就能順手寫成文章留念。

動手做的過程中雖然踩了不少排版與 API 串接的坑，但當第一篇文章成功寫入資料庫並渲染出來的那一刻，真的非常有成就感！""",
        },
    ]

    post_ids = []
    for p in sample_posts:
        post_dt = today - timedelta(days=p["days_ago"])
        iso_ts = f"{post_dt.isoformat()}T20:30:00"
        wc = calculate_word_count(p["content_md"])
        rt = estimate_reading_time(wc)
        cur.execute(
            """
            INSERT INTO posts (title, excerpt, content_md, category, tags, mood, cover_theme, cover_image, word_count, reading_time, is_featured, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, 'published', ?, ?)
            """,
            (
                p["title"],
                p["excerpt"],
                p["content_md"],
                p["category"],
                json.dumps(p["tags"], ensure_ascii=False),
                p["mood"],
                p["cover_theme"],
                wc,
                rt,
                p["is_featured"],
                iso_ts,
                iso_ts,
            ),
        )
        pid = cur.lastrowid
        post_ids.append(pid)
        cur.execute(
            """
            INSERT INTO writing_logs (log_date, word_count, entry_type, note, post_id, created_at)
            VALUES (?, ?, 'post', ?, ?, ?)
            """,
            (post_dt.isoformat(), wc, f"發布文章《{p['title']}》", pid, iso_ts),
        )

    # Seed realistic daily writing check-ins across the last 120 days (including an active 5-day streak ending today!)
    checkin_patterns = [
        (1, 280, "整理旁聽課的版面設計筆記，嘗試畫了三張手繪草圖。"),
        (2, 195, "在總圖西側窗邊寫下本週反思，順便列了下個月書單。"),
        (4, 340, "記錄社團開會討論成果展主題的點子與分工。"),
        (5, 160, "摘錄 Podcast 中關於跨領域學習的兩段啟發。"),
        (8, 220, "寫完黑客松復盤草稿，補充了團隊合作的體悟。"),
        (10, 410, "整理期中考後時間管理調整心得。"),
        (11, 180, "讀完《原子習慣》第三章，記錄環境設計小技巧。"),
        (14, 260, "周末搭公車去美術館看展，隨手寫下觀展心得。"),
        (15, 310, "練習用 Markdown 整理課堂專案文件。"),
        (17, 145, "睡前十分鐘自由書寫：這週最感謝的三件小事。"),
        (21, 520, "撰寫攝影社外拍紀錄與底片色彩心得。"),
        (23, 210, "構思校園探索清單的新目標。"),
        (24, 290, "整理英語口說練習筆記與新學到的表達。"),
        (28, 380, "完成個人部落格資料庫架構草圖。"),
        (31, 190, "圖書館午後隨筆：秋天的第一陣微風。"),
        (33, 450, "讀書會導讀大綱撰寫與討論紀錄。"),
        (36, 230, "記錄一次失敗的料理實驗，意外很好笑。"),
        (39, 320, "整理大三上學期的學習重心與目標清單。"),
        (42, 510, "撰寫獨立書店探訪札記。"),
        (45, 270, "練習寫一封給未來自己的信。"),
        (49, 360, "整理心理學導論課堂有趣的記憶實驗案例。"),
        (52, 180, "記錄操場夜跑 5 公里後的思緒沉澱。"),
        (56, 420, "完成一份社團活動企劃書初稿。"),
        (60, 295, "週末小旅行打包清單與行前期待。"),
        (64, 540, "花東三天兩夜火車旅行遊記初稿。"),
        (68, 210, "整理旅行拍回來的 36 張底片故事。"),
        (73, 330, "寫下對新學期跨領域選課的期待清單。"),
        (79, 260, "讀完一本散文集，摘錄喜歡的句子。"),
        (85, 390, "暑期自主學習 Python 專題總結。"),
        (92, 240, "嘗試用番茄鐘工作法完成閱讀任務的心得。"),
        (98, 310, "和高中好友喝咖啡敘舊後的成長感觸。"),
    ]

    for days_ago, wc, note in checkin_patterns:
        dt = today - timedelta(days=days_ago)
        cur.execute(
            """
            INSERT INTO writing_logs (log_date, word_count, entry_type, note, post_id, created_at)
            VALUES (?, ?, 'checkin', ?, NULL, ?)
            """,
            (dt.isoformat(), wc, note, f"{dt.isoformat()}T21:15:00"),
        )

    # Seed diverse campus explorations (Bucket List)
    sample_explorations = [
        (
            "參加一次 24 小時跨領域黑客松",
            "跨領域技能",
            "找不同科系的夥伴組隊，體驗從零發想、實作原型到上台簡報的完整高壓衝刺。",
            "completed",
            100,
            "2026 秋",
            (today - timedelta(days=3)).isoformat(),
            post_ids[1],
        ),
        (
            "旁聽一門完全不同學院的創意課程",
            "跨領域技能",
            "去設計學院旁聽《視覺傳達與敘事》，培養版面美感與視覺說故事的能力。",
            "completed",
            100,
            "2026 秋",
            (today - timedelta(days=19)).isoformat(),
            post_ids[4],
        ),
        (
            "建立個人部落格並連續輸出 30 天",
            "個人挑戰",
            "親手打造有後端的個人數位花園，養成每天至少寫下 150 字思考紀錄的習慣。",
            "in_progress",
            65,
            "2026 秋",
            None,
            post_ids[0],
        ),
        (
            "用一捲底片相機記錄校園四季角落",
            "閱讀與藝術",
            "學習手動測光與構圖，把圖書館、操場與林蔭大道的光影洗成實體相片集。",
            "in_progress",
            50,
            "2026-2027",
            None,
            post_ids[2],
        ),
        (
            "在系上或社團主辦一場 15 人小型讀書分享會",
            "社團活動",
            "策劃主題書單、設計引導提問，練習當一位能激發對話的主持人。",
            "in_progress",
            35,
            "2027 春",
            None,
            None,
        ),
        (
            "獨自搭區間車完成一趟三天兩夜東海岸慢旅",
            "城市與旅行",
            "不排滿行程，只帶一本書和速寫本，在海邊小鎮放慢腳步與自己對話。",
            "completed",
            100,
            "2026 夏",
            (today - timedelta(days=64)).isoformat(),
            None,
        ),
        (
            "挑戰一場半程馬拉松或校園接力賽",
            "個人挑戰",
            "循序漸進每週跑三次操場，建立穩定體能並享受專注呼吸的節奏。",
            "planned",
            15,
            "2027 春",
            None,
            None,
        ),
        (
            "訪談三位學長姐或獨立創作者並寫成專欄",
            "閱讀與藝術",
            "好奇他們如何摸索職涯與生活選擇，練習準備訪綱、深度傾聽與人物書寫。",
            "planned",
            0,
            "2027 春",
            None,
            None,
        ),
    ]

    for idx, exp in enumerate(sample_explorations):
        created_ts = (today - timedelta(days=70 - idx * 7)).isoformat() + "T12:00:00"
        cur.execute(
            """
            INSERT INTO explorations (title, category, description, status, progress, target_term, completed_at, reflection_post_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (*exp, created_ts),
        )

    # Seed growth milestones
    sample_milestones = [
        (
            f"{today.year}.{today.month:02d}",
            "啟動《拾光札記》公開輸出計畫",
            "親手完成具備寫作熱力圖與探索清單的個人部落格，正式開啟長期寫作實驗。",
            "輸出習慣",
            "✍️",
            1,
        ),
        (
            f"{today.year}.{(today.month - 1) if today.month > 1 else 12:02d}",
            "完成人生第一次跨系黑客松",
            "與設計、資工、企管夥伴合作 24 小時完成校園惜食原型，克服上台簡報恐懼。",
            "跨領域突破",
            "🚀",
            2,
        ),
        (
            f"{today.year}.09",
            "大三新學期：開始跨學院旁聽設計課",
            "主動寫信向設計系教授申請旁聽，打開視覺敘事與版面排版的新視窗。",
            "多元學習",
            "🎨",
            3,
        ),
        (
            f"{today.year}.07",
            "完成首次獨自火車東海岸慢旅",
            "三天兩夜不趕景點，在海邊小店寫完半本隨身筆記，學會享受獨處的自在。",
            "獨立探索",
            "🚂",
            4,
        ),
        (
            f"{today.year}.05",
            "擔任社團年度成果展策劃與文書",
            "從零統籌文案與活動流程，累積了與超過 20 位夥伴協作溝通的寶貴經驗。",
            "校園參與",
            "🌿",
            5,
        ),
    ]

    for m in sample_milestones:
        cur.execute(
            """
            INSERT INTO milestones (date_label, title, description, tag, icon, sort_order, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (*m, datetime.now().isoformat(timespec="seconds")),
        )


def get_habit_stats(conn):
    today = date.today()
    cur = conn.cursor()

    # Aggregate writing logs by date
    cur.execute(
        """
        SELECT log_date, SUM(word_count) as total_words, COUNT(*) as entry_count,
               GROUP_CONCAT(note, ' / ') as notes
        FROM writing_logs
        WHERE word_count > 0
        GROUP BY log_date
        ORDER BY log_date ASC
        """
    )
    rows = cur.fetchall()
    by_date = {
        r["log_date"]: {
            "words": r["total_words"] or 0,
            "count": r["entry_count"] or 0,
            "notes": r["notes"] or "",
        }
        for r in rows
    }

    active_dates = sorted(by_date.keys())
    active_set = set(active_dates)

    # Current streak: allow today or yesterday as starting anchor
    current_streak = 0
    cursor_day = today
    if cursor_day.isoformat() not in active_set:
        cursor_day = today - timedelta(days=1)
    while cursor_day.isoformat() in active_set:
        current_streak += 1
        cursor_day -= timedelta(days=1)

    # Longest streak
    longest_streak = 0
    running = 0
    prev_d = None
    for ds in active_dates:
        d = date.fromisoformat(ds)
        if prev_d is not None and (d - prev_d).days == 1:
            running += 1
        else:
            running = 1
        if running > longest_streak:
            longest_streak = running
        prev_d = d

    # This week (Monday to Sunday)
    week_start = today - timedelta(days=today.weekday())
    week_days_logged = sum(
        1
        for i in range(7)
        if (week_start + timedelta(days=i)).isoformat() in active_set
    )

    cur.execute(
        "SELECT COUNT(*) FROM posts WHERE status = 'published' AND substr(created_at, 1, 10) >= ?",
        (week_start.isoformat(),),
    )
    week_posts = cur.fetchone()[0]

    cur.execute("SELECT COALESCE(SUM(word_count), 0) FROM writing_logs")
    total_words = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM posts WHERE status = 'published'")
    total_posts = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM posts WHERE status = 'draft'")
    draft_count = cur.fetchone()[0]

    cur.execute("SELECT weekly_goal FROM settings WHERE id = 1")
    row_goal = cur.fetchone()
    weekly_goal = row_goal["weekly_goal"] if row_goal else 3

    # Build 20-week calendar heatmap aligned to Sunday-Saturday columns (140 days ending on Saturday of current week or today)
    # Align grid start to Sunday roughly 19 weeks ago so today sits cleanly in the last column
    days_since_sunday = (today.weekday() + 1) % 7
    current_week_sunday = today - timedelta(days=days_since_sunday)
    grid_start = current_week_sunday - timedelta(weeks=19)
    total_days = (today - grid_start).days + 1

    heatmap = []
    for i in range(total_days):
        d = grid_start + timedelta(days=i)
        ds = d.isoformat()
        info = by_date.get(ds)
        words = info["words"] if info else 0
        if words == 0:
            level = 0
        elif words < 200:
            level = 1
        elif words < 380:
            level = 2
        elif words < 600:
            level = 3
        else:
            level = 4

        heatmap.append(
            {
                "date": ds,
                "weekday": (d.weekday() + 1) % 7,  # 0=Sun .. 6=Sat
                "month": d.month,
                "day": d.day,
                "words": words,
                "count": info["count"] if info else 0,
                "notes": (info["notes"][:90] + "…") if info and len(info["notes"]) > 90 else (info["notes"] if info else ""),
                "level": level,
                "is_today": d == today,
            }
        )

    # Recent check-in logs
    cur.execute(
        """
        SELECT id, log_date, word_count, entry_type, note, post_id, created_at
        FROM writing_logs
        ORDER BY log_date DESC, id DESC
        LIMIT 12
        """
    )
    recent_logs = [dict(r) for r in cur.fetchall()]

    logged_today = today.isoformat() in active_set

    return {
        "today": today.isoformat(),
        "logged_today": logged_today,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "active_days": len(active_dates),
        "week_days_logged": week_days_logged,
        "week_posts": week_posts,
        "weekly_goal": weekly_goal,
        "total_words": total_words,
        "total_posts": total_posts,
        "draft_count": draft_count,
        "heatmap": heatmap,
        "recent_logs": recent_logs,
    }
