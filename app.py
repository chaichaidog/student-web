import json
import os
import re
import uuid
from datetime import date, datetime

import markdown
from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from database import (
    DATA_DIR,
    calculate_word_count,
    estimate_reading_time,
    get_db,
    get_habit_stats,
    init_db,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = (
    os.path.join(DATA_DIR, "uploads")
    if os.environ.get("DATA_DIR")
    else os.path.join(BASE_DIR, "static", "uploads")
)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024  # 8 MB upload limit


def render_safe_markdown(text: str) -> str:
    """Safely render Markdown to HTML while escaping raw HTML tags."""
    if not text:
        return ""
    lines = text.splitlines()
    escaped_lines = []
    in_code_block = False
    for line in lines:
        if line.strip().startswith("```"):
            in_code_block = not in_code_block
            escaped_lines.append(line)
            continue
        if in_code_block:
            escaped_lines.append(line)
            continue
        # Preserve leading blockquote markers `>` while escaping embedded HTML tags
        m = re.match(r"^(\s*(?:>\s*)+)(.*)$", line)
        if m:
            prefix, rest = m.group(1), m.group(2)
            rest = rest.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            escaped_lines.append(prefix + rest)
        else:
            safe = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            escaped_lines.append(safe)

    safe_md = "\n".join(escaped_lines)
    return markdown.markdown(
        safe_md,
        extensions=["fenced_code", "tables", "sane_lists", "nl2br"],
    )


def serialize_post(row, include_html=False):
    d = dict(row)
    try:
        d["tags"] = json.loads(d.get("tags") or "[]")
    except (ValueError, TypeError):
        d["tags"] = []
    d["date_display"] = (d.get("created_at") or "")[:10]
    if include_html:
        d["content_html"] = render_safe_markdown(d.get("content_md", ""))
    return d


def parse_tags(raw_tags):
    if isinstance(raw_tags, list):
        cleaned = [str(t).strip() for t in raw_tags if str(t).strip()]
    elif isinstance(raw_tags, str):
        cleaned = [t.strip() for t in re.split(r"[,，#]+", raw_tags) if t.strip()]
    else:
        cleaned = []
    return cleaned[:8]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"}), 200


@app.route("/uploads/<path:filename>")
def serve_upload(filename):
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/api/bootstrap", methods=["GET"])
def api_bootstrap():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("SELECT * FROM settings WHERE id = 1")
    settings = dict(cur.fetchone())

    cur.execute("SELECT * FROM posts ORDER BY created_at DESC, id DESC")
    posts = [serialize_post(r, include_html=False) for r in cur.fetchall()]

    cur.execute(
        """
        SELECT e.*, p.title AS reflection_post_title
        FROM explorations e
        LEFT JOIN posts p ON e.reflection_post_id = p.id
        ORDER BY
            CASE e.status WHEN 'in_progress' THEN 1 WHEN 'planned' THEN 2 ELSE 3 END,
            e.id DESC
        """
    )
    explorations = [dict(r) for r in cur.fetchall()]

    cur.execute("SELECT * FROM milestones ORDER BY sort_order ASC, id DESC")
    milestones = [dict(r) for r in cur.fetchall()]

    stats = get_habit_stats(conn)
    conn.close()

    return jsonify(
        {
            "settings": settings,
            "stats": stats,
            "posts": posts,
            "explorations": explorations,
            "milestones": milestones,
        }
    )


@app.route("/api/settings", methods=["PUT"])
def api_update_settings():
    data = request.get_json(silent=True) or {}
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM settings WHERE id = 1")
    current = dict(cur.fetchone())

    site_title = str(data.get("site_title", current["site_title"])).strip() or current["site_title"]
    issue_tag = str(data.get("issue_tag", current.get("issue_tag", ""))).strip() or "VOLLEYBALL · 國三 × 國二"
    hero_title = str(data.get("hero_title", current.get("hero_title", ""))).strip() or current.get("hero_title", "")
    subtitle = str(data.get("subtitle", current["subtitle"])).strip()
    author_name = str(data.get("author_name", current["author_name"])).strip() or current["author_name"]
    author_role = str(data.get("author_role", current["author_role"])).strip()
    author_bio = str(data.get("author_bio", current["author_bio"])).strip()
    avatar_text = str(data.get("avatar_text", current["avatar_text"])).strip()[:2] or author_name[:1]
    theme_preset = str(data.get("theme_preset", current.get("theme_preset", "journal"))).strip()
    if theme_preset not in ("journal", "court", "sky", "berry"):
        theme_preset = "journal"
    try:
        weekly_goal = max(1, min(7, int(data.get("weekly_goal", current["weekly_goal"]))))
    except (ValueError, TypeError):
        weekly_goal = current["weekly_goal"]

    cur.execute(
        """
        UPDATE settings
        SET site_title = ?, issue_tag = ?, hero_title = ?, subtitle = ?,
            author_name = ?, author_role = ?, author_bio = ?,
            weekly_goal = ?, avatar_text = ?, theme_preset = ?
        WHERE id = 1
        """,
        (
            site_title,
            issue_tag,
            hero_title,
            subtitle,
            author_name,
            author_role,
            author_bio,
            weekly_goal,
            avatar_text,
            theme_preset,
        ),
    )
    conn.commit()
    cur.execute("SELECT * FROM settings WHERE id = 1")
    updated = dict(cur.fetchone())
    stats = get_habit_stats(conn)
    conn.close()
    return jsonify({"settings": updated, "stats": stats})


@app.route("/api/posts", methods=["GET"])
def api_list_posts():
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()
    q = request.args.get("q", "").strip()

    conn = get_db()
    cur = conn.cursor()

    sql = "SELECT * FROM posts WHERE 1=1"
    params = []
    if category and category != "全部":
        sql += " AND category = ?"
        params.append(category)
    if status and status != "all":
        sql += " AND status = ?"
        params.append(status)
    if q:
        sql += " AND (title LIKE ? OR excerpt LIKE ? OR content_md LIKE ? OR tags LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like, like])
    sql += " ORDER BY created_at DESC, id DESC"

    cur.execute(sql, params)
    posts = [serialize_post(r, include_html=False) for r in cur.fetchall()]
    conn.close()
    return jsonify({"posts": posts})


@app.route("/api/posts/<int:post_id>", methods=["GET"])
def api_get_post(post_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return jsonify({"error": "找不到這篇文章"}), 404
    return jsonify({"post": serialize_post(row, include_html=True)})


@app.route("/api/posts", methods=["POST"])
def api_create_post():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    content_md = str(data.get("content_md", "")).strip()

    if not title or not content_md:
        return jsonify({"error": "請填寫文章標題與正文內容"}), 400

    excerpt = str(data.get("excerpt", "")).strip()
    if not excerpt:
        plain = re.sub(r"[#>*_`~\-\[\]()!]", "", content_md).replace("\n", " ").strip()
        excerpt = (plain[:110] + "…") if len(plain) > 110 else plain

    category = str(data.get("category", "校園日常")).strip() or "校園日常"
    tags = parse_tags(data.get("tags", []))
    mood = str(data.get("mood", "☀️ 充實")).strip() or "☀️ 充實"
    cover_theme = str(data.get("cover_theme", "sage")).strip() or "sage"
    cover_image = str(data.get("cover_image", "")).strip()
    status = "draft" if data.get("status") == "draft" else "published"
    is_featured = 1 if data.get("is_featured") else 0

    wc = calculate_word_count(content_md)
    rt = estimate_reading_time(wc)
    now_iso = datetime.now().isoformat(timespec="seconds")

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO posts (title, excerpt, content_md, category, tags, mood, cover_theme, cover_image,
                           word_count, reading_time, is_featured, status, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            title,
            excerpt,
            content_md,
            category,
            json.dumps(tags, ensure_ascii=False),
            mood,
            cover_theme,
            cover_image,
            wc,
            rt,
            is_featured,
            status,
            now_iso,
            now_iso,
        ),
    )
    post_id = cur.lastrowid

    # Auto-record writing log when published (or even draft with substantial words)
    if status == "published":
        cur.execute(
            """
            INSERT INTO writing_logs (log_date, word_count, entry_type, note, post_id, created_at)
            VALUES (?, ?, 'post', ?, ?, ?)
            """,
            (date.today().isoformat(), max(wc, 1), f"發布文章《{title}》", post_id, now_iso),
        )

    conn.commit()
    cur.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    post = serialize_post(cur.fetchone(), include_html=True)
    stats = get_habit_stats(conn)
    conn.close()

    return jsonify({"post": post, "stats": stats}), 201


@app.route("/api/posts/<int:post_id>", methods=["PUT"])
def api_update_post(post_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "找不到這篇文章"}), 404

    title = str(data.get("title", existing["title"])).strip()
    content_md = str(data.get("content_md", existing["content_md"])).strip()
    if not title or not content_md:
        conn.close()
        return jsonify({"error": "標題與正文不可為空"}), 400

    excerpt = str(data.get("excerpt", existing["excerpt"])).strip()
    if not excerpt:
        plain = re.sub(r"[#>*_`~\-\[\]()!]", "", content_md).replace("\n", " ").strip()
        excerpt = (plain[:110] + "…") if len(plain) > 110 else plain

    category = str(data.get("category", existing["category"])).strip() or "校園日常"
    tags = parse_tags(data["tags"]) if "tags" in data else json.loads(existing["tags"] or "[]")
    mood = str(data.get("mood", existing["mood"])).strip() or existing["mood"]
    cover_theme = str(data.get("cover_theme", existing["cover_theme"])).strip() or existing["cover_theme"]
    cover_image = str(data.get("cover_image", existing["cover_image"])).strip()
    status = "draft" if data.get("status", existing["status"]) == "draft" else "published"
    is_featured = 1 if data.get("is_featured", existing["is_featured"]) else 0

    wc = calculate_word_count(content_md)
    rt = estimate_reading_time(wc)
    now_iso = datetime.now().isoformat(timespec="seconds")

    cur.execute(
        """
        UPDATE posts
        SET title = ?, excerpt = ?, content_md = ?, category = ?, tags = ?, mood = ?,
            cover_theme = ?, cover_image = ?, word_count = ?, reading_time = ?,
            is_featured = ?, status = ?, updated_at = ?
        WHERE id = ?
        """,
        (
            title,
            excerpt,
            content_md,
            category,
            json.dumps(tags, ensure_ascii=False),
            mood,
            cover_theme,
            cover_image,
            wc,
            rt,
            is_featured,
            status,
            now_iso,
            post_id,
        ),
    )

    # If transitioning from draft to published, add a writing log
    if existing["status"] == "draft" and status == "published":
        cur.execute(
            """
            INSERT INTO writing_logs (log_date, word_count, entry_type, note, post_id, created_at)
            VALUES (?, ?, 'post', ?, ?, ?)
            """,
            (date.today().isoformat(), max(wc, 1), f"發布文章《{title}》", post_id, now_iso),
        )

    conn.commit()
    cur.execute("SELECT * FROM posts WHERE id = ?", (post_id,))
    post = serialize_post(cur.fetchone(), include_html=True)
    stats = get_habit_stats(conn)
    conn.close()

    return jsonify({"post": post, "stats": stats})


