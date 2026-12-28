import pytest

from app import models
from tests import conftest


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.drop_all(bind=conftest.engine)
    models.Base.metadata.create_all(bind=conftest.engine)
    yield


def _register(client, email: str = "categories@example.com") -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Categories User",
            "email": email,
            "password": "password123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestDefaultCategories:
    def test_registration_seeds_default_categories(self, client):
        token = _register(client)
        response = client.get("/api/v1/categories", headers=_auth_headers(token))
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 16
        assert data["total_pages"] == 1
        names = {item["name"] for item in data["items"]}
        assert "Food & Dining" in names
        assert "Salary" in names
        assert all("is_active" not in item for item in data["items"])


class TestCategoryCrud:
    def test_create_category(self, client):
        token = _register(client)
        response = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        )
        assert response.status_code == 201
        data = response.json()
        assert data["name"] == "Travel"
        assert data["type"] == "expense"
        assert "is_active" not in data

    def test_create_duplicate_name_case_insensitive(self, client):
        token = _register(client)
        response = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "food & dining", "type": "expense"},
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "CATEGORY_ALREADY_EXISTS"

    def test_create_trims_and_rejects_blank_name(self, client):
        token = _register(client)
        response = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "  Travel  ", "type": "expense"},
        )
        assert response.status_code == 201
        assert response.json()["name"] == "Travel"

        response = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "   ", "type": "expense"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_patch_category_name_and_type(self, client):
        token = _register(client)
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        ).json()
        response = client.patch(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
            json={"name": "Bonus", "type": "income"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Bonus"
        assert data["type"] == "income"
        assert "is_active" not in data

    def test_patch_category_duplicate_name_conflict(self, client):
        token = _register(client)
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        ).json()
        response = client.patch(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
            json={"name": "food & dining"},
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "CATEGORY_ALREADY_EXISTS"

    def test_patch_category_rejects_blank_name(self, client):
        token = _register(client)
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        ).json()
        response = client.patch(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
            json={"name": "   "},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_patch_type_change_blocked_when_transactions_use_category(self, client):
        token = _register(client)
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        ).json()
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json={
                "amount": "10.00",
                "type": "expense",
                "category_id": created["id"],
                "transaction_date": "2026-12-20",
            },
        )
        assert response.status_code == 201

        response = client.patch(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
            json={"type": "income"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CATEGORY_TYPE_CHANGE_NOT_ALLOWED"

    def test_delete_category_clears_transaction_references(self, client):
        token = _register(client)
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        ).json()
        transaction = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json={
                "amount": "10.00",
                "type": "expense",
                "category_id": created["id"],
                "transaction_date": "2026-12-20",
            },
        ).json()

        response = client.delete(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 204

        listing = client.get("/api/v1/categories", headers=_auth_headers(token))
        names = {item["name"] for item in listing.json()["items"]}
        assert "Travel" not in names
        assert listing.json()["total"] == 16

        detail = client.get(
            f"/api/v1/transactions/{transaction['id']}",
            headers=_auth_headers(token),
        )
        assert detail.status_code == 200
        assert detail.json()["category_id"] is None

        response = client.delete(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

        response = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token),
            json={"name": "Travel", "type": "expense"},
        )
        assert response.status_code == 201

    def test_pagination(self, client):
        token = _register(client)
        response = client.get(
            "/api/v1/categories",
            headers=_auth_headers(token),
            params={"page": 2, "limit": 5},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 2
        assert data["limit"] == 5
        assert data["total"] == 16
        assert data["total_pages"] == 4
        assert len(data["items"]) == 5


class TestCategoryAuthorization:
    def test_other_users_category_returns_404(self, client):
        token_a = _register(client, "usera@example.com")
        token_b = _register(client, "userb@example.com")
        created = client.post(
            "/api/v1/categories",
            headers=_auth_headers(token_a),
            json={"name": "Travel", "type": "expense"},
        ).json()

        response = client.patch(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token_b),
            json={"name": "Hack"},
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

        response = client.delete(
            f"/api/v1/categories/{created['id']}",
            headers=_auth_headers(token_b),
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    def test_unauthenticated_returns_error_envelope(self, client):
        response = client.get("/api/v1/categories")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"
