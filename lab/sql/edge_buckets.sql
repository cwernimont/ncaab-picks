-- Does a bigger model-vs-market gap win more often? (breakeven at -110 = 52.4%)
-- Model side at the first line we saw, calibrated model, finished games only.
SELECT
  CASE WHEN abs(spread_edge_home) < 2 THEN '0-2'
       WHEN abs(spread_edge_home) < 4 THEN '2-4'
       WHEN abs(spread_edge_home) < 6 THEN '4-6'
       WHEN abs(spread_edge_home) < 8 THEN '6-8'
       ELSE '8+' END                          AS gap_pts,
  count(spread_model_side_won)                AS games,
  round(avg(spread_model_side_won), 3)        AS model_side_win_rate,
  round(avg(CASE WHEN spread_edge_home > 0 THEN -spread_move ELSE spread_move END), 2) AS avg_line_move_toward_model
FROM v_games
WHERE spread_model_side_won IS NOT NULL
GROUP BY 1 ORDER BY 1;
