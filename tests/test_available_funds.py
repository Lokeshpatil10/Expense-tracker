from typing import Optional

import pytest

from app import models
from tests import conftest


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.drop_all(bind=conftest.engine)
    models.Base.metadata.create_all(bind=conftest.engine)
    yield


def _register(client, email: str = "funds@example.com") -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Funds User",
            "email": email,
            "password": "password123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_transaction(
    client,
    token: str,
    *,
    amount: str,
    transaction_type: str,
    currency: Optional[str] = None,
) -> dict:
    payload = {
        "amount": amount,
        "type": transaction_type,
        "transaction_date": "2026-12-20",
    }
    if currency is not None:
        payload["currency"] = currency
    response = client.post(
        "/api/v1/transactions",
        headers=_auth_headers(token),
        json=payload,
    )
    assert response.status_code == 201
    return response.json()


class TestOpeningFundsProfile:
    def test_opening_funds_unset_by_default(self, client):
        token = _register(client)
        profile = client.get("/api/v1/users/me", headers=_auth_headers(token))
        assert profile.status_code == 200
        data = profile.json()
        assert data["opening_available_funds"] is None
        assert data["opening_funds_currency"] is None

        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        )
        assert summary.status_code == 200
        data = summary.json()
        assert data == {
            "currency": "INR",
            "has_opening_funds": False,
            "opening_available_funds": None,
            "recorded_income": "0.00",
            "recorded_expenses": "0.00",
            "tracked_available_funds": None,
            "is_estimate": True,
        }

    def test_set_opening_funds_defaults_to_preferred_currency(self, client):
        token = _register(client)
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": "10000"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["opening_available_funds"] == "10000.00"
        assert data["opening_funds_currency"] == "INR"

        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["has_opening_funds"] is True
        assert summary["opening_available_funds"] == "10000.00"
        assert summary["tracked_available_funds"] == "10000.00"
        assert summary["currency"] == "INR"

    def test_explicit_currency_and_negative_opening_funds_allowed(self, client):
        token = _register(client)
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "opening_available_funds": "-500.50",
                "opening_funds_currency": "usd",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["opening_available_funds"] == "-500.50"
        assert data["opening_funds_currency"] == "USD"

        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["currency"] == "USD"
        assert summary["tracked_available_funds"] == "-500.50"

    def test_updating_amount_only_preserves_opening_currency(self, client):
        token = _register(client)
        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "opening_available_funds": "100.00",
                "opening_funds_currency": "USD",
            },
        )
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": "250.00"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["opening_available_funds"] == "250.00"
        assert data["opening_funds_currency"] == "USD"

    def test_setting_amount_uses_updated_preferred_currency_default(self, client):
        token = _register(client)
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "preferred_currency": "EUR",
                "opening_available_funds": "50.00",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["opening_funds_currency"] == "EUR"

    def test_clear_opening_funds_clears_currency(self, client):
        token = _register(client)
        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "opening_available_funds": "100.00",
                "opening_funds_currency": "USD",
            },
        )
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": None},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["opening_available_funds"] is None
        assert data["opening_funds_currency"] is None

        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["has_opening_funds"] is False
        assert summary["tracked_available_funds"] is None

    def test_clear_amount_with_currency_and_currency_without_amount_invalid(
        self, client
    ):
        token = _register(client)
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": "100.00"},
        )
        assert response.status_code == 200

        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "opening_available_funds": None,
                "opening_funds_currency": "USD",
            },
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_funds_currency": "USD"},
        )
        assert response.status_code == 200
        assert response.json()["opening_funds_currency"] == "USD"

        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_funds_currency": None},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": None},
        )
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_funds_currency": "USD"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "payload",
        [
            {"opening_available_funds": "1.234"},
            {"opening_available_funds": "1000000000000.00"},
            {"opening_available_funds": "10.00", "opening_funds_currency": "US"},
            {"opening_available_funds": "10.00", "opening_funds_currency": "12A"},
        ],
    )
    def test_opening_funds_validation_errors_use_envelope(self, client, payload):
        token = _register(client)
        response = client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json=payload,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


class TestAvailableFundsSummary:
    def test_balance_reflects_transaction_create_update_and_delete(self, client):
        token = _register(client)
        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={
                "opening_available_funds": "1000.00",
                "opening_funds_currency": "USD",
            },
        )
        income = _create_transaction(
            client, token, amount="200.00", transaction_type="income", currency="USD"
        )
        expense = _create_transaction(
            client, token, amount="20.00", transaction_type="expense", currency="USD"
        )
        _create_transaction(
            client, token, amount="999.00", transaction_type="income", currency="INR"
        )
        _create_transaction(client, token, amount="50.00", transaction_type="expense")

        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["currency"] == "USD"
        assert summary["has_opening_funds"] is True
        assert summary["opening_available_funds"] == "1000.00"
        assert summary["recorded_income"] == "200.00"
        assert summary["recorded_expenses"] == "20.00"
        assert summary["tracked_available_funds"] == "1180.00"
        assert summary["is_estimate"] is True

        response = client.patch(
            f"/api/v1/transactions/{expense['id']}",
            headers=_auth_headers(token),
            json={"amount": "30.00"},
        )
        assert response.status_code == 200
        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["recorded_expenses"] == "30.00"
        assert summary["tracked_available_funds"] == "1170.00"

        response = client.delete(
            f"/api/v1/transactions/{expense['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 204
        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["recorded_expenses"] == "0.00"
        assert summary["tracked_available_funds"] == "1200.00"

        response = client.delete(
            f"/api/v1/transactions/{income['id']}",
            headers=_auth_headers(token),
        )
        assert response.status_code == 204
        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["recorded_income"] == "0.00"
        assert summary["tracked_available_funds"] == "1000.00"

    def test_summary_without_opening_funds_still_reports_totals(self, client):
        token = _register(client)
        _create_transaction(client, token, amount="100.00", transaction_type="income")
        _create_transaction(client, token, amount="40.00", transaction_type="expense")
        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["currency"] == "INR"
        assert summary["has_opening_funds"] is False
        assert summary["opening_available_funds"] is None
        assert summary["recorded_income"] == "100.00"
        assert summary["recorded_expenses"] == "40.00"
        assert summary["tracked_available_funds"] is None

        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token),
            json={"opening_available_funds": "500.00"},
        )
        summary = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token)
        ).json()
        assert summary["tracked_available_funds"] == "560.00"

    def test_summary_isolated_per_user(self, client):
        token_a = _register(client, "fundsa@example.com")
        token_b = _register(client, "fundsb@example.com")
        client.patch(
            "/api/v1/users/me",
            headers=_auth_headers(token_a),
            json={"opening_available_funds": "100.00"},
        )
        _create_transaction(client, token_a, amount="900.00", transaction_type="income")

        summary_a = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token_a)
        ).json()
        summary_b = client.get(
            "/api/v1/users/me/available-funds", headers=_auth_headers(token_b)
        ).json()
        assert summary_a["tracked_available_funds"] == "1000.00"
        assert summary_b["has_opening_funds"] is False
        assert summary_b["recorded_income"] == "0.00"
        assert summary_b["recorded_expenses"] == "0.00"

    def test_available_funds_requires_authentication(self, client):
        response = client.get("/api/v1/users/me/available-funds")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"
