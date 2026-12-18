-- How a team's rating has moved over the season (edit the name).
SELECT date, rank, round(adjoe, 1) AS adjoe, round(adjde, 1) AS adjde, round(adjoe - adjde, 1) AS adjem
FROM team_ratings_daily WHERE team = 'Houston' ORDER BY date;
