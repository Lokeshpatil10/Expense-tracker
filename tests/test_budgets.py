from typing import Optional

import pytest

from app import models
from tests import conftest


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.drop_all(bind=conftest.engine)
    models.Base.metadata.create_all(bind=conftest.engine)
    yield


def _register(client, email: str = "budgets@example.com") -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Budgets User",
            "email": email,
            "password": "password123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_category(
    client,
    token: str,
    name: str = "Travel",
    category_type: str = "expense",
) -> dict:
    response = client.post(
        "/api/v1/categories",
        headers=_auth_headers(token),
        json={"name": name, "type": category_type},
    )
    assert response.status_code == 201
    return response.json()


def _create_budget(
    client,
    token: str,
    category_id: str,
    *,
    month: str = "2026-12",
    limit_amount: str = "1000.00",
    currency: Optional[str] = None,
) -> dict:
    payload = {
        "category_id": category_id,
        "month": month,
        "limit_amount": limit_amount,
    }
    if currency is not None:
        payload["currency"] = currency
    response = client.post(
        "/api/v1/budgets",
        headers=_auth_headers(token),
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


def _create_transaction(
    client,
    token: str,
    *,
    amount: str,
    category_id: Optional[str] = None,
    transaction_type: str = "expense",
    currency: Optional[str] = None,
    transaction_date: str = "2026-12-15",
) -> dict:
    payload = {
        "amount": amount,
        "type": transaction_type,
        "transaction_date": transaction_date,
    }
    if category_id is not None:
        payload["category_id"] = category_id
    if currency is not None:
        payload["currency"] = currency
    response = client.post(
        "/api/v1/transactions",
        headers=_auth_headers(token),
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


class TestCreateBudget:
    def test_create_uses_default_currency_and_month_bounds(self, client):
        token = _register(client)
        category = _create_category(client, token)
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            json={
                "category_id": category["id"],
                "month": "2026-12",
                "limit_amount": "1000",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["category_id"] == category["id"]
        assert data["limit_amount"] == "1000.00"
        assert data["currency"] == "INR"
        assert data["period_start"] == "2026-12-01"
        assert data["period_end"] == "2026-12-31"
        assert data["amount_spent"] == "0.00"
        assert data["remaining_amount"] == "1000.00"

    def test_create_with_explicit_currency_and_leap_february(self, client):
        token = _register(client)
        category = _create_category(client, token)
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            json={
                "category_id": category["id"],
                "month": "2024-02",
                "limit_amount": "500.50",
                "currency": "usd",
            },
        )
        assert response.status_code == 201
        data = response.json()
        assert data["currency"] == "USD"
        assert data["period_start"] == "2024-02-01"
        assert data["period_end"] == "2024-02-29"

    def test_create_counts_existing_matching_transactions(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_transaction(
            client,
            token,
            amount="120.00",
            category_id=category["id"],
            transaction_date="2026-12-10",
        )
        _create_transaction(
            client,
            token,
            amount="80.00",
            category_id=category["id"],
            currency="USD",
            transaction_date="2026-12-10",
        )
        budget = _create_budget(client, token, category["id"])
        assert budget["amount_spent"] == "120.00"
        assert budget["remaining_amount"] == "880.00"

    def test_create_rejects_income_category(self, client):
        token = _register(client)
        category = _create_category(client, token, "Bonus", "income")
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            json={
                "category_id": category["id"],
                "month": "2026-12",
                "limit_amount": "1000.00",
            },
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CATEGORY_TYPE_MISMATCH"

    def test_create_rejects_other_users_or_missing_category(self, client):
        token_a = _register(client, "budgeta@example.com")
        token_b = _register(client, "budgetb@example.com")
        category = _create_category(client, token_a)
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token_b),
            json={
                "category_id": category["id"],
                "month": "2026-12",
                "limit_amount": "1000.00",
            },
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token_b),
            json={
                "category_id": "00000000-0000-0000-0000-000000000000",
                "month": "2026-12",
                "limit_amount": "1000.00",
            },
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    @pytest.mark.parametrize(
        "overrides",
        [
            {"month": "2026-13"},
            {"month": "2026-1"},
            {"month": "not-a-month"},
            {"limit_amount": "0"},
            {"limit_amount": "-10.00"},
            {"limit_amount": "1.234"},
            {"currency": "US"},
            {"currency": "12A"},
        ],
    )
    def test_create_validation_errors_use_envelope(self, client, overrides):
        token = _register(client)
        category = _create_category(client, token)
        payload = {
            "category_id": category["id"],
            "month": "2026-12",
            "limit_amount": "1000.00",
        }
        payload.update(overrides)
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            json=payload,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_create_duplicate_category_month_conflict(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_budget(client, token, category["id"], month="2026-12")
        response = client.post(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            json={
                "category_id": category["id"],
                "month": "2026-12",
                "limit_amount": "2000.00",
            },
        )
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "BUDGET_ALREADY_EXISTS"

        other_category = _create_category(client, token, "Food")
        assert (
            _create_budget(client, token, other_category["id"], month="2026-12")[
                "limit_amount"
            ]
            == "1000.00"
        )
        assert (
            _create_budget(client, token, category["id"], month="2027-01")[
                "limit_amount"
            ]
            == "1000.00"
        )

    def test_unauthenticated_returns_error_envelope(self, client):
        response = client.get("/api/v1/budgets")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


class TestBudgetListAndProgress:
    def test_list_filters_orders_and_paginates(self, client):
        token = _register(client)
        travel = _create_category(client, token, "Travel")
        food = _create_category(client, token, "Food")
        nov = _create_budget(
            client, token, travel["id"], month="2026-11", limit_amount="100.00"
        )
        dec_travel = _create_budget(
            client, token, travel["id"], month="2026-12", limit_amount="200.00"
        )
        _create_budget(
            client, token, food["id"], month="2026-12", limit_amount="300.00"
        )

        response = client.get("/api/v1/budgets", headers=_auth_headers(token))
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert data["total_pages"] == 1
        assert data["page"] == 1
        assert data["items"][0]["period_start"] == "2026-12-01"
        assert data["items"][-1]["id"] == nov["id"]

        filtered = client.get(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            params={"month": "2026-12", "category_id": travel["id"]},
        ).json()
        assert filtered["total"] == 1
        assert filtered["items"][0]["id"] == dec_travel["id"]

        page_one = client.get(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            params={"page": 1, "limit": 1, "month": "2026-12"},
        ).json()
        assert page_one["total"] == 2
        assert page_one["total_pages"] == 2
        assert len(page_one["items"]) == 1

        page_two = client.get(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            params={"page": 2, "limit": 1, "month": "2026-12"},
        ).json()
        assert len(page_two["items"]) == 1
        assert page_two["items"][0]["id"] != page_one["items"][0]["id"]

    def test_list_rejects_invalid_month(self, client):
        token = _register(client)
        response = client.get(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            params={"month": "2026-13"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_list_excludes_other_users_budgets(self, client):
        token_a = _register(client, "budgeta@example.com")
        token_b = _register(client, "budgetb@example.com")
        category = _create_category(client, token_a)
        _create_budget(client, token_a, category["id"])
        response = client.get("/api/v1/budgets", headers=_auth_headers(token_b))
        assert response.status_code == 200
        assert response.json()["total"] == 0
        assert response.json()["items"] == []

    def test_progress_counts_matching_expenses_only(self, client):
        token = _register(client)
        travel = _create_category(client, token, "Travel")
        food = _create_category(client, token, "Food")
        salary = _create_category(client, token, "Income Test", "income")
        budget = _create_budget(
            client, token, travel["id"], month="2026-12", limit_amount="1000.00"
        )

        first = _create_transaction(
            client,
            token,
            amount="100.00",
            category_id=travel["id"],
            transaction_date="2026-12-01",
        )
        second = _create_transaction(
            client,
            token,
            amount="200.00",
            category_id=travel["id"],
            transaction_date="2026-12-31",
        )
        _create_transaction(
            client,
            token,
            amount="50.00",
            category_id=travel["id"],
            transaction_date="2026-11-30",
        )
        _create_transaction(
            client,
            token,
            amount="50.00",
            category_id=travel["id"],
            transaction_date="2027-01-01",
        )
        _create_transaction(
            client,
            token,
            amount="300.00",
            category_id=travel["id"],
            currency="USD",
            transaction_date="2026-12-15",
        )
        _create_transaction(
            client,
            token,
            amount="400.00",
            category_id=food["id"],
            transaction_date="2026-12-15",
        )
        _create_transaction(
            client,
            token,
            amount="500.00",
            category_id=salary["id"],
            transaction_type="income",
            transaction_date="2026-12-15",
        )

        detail = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        )
        assert detail.status_code == 200
        data = detail.json()
        assert data["amount_spent"] == "300.00"
        assert data["remaining_amount"] == "700.00"

        response = client.patch(
            f"/api/v1/transactions/{first['id']}",
            headers=_auth_headers(token),
            json={"amount": "150.00"},
        )
        assert response.status_code == 200
        detail = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        ).json()
        assert detail["amount_spent"] == "350.00"
        assert detail["remaining_amount"] == "650.00"

        response = client.delete(
            f"/api/v1/transactions/{second['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 204
        detail = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        ).json()
        assert detail["amount_spent"] == "150.00"
        assert detail["remaining_amount"] == "850.00"

    def test_overspent_budget_has_negative_remaining(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_transaction(client, token, amount="150.00", category_id=category["id"])
        budget = _create_budget(client, token, category["id"], limit_amount="100.00")
        assert budget["amount_spent"] == "150.00"
        assert budget["remaining_amount"] == "-50.00"

    def test_list_includes_calculated_progress(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_transaction(client, token, amount="40.00", category_id=category["id"])
        _create_budget(
            client, token, category["id"], month="2026-12", limit_amount="100.00"
        )
        _create_budget(
            client, token, category["id"], month="2027-01", limit_amount="200.00"
        )
        data = client.get(
            "/api/v1/budgets",
            headers=_auth_headers(token),
            params={"month": "2026-12"},
        ).json()
        assert data["items"][0]["amount_spent"] == "40.00"
        assert data["items"][0]["remaining_amount"] == "60.00"


class TestBudgetUpdateAndDelete:
    def test_patch_limit_and_currency_recalculates_progress(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_transaction(
            client,
            token,
            amount="120.00",
            category_id=category["id"],
            currency="USD",
        )
        budget = _create_budget(
            client, token, category["id"], month="2026-12", limit_amount="500.00"
        )
        assert budget["amount_spent"] == "0.00"

        response = client.patch(
            f"/api/v1/budgets/{budget['id']}",
            headers=_auth_headers(token),
            json={"limit_amount": "600.00", "currency": "usd"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["limit_amount"] == "600.00"
        assert data["currency"] == "USD"
        assert data["amount_spent"] == "120.00"
        assert data["remaining_amount"] == "480.00"

        response = client.patch(
            f"/api/v1/budgets/{budget['id']}",
            headers=_auth_headers(token),
            json={"limit_amount": "700.00"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["limit_amount"] == "700.00"
        assert data["currency"] == "USD"

    @pytest.mark.parametrize(
        "payload",
        [
            {"limit_amount": None},
            {"currency": None},
            {"limit_amount": "0"},
            {"limit_amount": "1.234"},
            {"currency": "US"},
            {"category_id": "00000000-0000-0000-0000-000000000000"},
            {"month": "2027-01"},
        ],
    )
    def test_patch_validation_errors_use_envelope(self, client, payload):
        token = _register(client)
        category = _create_category(client, token)
        budget = _create_budget(client, token, category["id"])
        response = client.patch(
            f"/api/v1/budgets/{budget['id']}",
            headers=_auth_headers(token),
            json=payload,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_other_user_budget_returns_404(self, client):
        token_a = _register(client, "budgeta@example.com")
        token_b = _register(client, "budgetb@example.com")
        category = _create_category(client, token_a)
        budget = _create_budget(client, token_a, category["id"])

        get_response = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token_b)
        )
        assert get_response.status_code == 404
        assert get_response.json()["error"]["code"] == "BUDGET_NOT_FOUND"

        patch_response = client.patch(
            f"/api/v1/budgets/{budget['id']}",
            headers=_auth_headers(token_b),
            json={"limit_amount": "1.00"},
        )
        assert patch_response.status_code == 404
        assert patch_response.json()["error"]["code"] == "BUDGET_NOT_FOUND"

        delete_response = client.delete(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token_b)
        )
        assert delete_response.status_code == 404
        assert delete_response.json()["error"]["code"] == "BUDGET_NOT_FOUND"

    def test_delete_budget(self, client):
        token = _register(client)
        category = _create_category(client, token)
        budget = _create_budget(client, token, category["id"])
        response = client.delete(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        )
        assert response.status_code == 204

        response = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "BUDGET_NOT_FOUND"

    def test_deleting_category_cascades_budgets_and_clears_transactions(self, client):
        token = _register(client)
        category = _create_category(client, token)
        transaction = _create_transaction(
            client, token, amount="50.00", category_id=category["id"]
        )
        budget = _create_budget(client, token, category["id"])

        response = client.delete(
            f"/api/v1/categories/{category['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 204

        response = client.get(
            f"/api/v1/budgets/{budget['id']}", headers=_auth_headers(token)
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "BUDGET_NOT_FOUND"

        detail = client.get(
            f"/api/v1/transactions/{transaction['id']}",
            headers=_auth_headers(token),
        )
        assert detail.status_code == 200
        assert detail.json()["category_id"] is None

    def test_category_type_change_blocked_when_budget_exists(self, client):
        token = _register(client)
        category = _create_category(client, token)
        _create_budget(client, token, category["id"])
        response = client.patch(
            f"/api/v1/categories/{category['id']}",
            headers=_auth_headers(token),
            json={"type": "income"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CATEGORY_TYPE_CHANGE_NOT_ALLOWED"
