-- Easier puzzles of a sentence, and what its last appearance showed, so the next one can differ.
ALTER TABLE sentences ADD COLUMN easier_json TEXT NOT NULL DEFAULT '[]';
ALTER TABLE sentences ADD COLUMN last_puzzle INTEGER;
ALTER TABLE sentences ADD COLUMN last_hint TEXT;

-- The puzzle and its hint are chosen once per appearance; there is no hint request to retry.
ALTER TABLE current_view ADD COLUMN puzzle_index INTEGER;
ALTER TABLE current_view DROP COLUMN operations_json;
UPDATE current_view SET puzzle_index = 0, hint_index = coalesce(hint_index, (
  SELECT 0 FROM sentences WHERE id = sentence_id AND json_array_length(hints_json) > 0
)) WHERE sentence_id IS NOT NULL;
