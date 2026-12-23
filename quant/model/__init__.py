"""Model division: turns ratings into projections and projections into probabilities.

Consumes: quant.data (Rating, League, snapshots). Feeds: quant.betting, quant.research.
See quant/model/CLAUDE.md.
"""
from quant.model.core import Projection, calibrate, cover_prob, norm_cdf, project, scaled
from quant.model.annotate import annotate, calibrated, first_look, rules_view, slate_calibration

__all__ = ["Projection", "annotate", "calibrate", "calibrated", "cover_prob", "first_look", "norm_cdf",
           "project", "rules_view", "scaled", "slate_calibration"]
