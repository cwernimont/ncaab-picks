-- When the line moves after we first see it, does it move toward the model?
-- Positive = market moved our way (a sign the model sees what sharp money sees).
SELECT
  date,
  count(*)                                                                  AS games,
  round(avg(CASE WHEN spread_edge_home > 0 THEN -spread_move ELSE spread_move END), 2) AS spread_move_toward_model,
  round(avg(CASE WHEN total_edge_over > 0 THEN total_move ELSE -total_move END), 2)    AS total_move_toward_model
FROM v_games
WHERE first_home_spread IS NOT NULL AND close_home_spread IS NOT NULL
GROUP BY date ORDER BY date;
