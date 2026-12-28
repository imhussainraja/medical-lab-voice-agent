from __future__ import annotations

from cll_bot.adapters.postgres._table import TableWriter
from cll_bot.core.models import Doctor


class PostgresDoctors(TableWriter[Doctor]):
    """Implements the DoctorWriter port. A reload replaces the whole table atomically."""

    table = "doctors"
    row_type = Doctor
