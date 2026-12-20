"""API-level tests using FastAPI TestClient, separate from Week 1 unit tests."""

import pytest
from fastapi.testclient import TestClient

from api import create_app
from seed import SEED_CATALOG


@pytest.fixture
def client() -> TestClient:
    """Provide a fresh seeded FastAPI TestClient per test."""
    return TestClient(create_app())


class TestBooksEndpoints:
    def test_list_books_returns_seeded_catalog_with_pagination(
        self, client: TestClient
    ) -> None:
        assert len(SEED_CATALOG) >= 20

        page_1 = client.get("/books?page=1&page_size=10")
        assert page_1.status_code == 200
        body_1 = page_1.json()
        assert body_1["total"] == len(SEED_CATALOG)
        assert body_1["page"] == 1
        assert body_1["page_size"] == 10
        assert len(body_1["items"]) == 10
        assert body_1["items"][0]["isbn"] == SEED_CATALOG[0][2]

        page_2 = client.get("/books?page=2&page_size=10")
        assert page_2.status_code == 200
        body_2 = page_2.json()
        assert len(body_2["items"]) == 10
        assert body_2["items"][0]["isbn"] == SEED_CATALOG[10][2]

        page_3 = client.get("/books?page=3&page_size=10")
        assert page_3.status_code == 200
        body_3 = page_3.json()
        assert len(body_3["items"]) == len(SEED_CATALOG) - 20
        assert body_3["items"][0]["isbn"] == SEED_CATALOG[20][2]

        page_4 = client.get("/books?page=4&page_size=10")
        assert page_4.status_code == 200
        assert page_4.json()["items"] == []

    def test_search_books_ranks_exact_title_before_partial_and_author(
        self, client: TestClient
    ) -> None:
        resp = client.get("/books/search?q=python")
        assert resp.status_code == 200
        results = resp.json()

        titles = [item["title"] for item in results]
        assert len(results) >= 7
        assert titles[0] == "Python"
        # Author-only match ("Automate the Boring Stuff" by "Python Press Collective")
        # must appear after title matches ("Fluent Python", "Learning Python", etc.).
        assert "Automate the Boring Stuff" in titles
        assert titles.index("Fluent Python") < titles.index("Automate the Boring Stuff")
        assert titles.index("Learning Python") < titles.index("Automate the Boring Stuff")

    def test_search_books_common_word_orders_exact_first_and_caps_at_10(
        self, client: TestClient
    ) -> None:
        resp = client.get("/books/search?q=design")
        assert resp.status_code == 200
        results = resp.json()

        assert len(results) <= 10
        assert len(results) >= 5
        assert results[0]["title"] == "Design"
        assert all(
            "design" in item["title"].lower() or "design" in item["author"].lower()
            for item in results
        )


class TestCheckoutAndLoanEndpoints:
    def test_checkout_and_get_loan_and_return_lifecycle(
        self, client: TestClient
    ) -> None:
        isbn = "978-0000000001"  # "Python" (1 seeded copy)

        checkout_resp = client.post(
            "/checkout",
            json={"isbn": isbn, "borrower_name": "Alice"},
        )
        assert checkout_resp.status_code == 201
        loan = checkout_resp.json()
        assert loan["isbn"] == isbn
        assert loan["borrower_name"] == "Alice"
        assert loan["returned"] is False
        loan_id = loan["loan_id"]

        get_resp = client.get(f"/loans/{loan_id}")
        assert get_resp.status_code == 200
        assert get_resp.json() == loan

        return_resp = client.post(f"/return/{loan_id}")
        assert return_resp.status_code == 200
        assert return_resp.json()["returned"] is True

        # Second return on same loan returns 409 Conflict
        repeat_return = client.post(f"/return/{loan_id}")
        assert repeat_return.status_code == 409
        assert "already been returned" in repeat_return.json()["detail"]

    def test_checkout_with_no_available_copies_returns_409(
        self, client: TestClient
    ) -> None:
        isbn = "978-0132350884"  # "Clean Code" (1 seeded copy)

        first = client.post("/checkout", json={"isbn": isbn, "borrower_name": "Alice"})
        assert first.status_code == 201

        second = client.post("/checkout", json={"isbn": isbn, "borrower_name": "Bob"})
        assert second.status_code == 409
        assert "No available copy" in second.json()["detail"]

    def test_checkout_unknown_isbn_returns_404(self, client: TestClient) -> None:
        resp = client.post(
            "/checkout",
            json={"isbn": "000-0000000000", "borrower_name": "Alice"},
        )
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    def test_checkout_blank_borrower_returns_400(self, client: TestClient) -> None:
        resp = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "   "},
        )
        assert resp.status_code == 400
        assert "borrower_name" in resp.json()["detail"]

    def test_get_unknown_loan_returns_404(self, client: TestClient) -> None:
        resp = client.get("/loans/non-existent-loan-id")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()

    def test_return_unknown_loan_returns_404(self, client: TestClient) -> None:
        resp = client.post("/return/non-existent-loan-id")
        assert resp.status_code == 404
        assert "not found" in resp.json()["detail"].lower()
