import time
from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from prometheus_client import Counter, Histogram

HTTP_REQUESTS_TOTAL = Counter(
    "gr_http_requests_total",
    "Total HTTP requests processed",
    ["method", "path", "status"],
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "gr_http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)


async def metrics_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Record Prometheus request count and latency."""
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    route = request.scope.get("route")
    path_label = getattr(route, "path", request.url.path)
    HTTP_REQUESTS_TOTAL.labels(
        method=request.method,
        path=path_label,
        status=str(response.status_code),
    ).inc()
    HTTP_REQUEST_DURATION_SECONDS.labels(
        method=request.method,
        path=path_label,
    ).observe(elapsed)
    return response
