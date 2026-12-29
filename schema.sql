PRAGMA foreign_keys = ON;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

-- A reading text or data set shared by several questions
CREATE TABLE stimuli (
    id INTEGER PRIMARY KEY,
    title TEXT,
    body TEXT NOT NULL
);

CREATE TABLE questions (
    id INTEGER PRIMARY KEY,
    stimulus_id INTEGER REFERENCES stimuli(id),
    subject TEXT NOT NULL DEFAULT 'matematika',
    topic TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('single', 'multiple', 'category')),
    body TEXT NOT NULL,
    explanation TEXT NOT NULL
);

-- Answer choices; for 'category' questions, each row is a statement
CREATE TABLE options (
    id INTEGER PRIMARY KEY,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    body TEXT NOT NULL,
    is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1))
);

CREATE TABLE attempts (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    started_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    submitted_at TEXT,
    score REAL,
    paused_at TEXT,
    paused_seconds INTEGER NOT NULL DEFAULT 0
);

-- Which questions appeared in an attempt
CREATE TABLE attempt_questions (
    attempt_id INTEGER NOT NULL REFERENCES attempts(id),
    question_id INTEGER NOT NULL REFERENCES questions(id),
    position INTEGER NOT NULL,
    is_correct INTEGER CHECK (is_correct IN (0, 1)),
    PRIMARY KEY (attempt_id, question_id)
);

-- What the student chose
CREATE TABLE answers (
    attempt_id INTEGER NOT NULL REFERENCES attempts(id),
    option_id INTEGER NOT NULL REFERENCES options(id),
    selected INTEGER NOT NULL CHECK (selected IN (0, 1)),
    PRIMARY KEY (attempt_id, option_id)
);
