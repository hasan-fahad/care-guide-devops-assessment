import json
import logging

from fastapi.testclient import TestClient

from app.main import JsonFormatter, app


def test_root_endpoint():
    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200

    data = response.json()
    assert data["application"] == "care-guide-api"
    assert data["version"] == "1.0.0"
    assert data["environment"] == "development"
    assert data["message"] == "Care Guide API is running"


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200

    data = response.json()
    assert data["status"] == "healthy"
    assert data["application"] == "care-guide-api"
    assert "timestamp" in data


def test_metrics_endpoint():
    with TestClient(app) as client:
        response = client.get("/metrics")

    assert response.status_code == 200
    assert "http_requests_total" in response.text
    assert "http_request_duration_seconds" in response.text
    assert "http_request_errors_total" in response.text


def test_request_metrics_are_recorded():
    with TestClient(app) as client:
        client.get("/health")
        response = client.get("/metrics")

    assert response.status_code == 200
    assert 'endpoint="/health"' in response.text
    assert 'method="GET"' in response.text


def test_json_formatter_includes_extra_fields():
    record = logging.LogRecord(
        name="care-guide",
        level=logging.INFO,
        pathname="",
        lineno=1,
        msg="HTTP request completed",
        args=(),
        exc_info=None,
    )

    record.method = "GET"
    record.endpoint = "/health"
    record.status_code = 200
    record.duration_seconds = 0.002

    output = JsonFormatter().format(record)
    data = json.loads(output)

    assert data["message"] == "HTTP request completed"
    assert data["method"] == "GET"
    assert data["endpoint"] == "/health"
    assert data["status_code"] == 200
    assert data["duration_seconds"] == 0.002
    assert "timestamp" in data


def test_json_formatter_includes_exception():
    try:
        1 / 0
    except ZeroDivisionError:
        import sys
        exc_info = sys.exc_info()

    record = logging.LogRecord(
        name="care-guide",
        level=logging.ERROR,
        pathname="",
        lineno=1,
        msg="Test exception",
        args=(),
        exc_info=exc_info,
    )

    data = json.loads(JsonFormatter().format(record))

    assert data["message"] == "Test exception"
    assert "ZeroDivisionError" in data["exception"]


def test_http_500_increments_error_counter():
    async def failing_endpoint():
        raise RuntimeError("Simulated application failure")

    app.add_api_route(
        "/test-error",
        failing_endpoint,
        methods=["GET"],
        include_in_schema=False,
    )

    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            response = client.get("/test-error")
            metrics_response = client.get("/metrics")

        assert response.status_code == 500
        assert 'endpoint="/test-error"' in metrics_response.text
        assert 'http_request_errors_total{endpoint="/test-error",method="GET"} 1.0' in metrics_response.text
    finally:
        app.router.routes[:] = [
            route for route in app.router.routes
            if getattr(route, "path", None) != "/test-error"
        ]


def test_application_shutdown_log(monkeypatch):
    from app import main as main_module

    messages = []

    def capture_info(message, *args, **kwargs):
        messages.append(message)

    monkeypatch.setattr(main_module.logger, "info", capture_info)

    with TestClient(app):
        pass

    assert "Application starting" in messages
    assert "Application shutting down" in messages
