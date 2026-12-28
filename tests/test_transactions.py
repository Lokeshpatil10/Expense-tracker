from uuid import UUID

import pytest

from app import models
from tests import conftest


@pytest.fixture(autouse=True)
def setup_database():
    models.Base.metadata.drop_all(bind=conftest.engine)
    models.Base.metadata.create_all(bind=conftest.engine)
    yield


def _register(client, email: str = "transactions@example.com") -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "display_name": "Transactions User",
            "email": email,
            "password": "password123",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _create_category(
    client, token: str, name: str = "Travel", category_type: str = "expense"
) -> dict:
    response = client.post(
        "/api/v1/categories",
        headers=_auth_headers(token),
        json={"name": name, "type": category_type},
    )
    assert response.status_code == 201
    return response.json()


def _transaction_payload(**overrides) -> dict:
    payload = {
        "amount": "1250.00",
        "type": "expense",
        "transaction_date": "2026-12-20",
        "description": "Train ticket",
        "payment_method": "upi",
    }
    payload.update(overrides)
    return payload


def _create_transaction(client, token: str, **overrides) -> dict:
    response = client.post(
        "/api/v1/transactions",
        headers=_auth_headers(token),
        json=_transaction_payload(**overrides),
    )
    assert response.status_code == 201
    return response.json()


class TestCreateTransaction:
    def test_create_uses_user_default_currency_and_no_category(self, client):
        token = _register(client)
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json=_transaction_payload(),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["amount"] == "1250.00"
        assert data["currency"] == "INR"
        assert data["category_id"] is None
        assert data["type"] == "expense"
        assert data["transaction_date"] == "2026-12-20"
        assert data["description"] == "Train ticket"
        assert data["payment_method"] == "upi"
        assert "user_id" not in data

    def test_create_with_explicit_currency_and_category(self, client):
        token = _register(client)
        category = _create_category(client, token, "Travel", "expense")
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json=_transaction_payload(currency="usd", category_id=category["id"]),
        )
        assert response.status_code == 201
        data = response.json()
        assert data["currency"] == "USD"
        assert data["category_id"] == category["id"]

    def test_create_rejects_other_users_category(self, client):
        token_a = _register(client, "usera@example.com")
        token_b = _register(client, "userb@example.com")
        category = _create_category(client, token_a, "Travel", "expense")
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token_b),
            json=_transaction_payload(category_id=category["id"]),
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    def test_create_rejects_deleted_category(self, client):
        token = _register(client)
        category = _create_category(client, token, "Travel", "expense")
        client.delete(
            f"/api/v1/categories/{category['id']}",
            headers=_auth_headers(token),
        )
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json=_transaction_payload(category_id=category["id"]),
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    def test_create_rejects_category_type_mismatch(self, client):
        token = _register(client)
        category = _create_category(client, token, "Bonus", "income")
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json=_transaction_payload(category_id=category["id"], type="expense"),
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CATEGORY_TYPE_MISMATCH"

    @pytest.mark.parametrize(
        "overrides",
        [
            {"amount": "0"},
            {"amount": "-10.00"},
            {"amount": "1.234"},
            {"currency": "US"},
            {"description": "   "},
            {"payment_method": "   "},
            {"payment_method": "x" * 31},
        ],
    )
    def test_create_validation_errors_use_envelope(self, client, overrides):
        token = _register(client)
        response = client.post(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            json=_transaction_payload(**overrides),
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"


class TestListTransactions:
    def _seed_transactions(self, client, token: str) -> tuple[dict, dict, dict]:
        category = _create_category(client, token, "Travel", "expense")
        groceries = _create_category(client, token, "Household", "expense")
        first = _create_transaction(
            client,
            token,
            amount="10.00",
            transaction_date="2026-12-01",
            category_id=category["id"],
        )
        second = _create_transaction(
            client,
            token,
            amount="20.00",
            transaction_date="2026-12-15",
            category_id=groceries["id"],
        )
        third = _create_transaction(
            client,
            token,
            amount="30.00",
            type="income",
            transaction_date="2026-12-31",
        )
        return first, second, third

    def test_list_orders_by_date_desc_and_paginates(self, client):
        token = _register(client)
        first, second, third = self._seed_transactions(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"page": 1, "limit": 2},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["page"] == 1
        assert data["limit"] == 2
        assert data["total"] == 3
        assert data["total_pages"] == 2
        assert [item["id"] for item in data["items"]] == [third["id"], second["id"]]

        page_two = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"page": 2, "limit": 2},
        ).json()
        assert [item["id"] for item in page_two["items"]] == [first["id"]]

    def test_list_filters(self, client):
        token = _register(client)
        first, second, third = self._seed_transactions(client, token)

        date_filtered = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"date_from": "2026-12-10", "date_to": "2026-12-20"},
        ).json()
        assert [item["id"] for item in date_filtered["items"]] == [second["id"]]

        type_filtered = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"type": "income"},
        ).json()
        assert [item["id"] for item in type_filtered["items"]] == [third["id"]]

        category_filtered = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"category_id": first["category_id"]},
        ).json()
        assert [item["id"] for item in category_filtered["items"]] == [first["id"]]

    def test_list_rejects_inverted_date_range(self, client):
        token = _register(client)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"date_from": "2026-12-20", "date_to": "2026-12-10"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_list_excludes_other_users_transactions(self, client):
        token_a = _register(client, "usera@example.com")
        token_b = _register(client, "userb@example.com")
        _create_transaction(client, token_a)
        response = client.get("/api/v1/transactions", headers=_auth_headers(token_b))
        assert response.status_code == 200
        assert response.json()["total"] == 0
        assert response.json()["items"] == []