@app.route("/api/posts/<int:post_id>", methods=["DELETE"])
def api_delete_post(post_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    if cur.rowcount == 0:
        conn.close()
        return jsonify({"error": "找不到這篇文章"}), 404
    conn.commit()
    stats = get_habit_stats(conn)
    conn.close()
    return jsonify({"deleted": True, "stats": stats})


@app.route("/api/checkins", methods=["POST"])
def api_create_checkin():
    data = request.get_json(silent=True) or {}
    note = str(data.get("note", "")).strip()
    if not note:
        return jsonify({"error": "寫下至少一句今日靈感或紀錄再打卡吧！"}), 400

    log_date = str(data.get("log_date", date.today().isoformat())).strip()
    try:
        date.fromisoformat(log_date)
    except ValueError:
        log_date = date.today().isoformat()

    raw_wc = data.get("word_count")
    computed_wc = calculate_word_count(note)
    try:
        word_count = max(int(raw_wc), computed_wc, 10) if raw_wc is not None and str(raw_wc).strip() != "" else max(computed_wc, 20)
    except (ValueError, TypeError):
        word_count = max(computed_wc, 20)

    now_iso = datetime.now().isoformat(timespec="seconds")
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO writing_logs (log_date, word_count, entry_type, note, post_id, created_at)
        VALUES (?, ?, 'checkin', ?, NULL, ?)
        """,
        (log_date, word_count, note, now_iso),
    )
    conn.commit()
    stats = get_habit_stats(conn)
    conn.close()
    return jsonify({"stats": stats}), 201


@app.route("/api/checkins/<int:log_id>", methods=["PUT"])
def api_update_checkin(log_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM writing_logs WHERE id = ?", (log_id,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "找不到這筆打卡紀錄"}), 404

    note = str(data.get("note", existing["note"])).strip()
    if not note:
        conn.close()
        return jsonify({"error": "打卡內容不可為空"}), 400

    log_date = str(data.get("log_date", existing["log_date"])).strip()
    try:
        date.fromisoformat(log_date)
    except ValueError:
        log_date = existing["log_date"]

    raw_wc = data.get("word_count")
    computed_wc = calculate_word_count(note)
    try:
        word_count = (
            max(int(raw_wc), 10)
            if raw_wc is not None and str(raw_wc).strip() != ""
            else max(computed_wc, 20)
        )
    except (ValueError, TypeError):
        word_count = existing["word_count"]

    cur.execute(
        """
        UPDATE writing_logs
        SET log_date = ?, word_count = ?, note = ?
        WHERE id = ?
        """,
        (log_date, word_count, note, log_id),
    )
    conn.commit()
    stats = get_habit_stats(conn)
    conn.close()
    return jsonify({"stats": stats})


@app.route("/api/checkins/<int:log_id>", methods=["DELETE"])
def api_delete_checkin(log_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM writing_logs WHERE id = ?", (log_id,))
    conn.commit()
    stats = get_habit_stats(conn)
    conn.close()
    return jsonify({"deleted": True, "stats": stats})


@app.route("/api/explorations", methods=["POST"])
def api_create_exploration():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    if not title:
        return jsonify({"error": "請輸入探索目標名稱"}), 400

    category = str(data.get("category", "跨領域技能")).strip() or "跨領域技能"
    description = str(data.get("description", "")).strip()
    status = data.get("status", "planned")
    if status not in ("planned", "in_progress", "completed"):
        status = "planned"

    try:
        progress = max(0, min(100, int(data.get("progress", 100 if status == "completed" else 0))))
    except (ValueError, TypeError):
        progress = 100 if status == "completed" else 0

    if status == "completed":
        progress = 100
    target_term = str(data.get("target_term", "本學期")).strip() or "本學期"
    completed_at = date.today().isoformat() if status == "completed" else None
    reflection_post_id = data.get("reflection_post_id") or None
    now_iso = datetime.now().isoformat(timespec="seconds")

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO explorations (title, category, description, status, progress, target_term, completed_at, reflection_post_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (title, category, description, status, progress, target_term, completed_at, reflection_post_id, now_iso),
    )
    eid = cur.lastrowid
    conn.commit()
    cur.execute(
        """
        SELECT e.*, p.title AS reflection_post_title
        FROM explorations e
        LEFT JOIN posts p ON e.reflection_post_id = p.id
        WHERE e.id = ?
        """,
        (eid,),
    )
    item = dict(cur.fetchone())
    conn.close()
    return jsonify({"exploration": item}), 201


@app.route("/api/explorations/<int:exp_id>", methods=["PUT"])
def api_update_exploration(exp_id):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM explorations WHERE id = ?", (exp_id,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "找不到這項探索目標"}), 404

    title = str(data.get("title", existing["title"])).strip() or existing["title"]
    category = str(data.get("category", existing["category"])).strip() or existing["category"]
    description = str(data.get("description", existing["description"])).strip()
    status = data.get("status", existing["status"])
    if status not in ("planned", "in_progress", "completed"):
        status = existing["status"]

    try:
        progress = max(0, min(100, int(data.get("progress", existing["progress"]))))
    except (ValueError, TypeError):
        progress = existing["progress"]

    if status == "completed":
        progress = 100
        completed_at = existing["completed_at"] or date.today().isoformat()
    elif status == "planned" and "progress" not in data:
        progress = 0
        completed_at = None
    else:
        completed_at = None

    target_term = str(data.get("target_term", existing["target_term"])).strip() or existing["target_term"]
    reflection_post_id = data.get("reflection_post_id", existing["reflection_post_id"]) or None

    cur.execute(
        """
        UPDATE explorations
        SET title = ?, category = ?, description = ?, status = ?, progress = ?,
            target_term = ?, completed_at = ?, reflection_post_id = ?
        WHERE id = ?
        """,
        (title, category, description, status, progress, target_term, completed_at, reflection_post_id, exp_id),
    )
    conn.commit()
    cur.execute(
        """
        SELECT e.*, p.title AS reflection_post_title
        FROM explorations e
        LEFT JOIN posts p ON e.reflection_post_id = p.id
        WHERE e.id = ?
        """,
        (exp_id,),
    )
    item = dict(cur.fetchone())
    conn.close()
    return jsonify({"exploration": item})


@app.route("/api/explorations/<int:exp_id>", methods=["DELETE"])
def api_delete_exploration(exp_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM explorations WHERE id = ?", (exp_id,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": True})


@app.route("/api/milestones", methods=["POST"])
def api_create_milestone():
    data = request.get_json(silent=True) or {}
    title = str(data.get("title", "")).strip()
    date_label = str(data.get("date_label", date.today().strftime("%Y.%m"))).strip()
    if not title:
        return jsonify({"error": "請輸入里程碑標題"}), 400

    description = str(data.get("description", "")).strip()
    tag = str(data.get("tag", "成長里程碑")).strip() or "成長里程碑"
    icon = str(data.get("icon", "🌱")).strip() or "🌱"

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COALESCE(MIN(sort_order), 1) - 1 FROM milestones")
    next_order = cur.fetchone()[0]

    cur.execute(
        """
        INSERT INTO milestones (date_label, title, description, tag, icon, sort_order, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (date_label, title, description, tag, icon, next_order, datetime.now().isoformat(timespec="seconds")),
    )
    mid = cur.lastrowid
    conn.commit()
    cur.execute("SELECT * FROM milestones WHERE id = ?", (mid,))
    milestone = dict(cur.fetchone())
    conn.close()
    return jsonify({"milestone": milestone}), 201


@app.route("/api/milestones/<int:mid>", methods=["PUT"])
def api_update_milestone(mid):
    data = request.get_json(silent=True) or {}
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM milestones WHERE id = ?", (mid,))
    existing = cur.fetchone()
    if not existing:
        conn.close()
        return jsonify({"error": "找不到這個里程碑"}), 404

    title = str(data.get("title", existing["title"])).strip()
    if not title:
        conn.close()
        return jsonify({"error": "里程碑標題不可為空"}), 400

    date_label = str(data.get("date_label", existing["date_label"])).strip() or existing["date_label"]
    description = str(data.get("description", existing["description"])).strip()
    tag = str(data.get("tag", existing["tag"])).strip() or "成長里程碑"
    icon = str(data.get("icon", existing["icon"])).strip() or "🏐"

    cur.execute(
        """
        UPDATE milestones
        SET date_label = ?, title = ?, description = ?, tag = ?, icon = ?
        WHERE id = ?
        """,
        (date_label, title, description, tag, icon, mid),
    )
    conn.commit()
    cur.execute("SELECT * FROM milestones WHERE id = ?", (mid,))
    milestone = dict(cur.fetchone())
    conn.close()
    return jsonify({"milestone": milestone})


@app.route("/api/milestones/<int:mid>", methods=["DELETE"])
def api_delete_milestone(mid):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM milestones WHERE id = ?", (mid,))
    conn.commit()
    conn.close()
    return jsonify({"deleted": True})


@app.route("/api/upload", methods=["POST"])
def api_upload_image():
    if "file" not in request.files:
        return jsonify({"error": "沒有選擇圖片檔案"}), 400
    f = request.files["file"]
    if not f or not f.filename:
        return jsonify({"error": "無效的檔案名稱"}), 400
    ext = f.filename.rsplit(".", 1)[-1].lower() if "." in f.filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({"error": "僅支援 PNG、JPG、WEBP 或 GIF 圖片"}), 400

    safe_base = secure_filename(f.filename.rsplit(".", 1)[0])[:30] or "cover"
    unique_name = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}_{safe_base}.{ext}"
    save_path = os.path.join(UPLOAD_FOLDER, unique_name)
    f.save(save_path)
    return jsonify({"url": f"/uploads/{unique_name}"}), 201


@app.route("/api/render-markdown", methods=["POST"])
def api_render_markdown():
    data = request.get_json(silent=True) or {}
    content = str(data.get("content_md", ""))
    wc = calculate_word_count(content)
    return jsonify(
        {
            "html": render_safe_markdown(content),
            "word_count": wc,
            "reading_time": estimate_reading_time(wc),
        }
    )


init_db()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    app.run(host=host, port=port, debug=False)
