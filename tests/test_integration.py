import pytest
from fastapi.testclient import TestClient
from src.api.routes import app
from src.models.database import init_db, SessionLocal, engine
from src.config import settings

client = TestClient(app)

@pytest.fixture(autouse=True)
def setup_database():
    """Setup test database"""
    init_db()
    yield
    # Cleanup if needed

def test_health_endpoint():
    """Test health check"""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_get_orders_requires_auth():
    """Test that orders endpoint requires authentication"""
    response = client.get("/orders")
    assert response.status_code == 403

def test_get_orders_with_auth():
    """Test orders endpoint with authentication"""
    headers = {"Authorization": f"Bearer {settings.API_KEY}"}
    response = client.get("/orders", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)

def test_pipeline_run_auth():
    """Test pipeline run requires authentication"""
    response = client.post("/pipeline/run")
    assert response.status_code == 403

def test_get_exceptions():
    """Test exceptions endpoint"""
    headers = {"Authorization": f"Bearer {settings.API_KEY}"}
    response = client.get("/exceptions", headers=headers)
    assert response.status_code == 200
    assert isinstance(response.json(), list)