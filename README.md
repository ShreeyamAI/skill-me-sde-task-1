# Library Lending Service

Clean, layered Python domain model and in-memory persistence for a library lending service, built without database or API dependencies so business rules stay easy to test and extend.

## Module Layout

- `models.py`: Core domain dataclasses (`Book`, `Copy`, `Loan`).
- `store.py`: Dict-backed in-memory repositories (`BookRepository`, `CopyRepository`, `LoanRepository`) with `add`, `get`, and `list` operations keyed by entity ID (`isbn`, `copy_id`, `loan_id`), plus `DuplicateRecordError` validation.
- `library_service.py`: Business logic (`LibraryService.checkout`, `LibraryService.return_copy`, and `LibraryService.list_overdue`), repository `Protocol` interfaces (`BookRepositoryProtocol`, `CopyRepositoryProtocol`, `LoanRepositoryProtocol`), and domain exceptions (`NoCopyAvailableError`, `BookNotFoundError`, `LoanNotFoundError`, `LoanAlreadyReturnedError`).
- `demo.py`: End-to-end CLI walkthrough demonstrating catalog setup, checkout, double-checkout rejection, overdue queries, returns, and duplicate-return guards.
- `docs/`: Demo video (`docs/demo.mp4`, 36s) and screenshots (`screenshot_1_architecture.png`, `screenshot_2_demo.png`, `screenshot_3_pytest.png`).
- `tests/test_library_service.py`: Unit tests covering repository operations and happy/error paths for checkout, return, and overdue workflows.
- `pyproject.toml`: Pytest configuration (`pythonpath`, `testpaths`).

## Running the Demo and Tests

Create a virtual environment (if not already present), install `pytest`, and run the demo and test suite:

```bash
python3 -m venv .venv
.venv/bin/pip install pytest
.venv/bin/python demo.py
.venv/bin/pytest -v
```
