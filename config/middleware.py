import logging

from django.db import OperationalError
from django.http import HttpResponse
from django.template.loader import get_template


logger = logging.getLogger(__name__)


class DatabaseUnavailableMiddleware:
    """Show a safe maintenance response when the database cannot be reached."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        try:
            return self.get_response(request)
        except OperationalError as exception:
            return self._service_unavailable(request, exception)

    def process_exception(self, request, exception):
        if isinstance(exception, OperationalError):
            return self._service_unavailable(request, exception)
        return None

    @staticmethod
    def _service_unavailable(request, exception):
        logger.error(
            "Database connection failed while processing %s",
            request.path,
            exc_info=(type(exception), exception, exception.__traceback__),
        )
        response = HttpResponse(
            get_template("503.html").render({}),
            status=503,
            content_type="text/html; charset=utf-8",
        )
        response["Retry-After"] = "60"
        response["Cache-Control"] = "no-store"
        return response
