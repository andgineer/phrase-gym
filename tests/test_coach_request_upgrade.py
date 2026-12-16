import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from phrase_gym.server.app import create_app
from phrase_gym.server.schema_upgrade import STEPS, statements

SCHEMA_14_ROWS = """
INSERT INTO meta VALUES ('schema_version', '14');
INSERT INTO lessons VALUES ('coach-lesson', 'phrase-gym-coach', 'coach-lesson', 'Mine', '',
  'mine', '2026-11-01T09:00:00+00:00', 0),
  ('course-lesson', 'course', 'unit-1', 'Meetings', 'Course', 'meetings',
  '2026-11-01T09:00:00+00:00', 0);
INSERT INTO lesson_languages VALUES ('coach-lesson', 'en'), ('course-lesson', 'en');
INSERT INTO phrases (id, lesson_id, source_id, item_id, source_label, text, explanation,
  cues_json, hints_json, contexts_json, variants_json, search_primary, search_text,
  reference_path, created_at, position, studied_at, due_at, fsrs_json)
  VALUES
  ('card-plain', 'coach-lesson', 'phrase-gym-coach', 'coach-plain', '', 'Keep going.', 'Go on.',
   '[]', '[]', '[]', '[]', 'keep going', 'keep going', 'references/card-plain.wav',
   '2026-11-01T10:00:00+00:00', 0, '2026-11-02T09:00:00+00:00',
   '2026-11-05T09:00:00+00:00', '{"stability": 3}'),
  ('card-fixed', 'coach-lesson', 'phrase-gym-coach', 'coach-fixed', '', 'I definitely agree.',
   'Agree.', '[]', '[]', '[]', '[]', 'definitely', 'definitely', 'references/card-fixed.wav',
   '2026-11-01T10:00:00+00:00', 1, NULL, NULL, NULL),
  ('card-seen', 'coach-lesson', 'phrase-gym-coach', 'coach-seen-fix', '', 'I truly agree.',
   'Agree.', '[]', '[]', '[]', '[]', 'truly', 'truly', 'references/card-seen.wav',
   '2026-11-01T10:00:00+00:00', 2, NULL, NULL, NULL),
  ('card-course', 'course-lesson', 'course', 'item-1', 'Course', 'That works for me.',
   'Accept.', '[]', '[]', '[]', '[]', 'that works', 'that works', 'references/card-course.wav',
   '2026-11-01T10:00:00+00:00', 0, NULL, NULL, NULL);
INSERT INTO recordings VALUES ('take-1', 'card-plain', 'view-1', '2026-11-02T09:00:00+00:00',
  'audio/webm', 700, 1, '{}', 'recordings/card-plain/take-1.webm', 10, 'abc', 'daily', 'recall',
  NULL, NULL, 'Keep going.');
INSERT INTO practice_log VALUES ('log-1', 'card-plain', 'Keep going.', 'Mine',
  '2026-11-02T09:00:00+00:00', '2026-11-02', 'recall', 'got_it', 0, 1, 'daily', 'en');
INSERT INTO imports (package_id, content_hash, payload, status, error, added_count, created_at,
  result_id, result_hash, kind, retry_helps, dismissed, correction_json, destination_id) VALUES
  ('coach-waiting', 'h', '{"text": "on the fence", "learning_language": "en"}', 'pending', NULL,
   NULL, '2026-11-01T10:00:00+00:00', NULL, NULL, 'coach', 1, 0, NULL, 'coach-lesson'),
  ('coach-claimed', 'h', '{"text": "by and large"}', 'preparing', NULL, NULL,
   '2026-11-01T10:01:00+00:00', NULL, NULL, 'coach', 1, 0, NULL, 'coach-lesson'),
  ('coach-failed', 'h', '{"text": "in the end"}', 'error', 'Codex is not logged in', NULL,
   '2026-11-01T10:02:00+00:00', NULL, NULL, 'coach', 1, 0, NULL, 'coach-lesson'),
  ('coach-gave-up', 'h', '{"text": "sign off"}', 'error', 'Timed out', NULL,
   '2026-11-01T10:03:00+00:00', NULL, NULL, 'coach', 1, 1, NULL, 'coach-lesson'),
  ('coach-rejected', 'h', '{"text": "zzqx"}', 'error', 'Not English', NULL,
   '2026-11-01T10:04:00+00:00', NULL, NULL, 'coach', 0, 0, NULL, 'coach-lesson'),
  ('coach-rejection-seen', 'h', '{"text": "fom"}', 'error', 'Several words fit', NULL,
   '2026-11-01T10:05:00+00:00', NULL, NULL, 'coach', 0, 1, NULL, 'coach-lesson'),
  ('coach-plain', 'h', '{"text": "keep going"}', 'added', NULL, 1,
   '2026-11-01T10:06:00+00:00', 'coach-plain', 'digest-plain', 'coach', 1, 0, NULL,
   'coach-lesson'),
  ('coach-fixed', 'h', '{"text": "definately"}', 'added', NULL, 1,
   '2026-11-01T10:07:00+00:00', 'coach-fixed', 'digest-fixed', 'coach', 1, 0,
   '{"original": "definately", "corrected": "definitely"}', 'coach-lesson'),
  ('coach-seen-fix', 'h', '{"text": "truely"}', 'added', NULL, 1,
   '2026-11-01T10:08:00+00:00', 'coach-seen-fix', 'digest-seen', 'coach', 1, 1,
   '{"original": "truely", "corrected": "truly"}', 'coach-lesson'),
  ('coach-gone', 'h', '{"text": "teh"}', 'added', NULL, 1, '2026-11-01T10:09:00+00:00',
   'coach-gone', 'digest-gone', 'coach', 1, 0,
   '{"original": "teh", "corrected": "the"}', 'coach-lesson'),
  ('course-v1', 'h', '{"source_label": "Course"}', 'added', NULL, 1,
   '2026-11-01T09:00:00+00:00', 'course-v1', 'digest-course', 'package', 1, 0, NULL, NULL),
  ('course-v0', 'h', '{"source_label": "Old course"}', 'error', 'No audio', NULL,
   '2026-11-01T08:00:00+00:00', NULL, NULL, 'package', 1, 0, NULL, NULL);
INSERT INTO import_notices VALUES ('coach-failed', '2026-11-01T11:00:00+00:00'),
  ('course-v0', '2026-11-01T11:01:00+00:00');
"""


