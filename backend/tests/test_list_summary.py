"""metadata.summary: totals over every matching record, only where declared."""

import uuid
from datetime import UTC, datetime

import pytest

from app.models import ExceptionLog, RequestLog

SEARCH = "/api/v1/exception-logs/search"


@pytest.fixture
async def marker(db_session_factory):
    """Four exceptions sharing a unique path: two 5xx, one 4xx, one without status."""
    path = f"/summary-{uuid.uuid4().hex}"
    rows = [(500, "ValueError"), (503, "KeyError"), (404, "KeyError"), (None, None)]
    async with db_session_factory() as db:
        db.add_all(
            ExceptionLog(
                occurred_on=datetime.now(UTC),
                level="ERROR",
                logger="test",
                message="boom",
                path=path,
                status_code=status,
                exception_type=kind,
            )
            for status, kind in rows
        )
        await db.commit()
    return path


async def _search(api, headers, path, *filters, **body):
    filters = [{"field": "path", "value": path}, *filters]
    response = await api.post(SEARCH, headers=headers, json={"filters": filters, **body})
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.anyio
async def test_summary_covers_all_pages(api, admin_headers, marker):
    data = await _search(api, admin_headers, marker, limit=1)
    assert len(data["records"]) == 1
    assert data["metadata"]["total_count"] == 4
    assert data["metadata"]["summary"] == {
        "server_errors": 2,
        "client_errors": 1,
        "distinct_types": 2,
    }


@pytest.mark.anyio
async def test_summary_respects_filters(api, admin_headers, marker):
    only_5xx = {"field": "status_code", "op": "gte", "value": 500}
    data = await _search(api, admin_headers, marker, only_5xx)
    assert data["metadata"]["summary"] == {
        "server_errors": 2,
        "client_errors": 0,
        "distinct_types": 2,
    }


@pytest.mark.anyio
async def test_summary_of_nothing_is_zero(api, admin_headers, marker):
    data = await _search(api, admin_headers, f"{marker}-none")
    assert set(data["metadata"]["summary"].values()) == {0}


@pytest.mark.anyio
async def test_no_summary_without_total(api, admin_headers, marker):
    data = await _search(api, admin_headers, marker, include_total=False)
    assert data["metadata"]["summary"] is None


@pytest.mark.anyio
async def test_request_report_average(api, admin_headers, db_session_factory):
    route = f"/summary-{uuid.uuid4().hex}"
    async with db_session_factory() as db:
        db.add_all(
            RequestLog(
                id=uuid.uuid4(),
                started_on=datetime.now(UTC),
                method="GET",
                route=route,
                endpoint="test.endpoint",
                status_code=200,
                duration_ms=ms,
            )
            for ms in (100.0, 300.0)
        )
        await db.commit()

    async def average(value):
        body = {"filters": [{"field": "route", "value": value}], "limit": 1}
        response = await api.post("/api/v1/requests/report", headers=admin_headers, json=body)
        assert response.status_code == 200, response.text
        return response.json()["metadata"]["summary"]["average_duration_ms"]

    assert await average(route) == 200.0
    assert await average(f"{route}-none") == 0.0


@pytest.mark.anyio
async def test_plain_lists_have_no_summary(api, admin_headers):
    response = await api.get("/api/v1/roles", headers=admin_headers)
    assert response.status_code == 200
    assert "summary" not in response.json()["metadata"]