class TestUpdateAndDeleteTransaction:
    def test_patch_partial_and_clear_nullable_fields(self, client):
        token = _register(client)
        category = _create_category(client, token, "Travel", "expense")
        created = _create_transaction(client, token, category_id=category["id"])

        response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
            json={"amount": "99.50"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["amount"] == "99.50"
        assert data["description"] == "Train ticket"
        assert data["category_id"] == category["id"]

        response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
            json={
                "category_id": None,
                "description": None,
                "payment_method": None,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["category_id"] is None
        assert data["description"] is None
        assert data["payment_method"] is None

    @pytest.mark.parametrize(
        "field_name", ["amount", "type", "currency", "transaction_date"]
    )
    def test_patch_rejects_explicit_null_for_required_fields(self, client, field_name):
        token = _register(client)
        created = _create_transaction(client, token)
        response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
            json={field_name: None},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    def test_patch_type_change_with_incompatible_category_fails(self, client):
        token = _register(client)
        category = _create_category(client, token, "Travel", "expense")
        created = _create_transaction(client, token, category_id=category["id"])
        response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
            json={"type": "income"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "CATEGORY_TYPE_MISMATCH"

    def test_patch_rejects_deleted_category(self, client):
        token = _register(client)
        category = _create_category(client, token, "Travel", "expense")
        created = _create_transaction(client, token, category_id=category["id"])
        client.delete(
            f"/api/v1/categories/{category['id']}",
            headers=_auth_headers(token),
        )
        response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
            json={"category_id": category["id"]},
        )
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "CATEGORY_NOT_FOUND"

    def test_get_and_hard_delete_owned_transaction(self, client):
        token = _register(client)
        created = _create_transaction(client, token)

        detail = client.get(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
        )
        assert detail.status_code == 200
        assert detail.json()["id"] == created["id"]

        deleted = client.delete(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
        )
        assert deleted.status_code == 204

        missing = client.get(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token),
        )
        assert missing.status_code == 404
        assert missing.json()["error"]["code"] == "TRANSACTION_NOT_FOUND"

        db = conftest.TestingSessionLocal()
        try:
            assert (
                db.query(models.Transaction)
                .filter(models.Transaction.id == UUID(created["id"]))
                .first()
                is None
            )
        finally:
            db.close()

    def test_other_user_transaction_returns_404(self, client):
        token_a = _register(client, "usera@example.com")
        token_b = _register(client, "userb@example.com")
        created = _create_transaction(client, token_a)

        get_response = client.get(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token_b),
        )
        assert get_response.status_code == 404
        assert get_response.json()["error"]["code"] == "TRANSACTION_NOT_FOUND"

        patch_response = client.patch(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token_b),
            json={"amount": "1.00"},
        )
        assert patch_response.status_code == 404
        assert patch_response.json()["error"]["code"] == "TRANSACTION_NOT_FOUND"

        delete_response = client.delete(
            f"/api/v1/transactions/{created['id']}",
            headers=_auth_headers(token_b),
        )
        assert delete_response.status_code == 404
        assert delete_response.json()["error"]["code"] == "TRANSACTION_NOT_FOUND"

    def test_unauthenticated_returns_error_envelope(self, client):
        response = client.get("/api/v1/transactions")
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHORIZED"


