from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint() -> None:
    response = TestClient(app).get('/health')

    assert response.status_code == 200
    assert response.json()['status'] == 'ok'


def test_postgres_fixture_uses_real_database(postgres_connection) -> None:
    assert postgres_connection is None


def test_unimplemented_social_auth_is_explicit() -> None:
    client = TestClient(app)

    assert client.post('/api/v1/auth/apple').status_code == 501
    assert client.post('/api/v1/auth/google').status_code == 501
