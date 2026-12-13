"""End-to-end walkthrough of the in-memory library lending service."""

from datetime import date, timedelta

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    NoCopyAvailableError,
)
from models import Book, Copy
from store import BookRepository, CopyRepository, LoanRepository


def main() -> None:
    today = date(2026, 12, 1)

    book_repo = BookRepository()
    copy_repo = CopyRepository()
    loan_repo = LoanRepository()
    service = LibraryService(
        book_repo=book_repo,
        copy_repo=copy_repo,
        loan_repo=loan_repo,
        clock=lambda: today,
    )

    book = book_repo.add(
        Book(
            title="Designing Data-Intensive Applications",
            author="Martin Kleppmann",
            isbn="978-1449373320",
        )
    )
    copy = copy_repo.add(Copy(copy_id="copy-001", book=book))
    print(f"[Catalog] Added '{book.title}' ({book.isbn}) with {copy.copy_id}")

    loan = service.checkout(book.isbn, "Alice")
    print(
        f"[Checkout] {loan.borrower_name} borrowed {loan.copy.copy_id} "
        f"(due {loan.due_date}, available={copy.is_available})"
    )

    try:
        service.checkout(book.isbn, "Bob")
    except NoCopyAvailableError as exc:
        print(f"[Guard] Second checkout blocked -> NoCopyAvailableError: {exc}")

    check_date = loan.due_date + timedelta(days=3)
    overdue = service.list_overdue(check_date)
    print(f"[Overdue on {check_date}] {len(overdue)} overdue loan(s): {[l.borrower_name for l in overdue]}")

    service.return_copy(loan.loan_id)
    print(f"[Return] Loan returned={loan.returned}, copy available={copy.is_available}")

    try:
        service.return_copy(loan.loan_id)
    except LoanAlreadyReturnedError as exc:
        print(f"[Guard] Duplicate return blocked -> LoanAlreadyReturnedError: {exc}")


if __name__ == "__main__":
    main()
