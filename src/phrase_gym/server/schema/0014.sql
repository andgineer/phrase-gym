CREATE TABLE lesson_languages (
  lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
  language TEXT NOT NULL,
  PRIMARY KEY (lesson_id, language)
);
CREATE INDEX lessons_by_language ON lesson_languages(language, lesson_id);
INSERT INTO lesson_languages SELECT DISTINCT lesson_id, language FROM phrases;

-- An external lesson can have lost its last phrase before this upgrade.
INSERT OR IGNORE INTO lesson_languages
  SELECT lessons.id, COALESCE(json_extract(imports.payload, '$.learning_language'), 'en')
  FROM imports, json_each(imports.payload, '$.lessons') AS unit
  JOIN lessons ON lessons.source_id=json_extract(imports.payload, '$.source_id')
    AND lessons.lesson_key=json_extract(unit.value, '$.lesson_id')
  WHERE imports.kind='package' AND imports.status='added';

INSERT OR IGNORE INTO lesson_languages
  SELECT DISTINCT lessons.id, COALESCE(json_extract(imports.payload, '$.learning_language'), 'en')
  FROM lessons, imports
  WHERE lessons.source_id='phrase-gym-coach' AND lessons.lesson_key='added-with-coach'
    AND imports.kind='coach' AND imports.status='added';

-- The legacy lesson already exists if Coach has published before.
INSERT OR IGNORE INTO lessons
  SELECT lower(hex(randomblob(16))), 'phrase-gym-coach', 'added-with-coach',
    'Added with Coach', '', 'added with coach', MIN(created_at), 0
  FROM imports
  WHERE kind='coach' AND (status IN ('pending','preparing') OR (status='error' AND retry_helps=1))
  HAVING COUNT(*) > 0;

ALTER TABLE imports ADD COLUMN destination_id TEXT;
UPDATE imports SET destination_id=(
  SELECT id FROM lessons WHERE source_id='phrase-gym-coach' AND lesson_key='added-with-coach'
) WHERE kind='coach';
INSERT OR IGNORE INTO lesson_languages
  SELECT DISTINCT destination_id, COALESCE(json_extract(payload, '$.learning_language'), 'en')
  FROM imports WHERE kind='coach' AND destination_id IS NOT NULL
    AND (status IN ('pending','preparing') OR (status='error' AND retry_helps=1));
INSERT INTO lesson_languages
  SELECT id, 'en' FROM lessons
  WHERE NOT EXISTS (SELECT 1 FROM lesson_languages WHERE lesson_id=lessons.id);

UPDATE lessons SET source_label=''
  WHERE source_id='phrase-gym-coach' AND lesson_key='added-with-coach';
