-- What a phrase shows next, and how many scheduled recalls in a row it was missed.
ALTER TABLE phrases ADD COLUMN next_stage TEXT NOT NULL DEFAULT 'discover';
ALTER TABLE phrases ADD COLUMN misses INTEGER NOT NULL DEFAULT 0;
UPDATE phrases SET next_stage = 'recall' WHERE studied_at IS NOT NULL;
UPDATE phrases SET next_stage = 'reconstruct', misses = 1
WHERE studied_at IS NOT NULL AND 'not_yet' = (
  SELECT rating FROM practice_log WHERE phrase_id = phrases.id AND fsrs_updated = 1
  ORDER BY completed_at DESC, rowid DESC LIMIT 1
);

-- Full recall comes between two easier puzzles, so the last easier one is remembered on its own.
ALTER TABLE sentences RENAME COLUMN last_puzzle TO last_easier_puzzle;
ALTER TABLE sentences ADD COLUMN last_easier_hint TEXT;
UPDATE sentences SET last_easier_puzzle = NULL WHERE last_easier_puzzle = 0;
UPDATE sentences SET last_easier_hint = last_hint WHERE last_easier_puzzle IS NOT NULL;

-- A first meeting left open on an easier puzzle becomes the ungraded step that shows one.
ALTER TABLE current_view ADD COLUMN stage TEXT;
UPDATE current_view SET stage = CASE
  WHEN kind = 'new' AND puzzle_index > 0 THEN 'reconstruct' ELSE 'recall' END
WHERE phrase_id IS NOT NULL;

ALTER TABLE recordings ADD COLUMN stage TEXT NOT NULL DEFAULT 'recall';