class TestSearchTransactions:
    def _seed(self, client, token: str) -> tuple[dict, dict, dict, dict]:
        travel = _create_category(client, token, "Travel", "expense")
        household = _create_category(client, token, "Household", "expense")
        train = _create_transaction(
            client,
            token,
            amount="10.00",
            transaction_date="2026-12-01",
            category_id=travel["id"],
            description="Train ticket",
        )
        lunch = _create_transaction(
            client,
            token,
            amount="20.00",
            transaction_date="2026-12-15",
            category_id=household["id"],
            description="Lunch 50% off",
        )
        salary = _create_transaction(
            client,
            token,
            amount="30.00",
            type="income",
            transaction_date="2026-12-20",
            description="December salary",
        )
        decimal_item = _create_transaction(
            client,
            token,
            amount="40.00",
            transaction_date="2026-12-25",
            description="Lunch 500",
        )
        return train, lunch, salary, decimal_item

    def test_keyword_search_matches_description_case_insensitively(self, client):
        token = _register(client)
        train, _, _, _ = self._seed(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "  TRAIN  "},
        )
        assert response.status_code == 200
        assert [item["id"] for item in response.json()["items"]] == [train["id"]]

    def test_keyword_search_matches_category_name(self, client):
        token = _register(client)
        train, lunch, _, _ = self._seed(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "household"},
        )
        assert response.status_code == 200
        assert [item["id"] for item in response.json()["items"]] == [lunch["id"]]

        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "travel"},
        )
        assert [item["id"] for item in response.json()["items"]] == [train["id"]]

    def test_keyword_search_escapes_like_wildcards(self, client):
        token = _register(client)
        _, lunch, _, decimal_item = self._seed(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "50%"},
        )
        ids = [item["id"] for item in response.json()["items"]]
        assert ids == [lunch["id"]]
        assert decimal_item["id"] not in ids

        _create_transaction(client, token, description="a_b")
        _create_transaction(client, token, description="axb")
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "a_b"},
        )
        descriptions = [item["description"] for item in response.json()["items"]]
        assert descriptions == ["a_b"]

    def test_whitespace_keyword_is_ignored(self, client):
        token = _register(client)
        self._seed(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"q": "   "},
        )
        assert response.status_code == 200
        assert response.json()["total"] == 4

    def test_amount_range_filters_are_inclusive(self, client):
        token = _register(client)
        train, lunch, salary, decimal_item = self._seed(client, token)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"min_amount": "20.00", "max_amount": "30.00"},
        )
        ids = [item["id"] for item in response.json()["items"]]
        assert ids == [salary["id"], lunch["id"]]
        assert train["id"] not in ids
        assert decimal_item["id"] not in ids

        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"max_amount": "15.00"},
        )
        assert [item["id"] for item in response.json()["items"]] == [train["id"]]

    def test_combined_search_and_filters_with_pagination(self, client):
        token = _register(client)
        travel = _create_category(client, token, "Travel", "expense")
        for index, amount in enumerate(("100.00", "110.00", "120.00"), start=1):
            _create_transaction(
                client,
                token,
                amount=amount,
                transaction_date=f"2026-12-0{index}",
                category_id=travel["id"],
                description=f"Flight ticket {index}",
            )
        _create_transaction(
            client,
            token,
            amount="150.00",
            type="income",
            transaction_date="2026-12-04",
            category_id=None,
            description="Flight refund",
        )
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={
                "q": "flight",
                "type": "expense",
                "category_id": travel["id"],
                "date_from": "2026-12-01",
                "date_to": "2026-12-31",
                "min_amount": "105.00",
                "max_amount": "130.00",
                "page": 1,
                "limit": 1,
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 2
        assert data["total_pages"] == 2
        assert len(data["items"]) == 1
        assert data["items"][0]["amount"] == "120.00"

        page_two = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={
                "q": "flight",
                "type": "expense",
                "category_id": travel["id"],
                "date_from": "2026-12-01",
                "date_to": "2026-12-31",
                "min_amount": "105.00",
                "max_amount": "130.00",
                "page": 2,
                "limit": 1,
            },
        ).json()
        assert page_two["items"][0]["amount"] == "110.00"

    def test_search_is_scoped_to_current_user(self, client):
        token_a = _register(client, "usera@example.com")
        token_b = _register(client, "userb@example.com")
        _create_transaction(client, token_a, description="Private holiday")
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token_b),
            params={"q": "private"},
        )
        assert response.status_code == 200
        assert response.json()["total"] == 0

    def test_invalid_amount_range_returns_validation_error(self, client):
        token = _register(client)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params={"min_amount": "100.00", "max_amount": "10.00"},
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "params",
        [
            {"min_amount": "-1"},
            {"max_amount": "-1"},
            {"min_amount": "abc"},
        ],
    )
    def test_invalid_amount_values_return_validation_error(self, client, params):
        token = _register(client)
        response = client.get(
            "/api/v1/transactions",
            headers=_auth_headers(token),
            params=params,
        )
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
