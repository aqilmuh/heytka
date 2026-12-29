# Drafted with AI assistance (Claude).
import os
import textwrap
from contextlib import closing, contextmanager
import psycopg2
from psycopg2.extras import execute_values
from functools import wraps
from math import cos, pi, sin

from cs50 import SQL
from flask import Flask, abort, flash, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__, static_folder="public/static", static_url_path="/static")
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.secret_key = os.environ["SECRET_KEY"]

DATABASE_URL = os.environ["DATABASE_URL"]
db = SQL(DATABASE_URL)


@contextmanager
def transaction():
    """Give a database cursor. Saves everything at the end, or nothing on an error."""
    dsn = DATABASE_URL.replace("+psycopg2", "")
    with closing(psycopg2.connect(dsn)) as con, con, con.cursor() as cur:
        yield cur

SUBJECTS = {"matematika": "Matematika", "bahasa-indonesia": "Bahasa Indonesia"}
TIME_LIMIT = 75 * 60  # seconds
MAX_QUESTIONS = 30


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("user_id") is None:
            return redirect("/login")
        return f(*args, **kwargs)
    return wrapper


def get_attempt(attempt_id):
    """Return the attempt only if it belongs to the logged-in user."""
    # elapsed = seconds since the start (stops at the pause time), minus earlier pauses
    rows = db.execute(
        """SELECT *, CAST(EXTRACT(EPOCH FROM
                  (COALESCE(paused_at, now() AT TIME ZONE 'utc') - started_at)) AS INTEGER)
                  - paused_seconds AS elapsed
           FROM attempts WHERE id = ? AND user_id = ?""",
        attempt_id, session["user_id"])
    if not rows:
        abort(404)
    return rows[0]


def get_questions(attempt_id):
    questions = db.execute(
        """SELECT q.*, s.body AS stimulus, aq.is_correct AS result FROM attempt_questions aq
           JOIN questions q ON q.id = aq.question_id
           LEFT JOIN stimuli s ON s.id = q.stimulus_id
           WHERE aq.attempt_id = ? ORDER BY aq.position""",
        attempt_id)
    for q in questions:
        # Each option also carries what this attempt selected (NULL = not answered)
        q["options"] = db.execute(
            """SELECT o.*, a.selected FROM options o
               LEFT JOIN answers a ON a.option_id = o.id AND a.attempt_id = ?
               WHERE o.question_id = ? ORDER BY o.id""",
            attempt_id, q["id"])
    return questions


IMAGES = {
    "404.webp",
    "monday-celebrating.webp", "monday-encouraging.webp",
    "monday-practicing.webp", "monday-studying.webp",
    "subject-bahasa-indonesia.webp", "subject-matematika.webp",
}
app.jinja_env.globals["has_image"] = lambda name: name in IMAGES


def question_image(question_id):
    """Path of static/images/questions/<id>.png (or jpg, webp), if you added one."""
    for ext in ("png", "jpg", "jpeg", "webp"):
        name = f"images/questions/{question_id}.{ext}"
        if os.path.exists(os.path.join(app.static_folder, name)):
            return name


app.jinja_env.globals["question_image"] = question_image


@app.template_filter("topic")
def topic_name(topic):
    return {"data_peluang": "Data dan peluang"}.get(topic, topic.replace("_", " ").capitalize())


