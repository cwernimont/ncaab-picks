# Example R study: model-side cover rate by size of the model-vs-market gap,
# with Wilson intervals, explore vs holdout. Writes lab/out/edge_buckets.png.
#   Rscript lab/r/edge_buckets.R
source("lab/r/quant.R")
suppressPackageStartupMessages({ library(dplyr); library(ggplot2) })

con <- quant_db()
games <- quant_games(con, finished_only = TRUE) |> filter(!is.na(spread_model_side_won))
dbDisconnect(con)
cat("finished games with a line:", nrow(games), "\n")
if (nrow(games) == 0) quit(save = "no")

games$gap <- cut(abs(games$spread_edge_home), c(0, 2, 4, 6, 8, Inf), right = FALSE,
                 labels = c("0-2", "2-4", "4-6", "6-8", "8+"))
parts <- split_by_date(games)
out <- bind_rows(lapply(names(parts), function(p) {
  parts[[p]] |> group_by(gap) |> group_modify(~ {
    w <- win_rate(sum(.x$spread_model_side_won), nrow(.x))
    tibble(n = nrow(.x), rate = w[["rate"]], lo = w[["lo"]], hi = w[["hi"]])
  }) |> mutate(part = p)
}))
print(out, n = Inf)

dir.create("lab/out", showWarnings = FALSE)
p <- ggplot(out, aes(gap, rate)) +
  geom_hline(yintercept = 0.524, linetype = "dashed", colour = "grey50") +
  geom_col(fill = "#257de0", width = 0.6) +
  geom_errorbar(aes(ymin = lo, ymax = hi), width = 0.15) +
  facet_wrap(~part) + scale_y_continuous(labels = scales::percent, limits = c(0, 1)) +
  labs(x = "Model vs market gap (pts)", y = "Model side won", title = "Spread edge buckets") +
  theme_minimal()
ggsave("lab/out/edge_buckets.png", p, width = 8, height = 4, dpi = 150)
cat("wrote lab/out/edge_buckets.png\n")
