CREATE TABLE coach_notices (
  request_id TEXT PRIMARY KEY, outcome TEXT NOT NULL, text TEXT NOT NULL,
  learning_language TEXT NOT NULL, reason TEXT, correction_json TEXT,
  phrase_id TEXT REFERENCES phrases(id) ON DELETE CASCADE, result_identity TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX coach_notices_by_phrase ON coach_notices(phrase_id);

-- A correction notice is tied to its card, so one whose card is gone is not carried forward.
INSERT INTO coach_notices
  SELECT imports.package_id, 'corrected', json_extract(imports.payload, '$.text'),
    COALESCE(json_extract(imports.payload, '$.learning_language'), 'en'), NULL,
    imports.correction_json, phrases.id,
    imports.result_id || ':' || imports.result_hash, imports.created_at
  FROM imports JOIN phrases
    ON phrases.source_id='phrase-gym-coach' AND phrases.item_id=imports.package_id
  WHERE imports.kind='coach' AND imports.status='added'
    AND imports.correction_json IS NOT NULL AND imports.dismissed=0;

INSERT INTO coach_notices
  SELECT package_id, 'rejected', json_extract(payload, '$.text'),
    COALESCE(json_extract(payload, '$.learning_language'), 'en'), error, NULL, NULL, NULL,
    created_at
  FROM imports
  WHERE kind='coach' AND status='error' AND retry_helps=0 AND dismissed=0;

-- A published card keeps the identity of the result that created it once its request is gone.
ALTER TABLE phrases ADD COLUMN coach_result TEXT;
UPDATE phrases SET coach_result=(
  SELECT imports.result_id || ':' || imports.result_hash FROM imports
  WHERE imports.package_id=phrases.item_id AND imports.kind='coach' AND imports.status='added'
) WHERE source_id='phrase-gym-coach';

DELETE FROM import_notices WHERE package_id IN (
  SELECT package_id FROM imports WHERE kind='coach'
    AND (status='added' OR (status='error' AND (retry_helps=0 OR dismissed=1))));
DELETE FROM imports WHERE kind='coach'
  AND (status='added' OR (status='error' AND (retry_helps=0 OR dismissed=1)));

ALTER TABLE imports DROP COLUMN dismissed;
ALTER TABLE imports DROP COLUMN correction_json;
