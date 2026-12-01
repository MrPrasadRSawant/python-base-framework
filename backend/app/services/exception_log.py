from sqlalchemy import and_, func

from app.core.service_tracking import track_service
from app.models import ExceptionLog
from app.schemas.exception_log import ExceptionLogSummary
from app.schemas.search import SearchRequest, SortDirection
from app.services.base import AUDIT_FIELDS, BaseService


class ExceptionLogService(BaseService):
    model = ExceptionLog
    filter_fields = (
        "request_id",
        "status_code",
        "error_code",
        "exception_type",
        "level",
        "logger",
        "method",
        "path",
        "route",
        "endpoint",
        "environment",
        "hostname",
        "occurred_on",
        *AUDIT_FIELDS,
    )
    sort_fields = ("occurred_on", "created_on", "status_code", "error_code", "exception_type")
    search_fields = ("message", "path", "exception_type", "error_code")
    default_sort = (("occurred_on", SortDirection.DESC),)

    @track_service
    async def summarize(self, request: SearchRequest) -> ExceptionLogSummary:
        """Totals over every record matching the search, ignoring paging."""
        query, _ = self.build_query(request)
        status = ExceptionLog.status_code
        summary = query.with_only_columns(
            func.count().filter(status >= 500).label("server_errors"),
            func.count().filter(and_(status >= 400, status < 500)).label("client_errors"),
            func.count(ExceptionLog.exception_type.distinct()).label("distinct_types"),
        )
        row = (await self.db.execute(summary)).mappings().one()
        return ExceptionLogSummary(**row)
