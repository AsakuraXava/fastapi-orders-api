import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite://")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest")

from app.auth import hash_password  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Product, User  # noqa: E402


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestingSessionLocal() as db:
        admin = User(
            email="admin@example.com",
            hashed_password=hash_password("password123"),
            full_name="Admin User",
            role="admin",
        )
        product = Product(
            name="Notebook",
            category="stationery",
            description="A5",
            price="199.00",
            stock=50,
        )
        db.add_all([admin, product])
        db.commit()
        db.refresh(product)
        product_id = product.id

    with TestClient(app) as test_client:
        yield test_client, product_id

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def test_orders_total_and_permissions(client):
    test_client, product_id = client
    test_client.post(
        "/register",
        json={"email": "u1@example.com", "password": "secret123", "full_name": "User 1"},
    )
    token = test_client.post(
        "/token", data={"username": "u1@example.com", "password": "secret123"}
    ).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = test_client.post(
        "/orders", json={"product_id": product_id, "quantity": 2}, headers=headers
    )
    assert created.status_code == 201
    assert created.json()["total"] == "398.00"
