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


def _ensure_column(cur, table: str, column: str, ddl: str):
    cur.execute(f"PRAGMA table_info({table})")
    cols = {row[1] for row in cur.fetchall()}
    if column not in cols:
        cur.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            site_title TEXT NOT NULL DEFAULT '拾光排球札記',
            issue_tag TEXT NOT NULL DEFAULT 'VOLLEYBALL · 國三 × 國二',
            hero_title TEXT NOT NULL DEFAULT '在球場上全力起跳，\n也在生活裡寫下閃亮的成長。',
            subtitle TEXT NOT NULL DEFAULT '國三 × 國二女排女孩的校園日常與多元探索',
            author_name TEXT NOT NULL DEFAULT '國三學姊 × 國二學妹',
            author_role TEXT NOT NULL DEFAULT '國中女排校隊 · 場上拚搏與課餘探索',
            author_bio TEXT NOT NULL DEFAULT '從清晨體育館的哨聲、放學後的魚躍救球，到段考前的互助筆記與週末小探索，我們用文字記錄國中排球隊最熱血、也最溫柔的青春。',
            weekly_goal INTEGER NOT NULL DEFAULT 3,
            avatar_text TEXT NOT NULL DEFAULT '排',
            theme_preset TEXT NOT NULL DEFAULT 'journal'
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            excerpt TEXT NOT NULL DEFAULT '',
            content_md TEXT NOT NULL,
            category TEXT NOT NULL DEFAULT '排球日常',
            tags TEXT NOT NULL DEFAULT '[]',
            mood TEXT NOT NULL DEFAULT '🏐 熱血',
            cover_theme TEXT NOT NULL DEFAULT 'terracotta',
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
            category TEXT NOT NULL DEFAULT '排球突破',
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
            icon TEXT NOT NULL DEFAULT '🏐',
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );
        """
    )

    # Smooth migration for older databases
    _ensure_column(cur, "settings", "issue_tag", "TEXT NOT NULL DEFAULT 'VOLLEYBALL · 國三 × 國二'")
    _ensure_column(cur, "settings", "hero_title", "TEXT NOT NULL DEFAULT '在球場上全力起跳，\n也在生活裡寫下閃亮的成長。'")
    _ensure_column(cur, "settings", "theme_preset", "TEXT NOT NULL DEFAULT 'journal'")

    # Seed settings if empty
    cur.execute("SELECT COUNT(*) FROM settings")
    if cur.fetchone()[0] == 0:
        cur.execute(
            """
            INSERT INTO settings (
                id, site_title, issue_tag, hero_title, subtitle,
                author_name, author_role, author_bio, weekly_goal, avatar_text, theme_preset
            )
            VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "拾光排球札記",
                "VOLLEYBALL · 國三 × 國二",
                "在球場上全力起跳，\n也在生活裡寫下閃亮的成長。",
                "國三 × 國二女排女孩的校園日常與多元探索",
                "國三學姊 × 國二學妹",
                "國中女排校隊 · 場上拚搏與課餘探索",
                "從清晨體育館的哨聲、放學後的魚躍救球，到段考前的互助筆記與週末小探索，我們用文字記錄國中排球隊最熱血、也最溫柔的青春。",
                3,
                "排",
                "journal",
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
            "title": "為什麼我們國三和國二一起開了這個部落格：把練球與青春都好好留下來",
            "excerpt": "每次練完球總是累到只想躺平，但回頭看才發現，那些一起流汗、喊聲和偷笑的日子，如果沒有寫下來就太可惜了。",
            "category": "成長反思",
            "tags": ["女排日常", "輸出習慣", "學姊學妹"],
            "mood": "🏐 熱血",
            "cover_theme": "terracotta",
            "is_featured": 1,
            "content_md": """## 球場上的默契，也想延續到文字裡

身為國三和國二的排球隊員，我們平常的生活幾乎被**晨練、上課、放學練球、段考和寫作業**塞得滿滿的。國三學姊正面臨會考倒數和最後一年的聯賽，國二學妹則剛開始接下主力位置、學著在場上大聲指揮。

> 「每一顆救起來的球都有痕跡，每一次寫下來的想法，也會變成以後最珍貴的加油站。」

所以我們約定好，把這個部落格當成共同的**成長手帳**：

1. **練球復盤**：記下今天接發球哪裡穩了、舉球節奏怎麼配合得更順。
2. **課業與生活**：分享考前衝刺的小方法、喜歡的書和音樂，還有校園裡的可愛小事。
3. **多元探索**：除了排球，我們也想試試攝影、手繪海報、烘焙和各種新鮮事！

## 給自己的小小約定

不一定要寫很長，哪怕今天練完球只寫下 150 字的心得或三句靈感打卡，只要持續累積，就能在熱力圖上看到自己一路發光的軌跡！""",
        },
        {
            "days_ago": 2,
            "title": "縣市聯賽預賽復盤：第二局落後 6 分逆轉，我們靠的是「不放棄的喊聲」",
            "excerpt": "原本以為第二局要被對手拉開了，結果學妹一記超穩的接發球加上連續發球得分，把全隊氣勢整個拉回來！",
            "category": "排球日常",
            "tags": ["聯賽紀錄", "團隊默契", "逆轉勝"],
            "mood": "🔥 突破",
            "cover_theme": "sage",
            "is_featured": 1,
            "content_md": """## 比分落後時，場上最需要的是安定的聲音

這場預賽第二局中段，我們一度以 `11:17` 落後，大家的腳步明顯變重、發球也有點緊繃。教練叫暫停的時候沒有罵人，只說了一句：

> 「看彼此的眼睛，把下一顆一傳送高，我們一分一分咬回來！」

### 轉折點的三個關鍵

- **國二自由球員的魚躍救球**：那顆原本要落地的吊球被硬生生救起來，整個場邊尖叫到快掀翻體育館屋頂。
- **國三舉球員的冷靜配球**：連續兩球果斷背飛給快攻，成功打亂對方的雙人攔網。
- **板凳區不停歇的加油歌**：每次得分大家圍成圈擊掌，緊張感一下就變成滿滿的信任。

### 下週訓練調整清單

1. 模擬 18 分後的關鍵發球抗壓練習
2. 加強二傳與大砲位修正球的溝通暗號
3. 賽後確實做好 15 分鐘伸展與冰敷

贏下賽末點大家抱在一起跳的時候，真的覺得平常跑的每一趟折返跑都值得了！""",
        },
        {
            "days_ago": 6,
            "title": "國三會考衝刺 × 放學練球：我們整理出來的「不熬夜時間表」",
            "excerpt": "很多人問練校隊會不會影響功課，其實時間越緊，反而越學會把每一段零碎時間用得剛剛好的方法。",
            "category": "讀書與會考",
            "tags": ["時間管理", "會考筆記", "練球平衡"],
            "mood": "☕ 沉澱",
            "cover_theme": "slate",
            "is_featured": 0,
            "content_md": """## 練球不是讀書的阻力，而是專注力的開關

以前段考前都會超焦慮，覺得練完球回家都七點了，書一定念不完。後來國三學姊帶著國二學妹一起調整節奏，發現只要抓對節點，效率反而比假日發呆一整天高很多：

### 我們的平日節奏表

- **早自習前 15 分鐘**：背 10 個英文單字或看一頁理化重點公式。
- **午休前 10 分鐘**：把早上課堂最容易錯的 2 題數學抄進錯題本，然後安心趴下睡午覺。
- **放學練球 16:15–18:00**：全心投入球場，把腦袋的考試壓力隨著汗水全部排空。
- **晚上 19:30–21:30**：用 25 分鐘番茄鐘衝兩輪主科，22:00 前一定收書包準備睡覺！

> 充足的睡眠不只會長高、讓跳躍力更好，也能讓白天的記憶力更清楚。""",
        },
        {
            "days_ago": 11,
            "title": "校園小角落攝影實驗：用手機拍下黃昏五點半的排球場光影",
            "excerpt": "練完球收拾球車時抬頭一看，夕陽把球網和操場跑道染成溫柔的橘金色，順手開啟了我們的多元探索小企劃。",
            "category": "多元探索",
            "tags": ["手機攝影", "校園風景", "黃昏球場"],
            "mood": "✨ 靈感",
            "cover_theme": "ochre",
            "is_featured": 0,
            "content_md": """## 除了打球，我們也想練習「觀察生活」

美術課老師教我們「三分構圖法」和「逆光剪影」，這週放學收球時我們就拿手機在室外球場試拍了十幾張：

### 最喜歡的三個畫面

1. **球網上的夕陽格紋**：蹲低從下往上拍，天空的橘粉色穿過網格特別像日系青春電影。
2. **排球車與運動鞋排排站**：一字排開的球鞋雖然都有磨損痕跡，但每雙都超有故事感。
3. **跑道邊的鳳凰木影子**：風吹過的時候影子晃來晃去，大家笑說這就是下課最療癒的時刻。

下次我們打算挑戰幫每位隊友拍一張專屬的「球場背影照」，等國三畢業時做成一本紀念小冊子！""",
        },
        {
            "days_ago": 16,
            "title": "給國二學妹的悄悄話：剛接下先發位置會緊張，其實超正常的！",
            "excerpt": "記得去年剛升國二第一次打正式比賽，發球時手抖到差點拋歪。想把這一年學到的心情整理送給正在努力的妳們。",
            "category": "校園生活",
            "tags": ["學姊學妹", "心態調整", "排球女孩"],
            "mood": "🌱 成長",
            "cover_theme": "clay",
            "is_featured": 0,
            "content_md": """## 失誤一球沒關係，重要的是下一球還敢要球

昨天練習賽結束，看到國二學妹因為一顆接發球失誤偷偷紅了眼眶。其實國三學姊去年也是一模一樣，總覺得自己沒接好就害全隊丟分。

### 三個讓自己快點穩下來的小儀式

- **深呼吸拍兩下手掌**：把剛才那一球的懊惱留在原地，不要帶進下一球。
- **主動喊出「我的！」**：聲音喊出來，身體反而會自然動起來。
- **看一眼身邊的隊友**：排球是六個人的運動，沒人需要一個人扛下全部。

看著你們從一開始連低手對牆都接不到十下，到現在可以跟學姊打出漂亮的快攻配合，真的進步超多！我們一起繼續加油 🏐""",
        },
        {
            "days_ago": 23,
            "title": "週末烘焙初體驗：幫排球隊做出 20 顆手工檸檬瑪德蓮當賽前點心",
            "excerpt": "趁著沒有晨練的星期六下午，三個人擠在廚房裡秤麵粉、刨檸檬皮，雖然第一盤烤得有點焦，但第二盤香氣超犯規！",
            "category": "多元探索",
            "tags": ["週末烘焙", "隊友日常", "生活實驗"],
            "mood": "☀️ 開心",
            "cover_theme": "sage",
            "is_featured": 0,
            "content_md": """## 走出球場的另一種團隊合作

家政課做完杯子蛋糕後大家整個迷上烘焙，這個週末決定挑戰清爽的**檸檬瑪德蓮**，打算星期一帶去學校當練球後的能量點心。

### 廚房裡的小插曲

- 有人把糖粉誤認成低筋麵粉，還好開動前先偷舔了一口發現甜甜的！
- 第一次烤忘記預熱夠久，小肚子沒有鼓起來；調整溫度到 180 度烤 11 分鐘後，第二盤成功烤出超可愛的凸肚臍！

禮拜一練完球大家一人拿一顆配冰豆漿，一致通過下次要挑戰抹茶和巧克力口味！""",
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

    # Seed realistic daily writing check-ins across the last ~100 days (active streak ending today)
    checkin_patterns = [
        (1, 210, "放學加練 30 顆跳發，手臂痠但發球過網率比上週穩很多！"),
        (3, 185, "和國三學姊一起整理理化錯題本，順便練習舉球手型。"),
        (4, 240, "晨練體能跑完 8 圈操場，意外發現呼吸節奏抓得比以前順。"),
        (5, 160, "記下今天國文課老師分享的散文句子，覺得超適合拿來寫比賽心得。"),
        (7, 290, "跟隊友在合作社買豆漿聊天，討論校慶園遊會攤位點子。"),
        (9, 220, "整理第二次段考英文單字與閱讀測驗易錯題筆記。"),
        (10, 175, "練習接扣球防禦站位，記住膝蓋要再壓低一點。"),
        (13, 310, "寫下友誼賽賽後復盤：二傳修正球的角度抓得更準了。"),
        (14, 190, "幫排球隊海報手繪排球女孩插圖草稿！"),
        (18, 260, "看完一場女排職業賽精華，把喜歡的快攻戰術畫在筆記本裡。"),
        (20, 205, "段考前晚讀書打卡：完成數學兩回考古題＋伸展 15 分鐘。"),
        (22, 340, "記錄週末烘焙食譜筆記，下次想試做布朗尼給隊友吃。"),
        (26, 230, "體育課班際排球賽當裁判初體驗，學會從另一種角度看比賽。"),
        (29, 195, "整理國二、國三練球加油口號清單。"),
        (33, 280, "寫完閱讀心得《排球少年教會我們的事》草稿。"),
        (37, 210, "早自習默寫完兩篇文言文，放學練完球超有成就感。"),
        (41, 350, "記下校外友誼賽認識別校隊友的可愛互動。"),
        (46, 245, "練習用手機慢動作錄影檢視自己扣球起跳步伐。"),
        (51, 295, "暑假集訓結束小總結：大家曬黑一圈但默契大升級！"),
        (58, 320, "寫下新學期的排球目標與課業平衡計畫。"),
        (65, 220, "和隊友去圖書館自習一下午，一起完成暑假作業。"),
        (72, 275, "記錄第一次成功打出直線扣球的開心瞬間！"),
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

    # Seed diverse campus & volleyball explorations (Bucket List)
    sample_explorations = [
        (
            "縣市排球聯賽闖進前四強並拍下全隊大合照",
            "排球突破",
            "國三學姊最後一年聯賽 × 國二學妹主力合體，把平常晨練與放學的默契完整發揮出來！",
            "in_progress",
            70,
            "本學期",
            None,
            post_ids[1],
        ),
        (
            "連續 10 顆定點發球精準落點挑戰",
            "排球突破",
            "每天練球結束多練 15 分鐘發球，穩定把球送到對方後排角落。",
            "in_progress",
            60,
            "本學期",
            None,
            None,
        ),
        (
            "用手機完成《黃昏球場》12 張校園攝影集",
            "興趣探索",
            "學習光影構圖，把體育館、球網、運動鞋和隊友的背影記錄成青春相簿。",
            "in_progress",
            45,
            "這學年",
            None,
            post_ids[3],
        ),
        (
            "親手烘焙手作點心慰勞全隊隊友",
            "隊友回憶",
            "利用週末一起學做檸檬瑪德蓮和餅乾，當作賽前和練球後的能量補給！",
            "completed",
            100,
            "本學期",
            (today - timedelta(days=23)).isoformat(),
            post_ids[5],
        ),
        (
            "建立國三 × 國二互助讀書會，段考全員進步",
            "學習挑戰",
            "分享數學與理化錯題本、考前兩週一起在圖書館自習，兼顧課業與排球！",
            "in_progress",
            55,
            "本學期",
            None,
            post_ids[2],
        ),
        (
            "設計一張專屬我們女排隊的手繪加油海報與隊徽",
            "興趣探索",
            "結合美術課學到的字體設計與插畫，在校慶或比賽場邊掛出專屬應援布條。",
            "planned",
            20,
            "下學期",
            None,
            None,
        ),
        (
            "在校園運動會或園遊會一起策劃趣味攤位",
            "校園生活",
            "和班上同學與排球隊友一起發想好玩的小遊戲或手工飲品攤，留下熱血回憶。",
            "planned",
            10,
            "本學年",
            None,
            None,
        ),
        (
            "完成 30 天寫作打卡計畫，記錄成長與思考",
            "學習挑戰",
            "養成每天至少寫下三句觀察或練球反思的輸出習慣，讓文字成為自己的超能力。",
            "in_progress",
            50,
            "本學期",
            None,
            post_ids[0],
        ),
    ]

    for idx, exp in enumerate(sample_explorations):
        created_ts = (today - timedelta(days=60 - idx * 6)).isoformat() + "T12:00:00"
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
            "開啟《拾光排球札記》青春部落格",
            "國三學姊與國二學妹一起開始用文字記錄練球日常、段考甘苦與課餘多元探索。",
            "輸出習慣",
            "✍️",
            1,
        ),
        (
            f"{today.year}.{(today.month - 1) if today.month > 1 else 12:02d}",
            "縣市聯賽預賽落後 6 分逆轉勝",
            "全隊不放棄的喊聲與漂亮救球逆轉戰局，成為這個學期最熱血的比賽回憶！",
            "排球突破",
            "🏐",
            2,
        ),
        (
            f"{today.year}.09",
            "新學期開學：國三帶領國二組成全新先發陣容",
            "學姊開始分享場上指揮與配球經驗，學妹勇敢接下先發任務，默契越練越好。",
            "團隊成長",
            "🌱",
            3,
        ),
        (
            f"{today.year}.08",
            "完成 14 天暑期女排魔鬼集訓",
            "每天頂著大太陽練習接發球與體能，雖然曬黑一圈但全隊感情更緊密了！",
            "熱血集訓",
            "🔥",
            4,
        ),
        (
            f"{today.year}.06",
            "期末同樂會與手作點心分享日",
            "考完期末考後全隊一起聚餐、交換手寫加油小卡，約好新學年繼續一起拚！",
            "隊友回憶",
            "✨",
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

    current_streak = 0
    cursor_day = today
    if cursor_day.isoformat() not in active_set:
        cursor_day = today - timedelta(days=1)
    while cursor_day.isoformat() in active_set:
        current_streak += 1
        cursor_day -= timedelta(days=1)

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
                "weekday": (d.weekday() + 1) % 7,
                "month": d.month,
                "day": d.day,
                "words": words,
                "count": info["count"] if info else 0,
                "notes": (info["notes"][:90] + "…") if info and len(info["notes"]) > 90 else (info["notes"] if info else ""),
                "level": level,
                "is_today": d == today,
            }
        )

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
