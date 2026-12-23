"""Testwins: evidence-first UI, shell and desktop verification."""
from . import reports
from .reports import (API_REPORT, GATE, MANIFEST, REPORT, TASK_RESULT, TUI_REPORT,
                      ReportModel, ReportSchemaError, parse)

__version__ = "0.4.2"

__all__ = ["API_REPORT", "GATE", "MANIFEST", "REPORT", "TASK_RESULT", "TUI_REPORT",
           "ReportModel", "ReportSchemaError", "__version__", "parse", "reports"]
