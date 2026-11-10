from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import MultipleResultsFound

from services.ticket_service import _generate_ticket_number


class _ScalarResult:
    def __init__(self, values):
        self.values = values

    def scalar_one_or_none(self):
        if len(self.values) > 1:
            raise MultipleResultsFound()
        return self.values[0] if self.values else None


class _TicketQuerySession:
    """Fake only the database boundary; preserve SQL LIMIT behavior."""

    async def execute(self, statement):
        year = datetime.now(timezone.utc).year
        values = [f"INC-{year}-000002", f"INC-{year}-000001"]
        limit = statement._limit_clause
        if limit is not None:
            values = values[: int(limit.value)]
        return _ScalarResult(values)


@pytest.mark.asyncio
async def test_ticket_number_generation_handles_multiple_existing_tickets():
    year = datetime.now(timezone.utc).year

    result = await _generate_ticket_number(_TicketQuerySession())

    assert result == f"INC-{year}-000003"
