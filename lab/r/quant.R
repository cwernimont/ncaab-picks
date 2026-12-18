# R toolkit for The Quant. Source it from any lab/r script:
#   source("lab/r/quant.R"); con <- quant_db(); games <- quant_games(con)
#
# Needs: DBI, RSQLite (and dplyr/ggplot2 for the examples).
# The warehouse is built by `python -m quant warehouse` (or any pipeline run).
# No local data? quant_db(remote = TRUE) downloads the published copy from the dashboard.

suppressPackageStartupMessages({
  library(DBI)
  library(RSQLite)
})

QUANT_SITE <- Sys.getenv("QUANT_SITE", "https://cwernimont.github.io/ncaab-picks")

quant_db <- function(path = "warehouse/quant.db", remote = FALSE) {
  if (remote) {
    path <- file.path(tempdir(), "quant.db")
    download.file(paste0(QUANT_SITE, "/data/quant.db"), path, mode = "wb", quiet = TRUE)
  }
  if (!file.exists(path)) stop("No warehouse at ", path, ": run `python -m quant warehouse` or use remote = TRUE")
  dbConnect(SQLite(), path, flags = SQLITE_RO)
}

quant_games <- function(con, finished_only = FALSE) {
  sql <- "SELECT * FROM v_games"
  if (finished_only) sql <- paste(sql, "WHERE home_score IS NOT NULL")
  dbGetQuery(con, sql)
}

quant_picks <- function(con) dbGetQuery(con, "SELECT * FROM v_picks")
quant_teams <- function(con) dbGetQuery(con, "SELECT * FROM teams")
quant_sql <- function(con, file) dbGetQuery(con, paste(readLines(file), collapse = "\n"))

# Win rate with a 95% Wilson interval, the honest way to report small samples.
win_rate <- function(wins, n) {
  if (n == 0) return(c(rate = NA, lo = NA, hi = NA))
  ci <- suppressWarnings(prop.test(wins, n, correct = FALSE))$conf.int  # small n is expected early
  c(rate = wins / n, lo = ci[1], hi = ci[2])
}

# Explore/holdout split by date, same rule as lab/kit.py.
split_by_date <- function(df, explore_frac = 0.7) {
  dates <- sort(unique(df$date))
  cut <- dates[max(1, floor(length(dates) * explore_frac))]
  list(explore = df[df$date <= cut, ], holdout = df[df$date > cut, ])
}
