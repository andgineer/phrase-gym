-- Search keys now keep combining marks with their letters, so stored ones are rebuilt to match.
UPDATE lessons SET search_text = search_key(title, source_label);
UPDATE phrases SET search_primary = search_key(
  target,
  (SELECT group_concat(text, ' ') FROM sentences WHERE phrase_id = phrases.id),
  (SELECT group_concat(value, ' ') FROM json_each(contexts_json))
);
UPDATE phrases SET search_text = search_key(
  search_primary, explanation, detailed_explanation,
  (SELECT group_concat(
     coalesce(meaning, '') || ' ' || coalesce(situation, '') || ' ' || coalesce(partner_line, ''), ' ')
   FROM sentences WHERE phrase_id = phrases.id)
);