@app.errorhandler(404)
def not_found(error):
    return render_template("404.html"), 404


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):  # already logged in
        return redirect("/")
    if request.method == "POST":
        username = request.form.get("username", "").strip().lower()
        password = request.form.get("password", "")
        if not username or len(password) < 8:
            flash("Enter a username and a password of 8+ characters.")
        else:
            try:
                with transaction() as cur:
                    cur.execute(
                        "INSERT INTO users (username, password_hash) VALUES (%s, %s) RETURNING id",
                        (username, generate_password_hash(password)))
                    user_id = cur.fetchone()[0]
            except psycopg2.IntegrityError:
                flash("That username is taken.")
            else:
                session.clear()
                session["user_id"] = user_id
                session["username"] = username
                return redirect("/")
    return render_template("auth.html", title="Register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):  # already logged in
        return redirect("/")
    if request.method == "POST":
        rows = db.execute("SELECT * FROM users WHERE username = ?",
                          request.form.get("username", "").strip().lower())
        if rows and check_password_hash(rows[0]["password_hash"],
                                        request.form.get("password", "")):
            session.clear()
            session["user_id"] = rows[0]["id"]
            session["username"] = rows[0]["username"]
            return redirect("/")
        flash("Wrong username or password.")
    return render_template("auth.html", title="Log in")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect("/login")


def history():
    """This user's attempts, newest first, with their subject."""
    attempts = db.execute(
        """SELECT a.*, MIN(q.subject) AS subject FROM attempts a
           JOIN attempt_questions aq ON aq.attempt_id = a.id
           JOIN questions q ON q.id = aq.question_id
           WHERE a.user_id = ? GROUP BY a.id ORDER BY a.id DESC""",
        session["user_id"])
    for a in attempts:  # the templates expect the date as text
        a["started_at"] = str(a["started_at"])
    return attempts


def topic_stats():
    """Accuracy per topic, weakest first."""
    return db.execute(
        """SELECT q.subject, q.topic,
                  ROUND(100.0 * SUM(aq.is_correct) / COUNT(*)) AS percent
           FROM attempt_questions aq
           JOIN attempts a ON a.id = aq.attempt_id
           JOIN questions q ON q.id = aq.question_id
           WHERE a.user_id = ? AND a.submitted_at IS NOT NULL
           GROUP BY q.subject, q.topic ORDER BY percent""",
        session["user_id"])


def radar(topics):
    """SVG coordinates for one subject's radar chart. Needs 3+ topics."""
    # Axis i on a circle around (175, 135), starting at the top and going clockwise
    def point(i, radius):
        angle = 2 * pi * i / len(topics) - pi / 2
        return round(175 + radius * cos(angle), 1), round(135 + radius * sin(angle), 1)

    def polygon(radii):
        return " ".join("%s,%s" % point(i, r) for i, r in enumerate(radii))

    axes = []
    for i, t in enumerate(topics):
        x, y = point(i, 92)
        lines = textwrap.wrap(topic_name(t["topic"]), 12, break_long_words=False) + [f"{int(t['percent'])}%"]
        # Align each label away from the chart, then shift it up so extra lines do not overlap it
        anchor = "start" if x > 185 else "end" if x < 165 else "middle"
        if anchor == "middle":
            y += -15 * (len(lines) - 1) if y < 135 else 10
        else:
            y -= 7 * (len(lines) - 1)
        axes.append({"end": point(i, 80), "x": x, "y": y, "anchor": anchor, "lines": lines})

    # The outer ring has radius 80, so 100% = 80 units
    values = [0.8 * t["percent"] for t in topics]
    return {"rings": [polygon([r] * len(topics)) for r in (20, 40, 60, 80)], "axes": axes,
            "shape": polygon(values), "dots": [point(i, v) for i, v in enumerate(values)]}


@app.context_processor
def shared():
    return {"SUBJECTS": SUBJECTS}


@app.route("/")
@login_required
def index():
    attempts = history()
    return render_template(
        "index.html", topics=topic_stats(), attempts=attempts[:3],
        done=[a for a in attempts if a["submitted_at"]],
        unfinished=[a for a in attempts if not a["submitted_at"]])


@app.route("/tests")
@login_required
def tests():
    available = [r["subject"] for r in db.execute("SELECT DISTINCT subject FROM questions")]
    unfinished = [a["subject"] for a in history() if not a["submitted_at"]]
    return render_template("tests.html", available=available, unfinished=unfinished)


@app.route("/performance")
@login_required
def performance():
    stats = sorted(topic_stats(), key=lambda t: t["topic"])  # stable axis order
    charts = []
    for key, name in SUBJECTS.items():
        topics = [t for t in stats if t["subject"] == key]
        has_questions = db.execute("SELECT 1 AS found FROM questions WHERE subject = ? LIMIT 1", key)
        charts.append({"name": name, "topics": topics, "available": bool(has_questions),
                       "radar": radar(topics) if len(topics) >= 3 else None})
    return render_template("performance.html", attempts=history(), charts=charts)


@app.route("/start", methods=["POST"])
@login_required
def start():
    subject = request.form.get("subject")
    if subject not in SUBJECTS:
        abort(400)

    # Resume an unfinished test of this subject
    for a in history():
        if a["subject"] == subject and not a["submitted_at"]:
            return redirect(f"/test/{a['id']}")

    questions = db.execute(
        "SELECT id FROM questions WHERE subject = ? ORDER BY RANDOM() LIMIT ?",
        subject, MAX_QUESTIONS)
    if not questions:
        flash(f"No {SUBJECTS[subject]} questions yet.")
        return redirect("/tests")

    with transaction() as cur:
        cur.execute("INSERT INTO attempts (user_id) VALUES (%s) RETURNING id", (session["user_id"],))
        attempt_id = cur.fetchone()[0]
        cur.executemany(
            "INSERT INTO attempt_questions (attempt_id, question_id, position) VALUES (%s, %s, %s)",
            [(attempt_id, q["id"], position) for position, q in enumerate(questions, 1)])
    return redirect(f"/test/{attempt_id}")


@app.route("/test/<int:attempt_id>", methods=["GET", "POST"])
@login_required
def test(attempt_id):
    attempt = get_attempt(attempt_id)
    if attempt["submitted_at"]:
        return redirect(f"/review/{attempt_id}")
    if attempt["paused_at"]:
        return render_template("paused.html", attempt_id=attempt_id, remaining=max(0, TIME_LIMIT - attempt["elapsed"]))

    late = attempt["elapsed"] > TIME_LIMIT + 30
    if request.method == "POST":
        if not late:
            save_answers(attempt_id, request.form)
        grade(attempt_id)
        return redirect(f"/review/{attempt_id}")
    if attempt["elapsed"] >= TIME_LIMIT:  # time ran out while away: grade what was saved
        grade(attempt_id)
        return redirect(f"/review/{attempt_id}")

    return render_template("test.html", questions=get_questions(attempt_id),
                           started=attempt["started_at"],
                           remaining=TIME_LIMIT - attempt["elapsed"])


@app.route("/test/<int:attempt_id>/save", methods=["POST"])
@login_required
def save(attempt_id):
    attempt = get_attempt(attempt_id)
    if attempt["submitted_at"] or attempt["paused_at"] or attempt["elapsed"] > TIME_LIMIT + 30:
        abort(409)
    save_answers(attempt_id, request.form)
    return "", 204


def save_answers(attempt_id, form):
    """Replace this attempt's saved answers with what the form holds."""
    with transaction() as cur:
        # One query for every option in this test, instead of one query per question
        cur.execute(
            """SELECT q.id, q.type, o.id FROM attempt_questions aq
               JOIN questions q ON q.id = aq.question_id
               JOIN options o ON o.question_id = q.id
               WHERE aq.attempt_id = %s""", (attempt_id,))
        rows = []
        for question_id, kind, option_id in cur.fetchall():
            # "category" sends one 1/0 per statement; other types send the ids of ticked options
            if kind == "category":
                value = form.get(f"o{option_id}")
                selected = int(value) if value in ("0", "1") else None
            else:
                selected = 1 if str(option_id) in form.getlist(f"q{question_id}") else None
            if selected is not None:
                rows.append((attempt_id, option_id, selected))

        cur.execute("DELETE FROM answers WHERE attempt_id = %s", (attempt_id,))
        if rows:  # insert all the answers in one go
            execute_values(cur, "INSERT INTO answers (attempt_id, option_id, selected) VALUES %s", rows)


def grade(attempt_id):
    # Claim the attempt first so a double click cannot grade it twice
    claimed = db.execute(
        "UPDATE attempts SET submitted_at = now() AT TIME ZONE 'utc' WHERE id = ? AND submitted_at IS NULL",
        attempt_id)
    if not claimed:
        return

    questions = get_questions(attempt_id)
    total_correct = 0
    for q in questions:
        if q["type"] == "category":
            # All-or-nothing: every statement, or every option, must match the key
            right = all(o["selected"] == o["is_correct"] for o in q["options"])
        else:
            right = all(bool(o["selected"]) == bool(o["is_correct"]) for o in q["options"])
        db.execute(
            "UPDATE attempt_questions SET is_correct = ? WHERE attempt_id = ? AND question_id = ?",
            int(right), attempt_id, q["id"])
        total_correct += right

    db.execute("UPDATE attempts SET score = ? WHERE id = ?",
               round(100 * total_correct / len(questions), 2), attempt_id)


@app.route("/review/<int:attempt_id>")
@login_required
def review(attempt_id):
    attempt = get_attempt(attempt_id)
    if not attempt["submitted_at"]:
        return redirect(f"/test/{attempt_id}")
    return render_template("review.html", attempt=attempt,
                           questions=get_questions(attempt_id))

@app.route("/test/<int:attempt_id>/pause", methods=["POST"])
@login_required
def pause(attempt_id):
    attempt = get_attempt(attempt_id)
    if attempt["submitted_at"] or attempt["elapsed"] >= TIME_LIMIT:
        abort(409)
    db.execute("UPDATE attempts SET paused_at = now() AT TIME ZONE 'utc' WHERE id = ? AND paused_at IS NULL",
               attempt_id)
    return "", 204


@app.route("/test/<int:attempt_id>/resume", methods=["POST"])
@login_required
def resume(attempt_id):
    get_attempt(attempt_id)  # checks that it belongs to this user
    db.execute("""UPDATE attempts SET paused_seconds = paused_seconds
                      + CAST(EXTRACT(EPOCH FROM (now() AT TIME ZONE 'utc' - paused_at)) AS INTEGER), paused_at = NULL
                  WHERE id = ? AND paused_at IS NOT NULL""", attempt_id)
    return redirect(f"/test/{attempt_id}")
