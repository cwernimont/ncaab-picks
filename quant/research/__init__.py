"""R&D lab, published side: studies that run every day and feed the Research tab.
Experiments live in lab/ until they earn a place here. See quant/research/CLAUDE.md.
"""
from quant.research.studies import load_rows, report

__all__ = ["load_rows", "report"]
