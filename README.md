![heytka banner](public/static/images/banner.png)

#### [Video Demo](https://youtu.be/S7fnXG3_IC4)
#### Try the demo here: [heytka](https://heytka.vercel.app)

## Description

heytka is a web app for Indonesian SMP students to practice for the TKA (Tes Kemampuan Akademik) under conditions that feel like a real computer-based exam. A student creates an account, picks a subject, and gets up to 30 randomly chosen questions with a 75-minute timer. After submitting, they see their score, the correct answers, and an explanation for every question. Over time, the app shows which topics are weakest, so the next study session has a clear starting point.

I built it with Python, Flask, PostgreSQL (Supabase), Jinja templates, and plain JavaScript and CSS, and deployed it on Vercel. The interface is in English, while the questions are in Indonesian. The question bank holds 114 Matematika and 210 Bahasa Indonesia questions.

## What it does

There are three question types: single choice, multiple choice, and category, where each statement is marked "Benar" or "Salah". During a test, students can flag questions, cross out choices, highlight text, hide the timer, jump between questions, and pause and resume later. Answers are saved to the server while the student works. A question counts as correct only if every part of it is right.

The dashboard shows the latest score, the number of completed tests, recent activity, and the weakest topic. The performance page draws a radar chart of accuracy by topic and lists the test history.

## Files

`app.py` is the heart of the project. It handles registration, login and logout, starts and resumes tests, saves and grades answers, manages pausing, and prepares the statistics and radar chart coordinates. Every query for an attempt checks that it belongs to the logged-in user.

`schema_postgres.sql` defines the tables for users, questions, answer options, shared reading passages (`stimuli`), attempts, the questions in each attempt, and the student's answers.

`seed.py` loads questions from a `questions.json` file into the database. It checks that each question has a valid number of correct options and skips questions that already exist.

In `templates/`:

- `layout.html` is the shared page frame and navigation.
- `auth.html` serves both login and registration.
- `index.html`, `tests.html`, and `performance.html` are the dashboard, subject list, and progress page.
- `test.html` is the exam screen. It deliberately does not use the shared layout.
- `paused.html`, `review.html`, and `404.html` cover a paused test, the answer review, and missing pages.
- `mascot.html` and `icons.html` are small reusable macros for the capybara mascot and the SVG icons.

In `public/static/`:

- `test.js` runs the exam: navigation, timer, autosave, flags, cross-outs, highlights, and the confirmation dialogs.
- `motion.js` handles loading spinners, password visibility, local dates, and the password rule.
- `tokens.css` holds the colors and corner radii used everywhere.
- `style.css`, `test.css`, and `motion.css` style the main pages, the exam screen, and the small animations.
- `images/` holds the logo, favicon, subject art, and mascot images.

## Design choices

**A separate exam screen.** The test has no sidebar. A student should only see the question, the time, and the tools they need. It is split into a question pane and an answer pane on wide screens and stacks on phones.

**The server keeps the time.** The browser shows a countdown, but elapsed time is calculated from timestamps in the database. Refreshing the page or changing the computer's clock cannot add time. There is a 30-second grace period for a slow final submission.

**Saving in two places.** Answers go to the server, and the browser also keeps a local copy with flags, cross-outs, and highlights. If the connection drops, the app warns the student and retries.

**One transaction for saving answers.** I use the CS50 library for most queries, but use psycopg2 directly where several writes must succeed together or I need a new row's ID. Through Supabase's transaction pooler, CS50 could return the wrong ID.

**A hand-drawn radar chart.** The chart is plain SVG built from coordinates calculated in Python, so it needs no charting library. It appears once a subject has results for at least three topics.

## Running it

Create a .env file with DATABASE_URL and SECRET_KEY. Run schema_postgres.sql in Supabase, then:

``` bash
pip install -r requirements.txt
python seed.py
flask run
```

Run these from the project folder, then open the address Flask prints.

## Known limitations

If the same test is opened on two devices, an older local copy can overwrite newer answers. Fixing this is my first priority. Screen reader support on the exam screen also needs work: answer choices are not grouped with their questions, and the question grid does not announce its status.

## Acknowledgments

I used AI assistance (Claude) while drafting and reviewing parts of the code, styling, and this README. The icons are from the free Hugeicons set (MIT).
