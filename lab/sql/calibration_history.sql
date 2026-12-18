-- The daily scale factors the Model fits to the market. A stable value away
-- from 1.0 means the projection formula itself should change (see issue on raw vs calibrated).
SELECT date, spread_scale, total_scale, n_spread, n_total FROM calibration ORDER BY date;