def migrated(result: str | None) -> dict[str, str | None]:
    return {"lesson_id": "coach-lesson", "submission": None, "result": result}


def schema_14_directory(path: Path) -> Path:
    path.mkdir()
    with closing(sqlite3.connect(path / "phrase-gym.sqlite3")) as connection:
        script = "".join(STEPS[version] for version in range(5, 15)) + SCHEMA_14_ROWS
        for statement in statements(script):
            connection.execute(statement)
        connection.commit()
    return path


def test_finished_requests_retire_while_work_notices_and_learning_stay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    directory = schema_14_directory(tmp_path / "data")
    monkeypatch.setenv("PHRASE_GYM_DATA_DIR", str(directory))
    with TestClient(create_app()) as client:
        database = client.app.state.database
        with database.read() as connection:
            requests = dict(connection.execute("SELECT package_id, status FROM imports"))
            noticed = [
                row[0] for row in connection.execute("SELECT package_id FROM import_notices")
            ]
            cards = {
                card: json.loads(receipt) if receipt else None
                for card, receipt in connection.execute("SELECT id, coach_receipt FROM phrases")
            }
            notices = {
                request: json.loads(receipt)
                for request, receipt in connection.execute(
                    "SELECT request_id, receipt FROM coach_notices"
                )
            }
            kept = [
                tuple(row)
                for row in connection.execute(
                    "SELECT id, lesson_id, due_at, fsrs_json FROM phrases ORDER BY id"
                )
            ]
            takes = [row[0] for row in connection.execute("SELECT id FROM recordings")]
            log = [row[0] for row in connection.execute("SELECT id FROM practice_log")]
        assert requests == {
            "coach-waiting": "pending",
            "coach-claimed": "pending",
            "coach-failed": "error",
            "course-v1": "added",
            "course-v0": "error",
        }
        assert sorted(noticed) == ["coach-failed", "course-v0"]
        # Earlier requests recorded no submission digest, so it stays unknown.
        assert cards == {
            "card-plain": migrated("coach-plain:digest-plain"),
            "card-fixed": migrated("coach-fixed:digest-fixed"),
            "card-seen": migrated("coach-seen-fix:digest-seen"),
            "card-course": None,
        }
        assert notices == {
            "coach-fixed": migrated("coach-fixed:digest-fixed"),
            "coach-rejected": migrated(None),
        }
        assert kept == [
            ("card-course", "course-lesson", None, None),
            ("card-fixed", "coach-lesson", None, None),
            ("card-plain", "coach-lesson", "2026-11-05T09:00:00+00:00", '{"stability": 3}'),
            ("card-seen", "coach-lesson", None, None),
        ]
        assert (takes, log) == (["take-1"], ["log-1"])

        inbox = client.get("/api/coach/inbox").json()
        assert inbox["pending"] == 2
        assert [
            (item["request_id"], item["outcome"], item["reason"], item["correction"])
            for item in inbox["items"]
        ] == [
            (
                "coach-fixed",
                "corrected",
                None,
                {"original": "definately", "corrected": "definitely"},
            ),
            ("coach-rejected", "rejected", "Not English", None),
            ("coach-failed", "failed", "Codex is not logged in", None),
        ]
        assert client.post("/api/coach/requests/coach-failed/retry").status_code == 200
        assert client.post("/api/imports/coach/next").json()["package_id"] == "coach-waiting"
        client.delete("/api/phrases/card-fixed").raise_for_status()
        outcomes = [item["outcome"] for item in client.get("/api/coach/inbox").json()["items"]]
        assert outcomes == ["rejected"]
        assert client.get("/api/imports/course-v1").json()["status"] == "added"
