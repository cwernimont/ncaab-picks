-- Our picks by market: record, units, ROI, closing-line value.
SELECT market,
  sum(result = 'W') || '-' || sum(result = 'L') || '-' || sum(result = 'P') AS record,
  round(sum(coalesce(profit, 0)), 2)                                         AS units,
  round(sum(coalesce(profit, 0)) / nullif(sum(CASE WHEN result IN ('W','L') THEN units END), 0), 3) AS roi,
  round(avg(clv), 2)                                                         AS avg_clv,
  sum(result = 'pending')                                                    AS pending
FROM v_picks GROUP BY market;
