# Drafted with AI assistance (Claude).
# Loads questions.json into tka.db. Safe to run again: existing questions are skipped.
# Loads questions.json into the Postgres database. Safe to run again.
import json
import os

import psycopg2
from dotenv import load_dotenv

load_dotenv()
dsn = os.environ["DATABASE_URL"].replace("+psycopg2", "")

with open("questions.json", encoding="utf-8") as file:
    questions = json.load(file)

added = 0
con = psycopg2.connect(dsn)
with con, con.cursor() as cur:  # one transaction: all questions or none
    for q in questions:
        subject = q.get("subject", "matematika")
        cur.execute(
            """SELECT q.id FROM questions q LEFT JOIN stimuli s ON s.id = q.stimulus_id
               WHERE q.body = %s AND q.subject = %s AND COALESCE(s.body, '') = %s""",
            (q["body"], subject, q.get("stimulus") or ""))
        if cur.fetchone():
            continue

        correct = sum(option["is_correct"] for option in q["options"])
        if q["type"] == "single" and correct != 1:
            raise ValueError(f"Needs exactly one correct option: {q['body']}")
        if q["type"] == "multiple" and correct < 1:
            raise ValueError(f"Needs a correct option: {q['body']}")

        stimulus_id = None
        if q.get("stimulus"):  # reading passage, stored once and shared
            cur.execute("SELECT id FROM stimuli WHERE body = %s", (q["stimulus"],))
            found = cur.fetchone()
            if not found:
                cur.execute("INSERT INTO stimuli (body) VALUES (%s) RETURNING id", (q["stimulus"],))
                found = cur.fetchone()
            stimulus_id = found[0]

        cur.execute(
            """INSERT INTO questions (subject, stimulus_id, topic, type, body, explanation)
               VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
            (subject, stimulus_id, q["topic"], q["type"], q["body"], q["explanation"]))
        question_id = cur.fetchone()[0]
        cur.executemany(
            "INSERT INTO options (question_id, body, is_correct) VALUES (%s, %s, %s)",
            [(question_id, o["body"], o["is_correct"]) for o in q["options"]])
        added += 1
con.close()

print(f"Added {added} question(s).")
