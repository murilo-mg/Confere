import pytest
from fastapi.testclient import TestClient

from confere import __version__
from confere.config import Limits
from confere.main import create_app


def test_health_and_home() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/healthz")
        assert response.status_code == 200
        assert response.json() == {"status": "ok", "version": __version__}
        assert "ainda não" in client.get("/").text
        assert client.post("/upload").status_code == 404


@pytest.mark.parametrize("bad", ["0", "-1", "1.0", "foo", " 1", "١"])
def test_invalid_env(monkeypatch: pytest.MonkeyPatch, bad: str) -> None:
    monkeypatch.setenv("CONFERE_MAX_ROWS_PER_SOURCE", bad)
    with pytest.raises(ValueError):
        Limits.from_env()


def test_region_limit_is_cumulative() -> None:
    limits = Limits(max_rows_per_source=100, max_columns=10, max_cells_per_run=1000)
    limits.validate_region(rows_left=50, cols_left=10, rows_right=50, cols_right=10)
    with pytest.raises(ValueError):
        limits.validate_region(rows_left=51, cols_left=10, rows_right=50, cols_right=10)


def test_region_rejects_negative_and_bool() -> None:
    limits = Limits()
    for bad in (-1, True):
        with pytest.raises(ValueError):
            limits.validate_region(rows_left=bad, cols_left=1, rows_right=1, cols_right=1)


def test_minimal_http_surface() -> None:
    with TestClient(create_app()) as client:
        for path in ("/", "/healthz"):
            response = client.get(path)
            assert response.headers["cache-control"] == "no-store"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        for path in ("/openapi.json", "/docs", "/redoc"):
            assert client.get(path).status_code == 404
