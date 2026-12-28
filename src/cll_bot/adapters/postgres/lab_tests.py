from __future__ import annotations

from cll_bot.adapters.postgres._table import TableWriter
from cll_bot.core.models import LabTest


class PostgresLabTests(TableWriter[LabTest]):
    """Implements the LabTestWriter port. A reload replaces the whole table atomically."""

    table = "test"
    row_type = LabTest
