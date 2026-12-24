CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE settings (id INTEGER PRIMARY KEY CHECK(id=1), document TEXT NOT NULL);
INSERT INTO settings VALUES (1, json_object(
  'native_language', 'ru', 'learning_timezone', 'Europe/Belgrade',
  'daily_due_limit', 20, 'daily_new_limit', 5));

CREATE TABLE lessons (
  id TEXT PRIMARY KEY, source_id TEXT NOT NULL, lesson_key TEXT NOT NULL,
  title TEXT NOT NULL, source_label TEXT NOT NULL, search_text TEXT NOT NULL,
  created_at TEXT NOT NULL, position INTEGER NOT NULL, UNIQUE(source_id, lesson_key)
);
CREATE TABLE lesson_languages (
  lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  language TEXT NOT NULL,
  PRIMARY KEY (lesson_id, language)
);
CREATE INDEX lessons_by_language ON lesson_languages(language, lesson_id);

-- A phrase is one learning item with one schedule; its sentences are the cards that teach it.
CREATE TABLE phrases (
  id TEXT PRIMARY KEY, lesson_id TEXT NOT NULL REFERENCES lessons(id),
  source_id TEXT NOT NULL, item_id TEXT NOT NULL, source_label TEXT NOT NULL,
  source_link TEXT, language TEXT NOT NULL, target TEXT NOT NULL,
  explanation TEXT NOT NULL, detailed_explanation TEXT, contexts_json TEXT NOT NULL,
  search_primary TEXT NOT NULL, search_text TEXT NOT NULL,
  created_at TEXT NOT NULL, position INTEGER NOT NULL,
  studied_at TEXT, due_at TEXT, fsrs_json TEXT, last_review TEXT, last_sentence_id TEXT,
  coach_receipt TEXT, UNIQUE(source_id, item_id)
);
CREATE INDEX phrases_by_lesson ON phrases(lesson_id, created_at, position);
CREATE INDEX phrases_by_due ON phrases(due_at);
CREATE INDEX phrases_by_language ON phrases(language, lesson_id);
CREATE TABLE sentences (
  id TEXT PRIMARY KEY, phrase_id TEXT NOT NULL REFERENCES phrases(id) ON DELETE CASCADE,
  position INTEGER NOT NULL, text TEXT NOT NULL, hidden_json TEXT NOT NULL,
  meaning TEXT, situation TEXT, partner_line TEXT, instruction TEXT, hints_json TEXT NOT NULL,
  reference_path TEXT NOT NULL, UNIQUE(phrase_id, position)
);

CREATE TABLE recordings (
  id TEXT PRIMARY KEY, phrase_id TEXT NOT NULL REFERENCES phrases(id),
  sentence_id TEXT NOT NULL REFERENCES sentences(id),
  view_token TEXT NOT NULL, captured_at TEXT NOT NULL,
  mime_type TEXT NOT NULL, duration_ms INTEGER, complete INTEGER NOT NULL,
  capture_settings_json TEXT NOT NULL, path TEXT NOT NULL, byte_length INTEGER NOT NULL,
  sha256 TEXT NOT NULL, mode TEXT NOT NULL, kind TEXT NOT NULL, prompt_json TEXT NOT NULL,
  hint TEXT, answer_snapshot TEXT NOT NULL
);
CREATE INDEX recordings_by_phrase ON recordings(phrase_id);
CREATE INDEX recordings_by_sentence ON recordings(sentence_id, captured_at);
CREATE INDEX recordings_by_view ON recordings(view_token, captured_at);

CREATE TABLE practice_log (
  id TEXT PRIMARY KEY, phrase_id TEXT REFERENCES phrases(id) ON DELETE SET NULL,
  target TEXT NOT NULL, sentence_text TEXT NOT NULL, lesson_title TEXT NOT NULL,
  language TEXT NOT NULL, completed_at TEXT NOT NULL, learning_date TEXT NOT NULL,
  mode TEXT NOT NULL, kind TEXT NOT NULL, rating TEXT NOT NULL, fsrs_updated INTEGER NOT NULL
);
CREATE INDEX practice_log_by_language ON practice_log(language, learning_date, mode, kind);
CREATE INDEX practice_log_by_phrase ON practice_log(phrase_id);
CREATE TABLE extra_targets (
  learning_date TEXT NOT NULL, language TEXT NOT NULL, due_target INTEGER NOT NULL,
  new_target INTEGER NOT NULL, PRIMARY KEY (learning_date, language)
);
CREATE TABLE current_view (
  language TEXT PRIMARY KEY, traversal_id TEXT NOT NULL,
  learning_date TEXT NOT NULL, origin TEXT NOT NULL, lesson_id TEXT,
  skipped_json TEXT NOT NULL, phrase_id TEXT, sentence_id TEXT, view_token TEXT, kind TEXT,
  practice INTEGER NOT NULL, revealed INTEGER NOT NULL, hint_index INTEGER,
  operations_json TEXT NOT NULL
);
CREATE INDEX current_view_by_token ON current_view(view_token);
CREATE TABLE operations (
  id TEXT PRIMARY KEY, kind TEXT NOT NULL, request_json TEXT NOT NULL,
  result_json TEXT NOT NULL
);

CREATE TABLE imports (
  package_id TEXT PRIMARY KEY, content_hash TEXT NOT NULL, payload TEXT NOT NULL,
  status TEXT NOT NULL, error TEXT, added_count INTEGER, created_at TEXT NOT NULL,
  result_id TEXT, result_hash TEXT, kind TEXT NOT NULL,
  retry_helps INTEGER NOT NULL DEFAULT 1, destination_id TEXT
);
CREATE TABLE import_notices (
  package_id TEXT PRIMARY KEY REFERENCES imports(package_id), created_at TEXT NOT NULL
);
CREATE TABLE coach_notices (
  request_id TEXT PRIMARY KEY, outcome TEXT NOT NULL, text TEXT NOT NULL,
  learning_language TEXT NOT NULL, reason TEXT, correction_json TEXT,
  phrase_id TEXT REFERENCES phrases(id) ON DELETE CASCADE, receipt TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX coach_notices_by_phrase ON coach_notices(phrase_id);

CREATE TABLE deleted_phrases (id TEXT PRIMARY KEY, deleted_at TEXT NOT NULL);
CREATE TABLE cleanup_paths (
  path TEXT PRIMARY KEY, phrase_id TEXT NOT NULL, recorded_at TEXT NOT NULL, error TEXT
);
