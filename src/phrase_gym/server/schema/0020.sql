-- Phrases whose easier puzzle was finished in this traversal; each still gets its own recall.
ALTER TABLE current_view ADD COLUMN awaiting_json TEXT NOT NULL DEFAULT '[]';

-- The easier puzzle shown just before the current recall, kept until a grade makes it count.
ALTER TABLE current_view ADD COLUMN easier_index INTEGER;
ALTER TABLE current_view ADD COLUMN easier_hint_index INTEGER;
