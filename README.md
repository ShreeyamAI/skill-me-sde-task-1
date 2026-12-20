# Library Lending Service

Clean, layered Python domain model, in-memory persistence, and FastAPI HTTP API for a library lending service, featuring relevance-ranked book search and strict separation between domain rules and transport/storage layers.

## Module Layout

- `models.py`: Core domain dataclasses (`Book`, `Copy`, `Loan`).
- `store.py`: Dict-backed in-memory repositories (`BookRepository`, `CopyRepository`, `LoanRepository`) with `add`, `get`, and `list` operations keyed by entity ID (`isbn`, `copy_id`, `loan_id`), plus `DuplicateRecordError` validation.
- `library_service.py`: Business logic (`checkout`, `return_copy`, `get_loan`, `list_books`, `search_books`, `list_overdue`), repository `Protocol` interfaces, and domain exceptions (`NoCopyAvailableError`, `BookNotFoundError`, `LoanNotFoundError`, `LoanAlreadyReturnedError`).
- `seed.py`: Starter catalog (`SEED_CATALOG` with 24 varied books and physical copies) so search ranking and pagination work out of the box.
- `api.py`: FastAPI application (`create_app`, `app`) exposing REST endpoints and mapping domain exceptions to HTTP status codes (`404`, `409`, `400`).
- `demo.py`: End-to-end CLI walkthrough of the core domain service.
- `docs/`: Week 1 demo video (`docs/demo.mp4`) and screenshots, plus Week 2 API/search/test screenshots (`week2_screenshot_1_api.png`, `week2_screenshot_2_search_and_errors.png`, `week2_screenshot_3_pytest.png`).
- `tests/test_library_service.py`: Unit tests for repositories and `LibraryService`.
- `tests/test_api.py`: FastAPI `TestClient` API-level tests (separate from unit tests).
- `pyproject.toml`: Pytest configuration (`pythonpath`, `testpaths`).

## Setup & Running Tests

```bash
python3 -m venv .venv
.venv/bin/pip install fastapi httpx uvicorn pytest
.venv/bin/pytest -v
```

Run the live API server:

```bash
.venv/bin/uvicorn api:app --reload
```

## API Endpoints

| Method | Path | Description | Status Codes |
| --- | --- | --- | --- |
| `GET` | `/books?page=1&page_size=10` | Paginated book catalog | `200` |
| `GET` | `/books/search?q=<query>` | Top 10 books ranked by relevance (`+10` exact title, `+5` title substring, `+3` author substring) | `200` |
| `POST` | `/checkout` | Check out an available copy for 14 days | `201`, `400`, `404`, `409` |
| `POST` | `/return/{loan_id}` | Return an active loan | `200`, `404`, `409` |
| `GET` | `/loans/{loan_id}` | Fetch loan details by ID | `200`, `404` |

### Example Requests

List books (paginated):

```bash
curl "http://127.0.0.1:8000/books?page=1&page_size=10"
```

Search books (relevance-ranked, exact title matches first):

```bash
curl "http://127.0.0.1:8000/books/search?q=python"
```

Check out a book:

```bash
curl -X POST "http://127.0.0.1:8000/checkout" \
  -H "Content-Type: application/json" \
  -d '{"isbn": "978-0000000001", "borrower_name": "Alice"}'
```

Look up a loan or return a copy:

```bash
curl "http://127.0.0.1:8000/loans/<loan_id>"
curl -X POST "http://127.0.0.1:8000/return/<loan_id>"
```
