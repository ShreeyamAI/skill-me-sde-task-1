"""Unit tests for the library lending service and in-memory repositories."""

from datetime import date, datetime, timedelta

import pytest

from library_service import (
    BookNotFoundError,
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from models import Book, Copy, Loan
from store import (
    BookRepository,
    CopyRepository,
    DuplicateRecordError,
    LoanRepository,
)

FIXED_TODAY = date(2026, 12, 13)


@pytest.fixture
def sample_book() -> Book:
    return Book(
        title="Designing Data-Intensive Applications",
        author="Martin Kleppmann",
        isbn="978-1449373320",
    )


@pytest.fixture
def repos() -> tuple[BookRepository, CopyRepository, LoanRepository]:
    return BookRepository(), CopyRepository(), LoanRepository()


@pytest.fixture
def service(
    repos: tuple[BookRepository, CopyRepository, LoanRepository],
) -> LibraryService:
    book_repo, copy_repo, loan_repo = repos
    return LibraryService(
        book_repo=book_repo,
        copy_repo=copy_repo,
        loan_repo=loan_repo,
        clock=lambda: FIXED_TODAY,
    )


class TestRepositories:
    def test_book_repository_add_get_list(self, sample_book: Book) -> None:
        repo = BookRepository()
        repo.add(sample_book)

        assert repo.get(sample_book.isbn) == sample_book
        assert repo.get("unknown-isbn") is None
        assert repo.list() == [sample_book]

    def test_duplicate_record_raises_error(self, sample_book: Book) -> None:
        repo = BookRepository()
        repo.add(sample_book)

        with pytest.raises(DuplicateRecordError):
            repo.add(sample_book)

    def test_empty_id_raises_value_error(self) -> None:
        repo = BookRepository()

        with pytest.raises(ValueError, match="must not be empty"):
            repo.add(Book(title="Untitled", author="Anon", isbn="   "))

    def test_loan_repository_add_get_list(self, sample_book: Book) -> None:
        repo = LoanRepository()
        copy = Copy(copy_id="c1", book=sample_book)
        loan = Loan(
            loan_id="l1",
            copy=copy,
            borrower_name="Alice",
            due_date=FIXED_TODAY + timedelta(days=14),
        )
        repo.add(loan)

        assert repo.get("l1") == loan
        assert repo.get("missing") is None
        assert repo.list() == [loan]

    def test_copy_repository_add_get_list_and_filter_by_isbn(
        self, sample_book: Book
    ) -> None:
        repo = CopyRepository()
        other_book = Book(title="Clean Code", author="Robert Martin", isbn="978-0132350884")
        c1 = repo.add(Copy(copy_id="c1", book=sample_book))
        c2 = repo.add(Copy(copy_id="c2", book=other_book, is_available=False))

        assert repo.get("c1") is c1
        assert repo.get("missing") is None
        assert repo.list() == [c1, c2]
        assert repo.list_by_isbn(sample_book.isbn) == [c1]
        assert repo.find_available_by_isbn(other_book.isbn) is None


class TestLibraryServiceCheckout:
    def test_successful_checkout(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, loan_repo = repos
        book_repo.add(sample_book)
        copy = Copy(copy_id="copy-1", book=sample_book)
        copy_repo.add(copy)

        loan = service.checkout(sample_book.isbn, "  Alice Smith  ")

        assert loan.copy is copy
        assert copy.is_available is False
        assert loan.borrower_name == "Alice Smith"
        assert loan.due_date == FIXED_TODAY + timedelta(days=14)
        assert loan.returned is False
        assert loan_repo.get(loan.loan_id) is loan

    def test_checkout_selects_next_available_copy(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy_1 = copy_repo.add(Copy(copy_id="copy-1", book=sample_book))
        copy_2 = copy_repo.add(Copy(copy_id="copy-2", book=sample_book))

        first_loan = service.checkout(sample_book.isbn, "Alice")
        second_loan = service.checkout(sample_book.isbn, "Bob")

        assert first_loan.copy is copy_1
        assert second_loan.copy is copy_2
        assert copy_1.is_available is False
        assert copy_2.is_available is False

    def test_checkout_last_available_copy_then_attempting_another_raises(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        last_copy = copy_repo.add(Copy(copy_id="copy-1", book=sample_book))

        loan = service.checkout(sample_book.isbn, "Alice")
        assert loan.copy is last_copy
        assert last_copy.is_available is False

        with pytest.raises(NoCopyAvailableError):
            service.checkout(sample_book.isbn, "Bob")

    def test_checkout_with_no_copies_available_raises(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy_repo.add(Copy(copy_id="copy-1", book=sample_book, is_available=False))

        with pytest.raises(NoCopyAvailableError):
            service.checkout(sample_book.isbn, "Alice")

    def test_checkout_book_with_zero_copies_raises(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, _, _ = repos
        book_repo.add(sample_book)

        with pytest.raises(NoCopyAvailableError):
            service.checkout(sample_book.isbn, "Alice")

    def test_checkout_unknown_isbn_raises(self, service: LibraryService) -> None:
        with pytest.raises(BookNotFoundError):
            service.checkout("000-0000000000", "Alice")

    def test_checkout_blank_borrower_raises_without_mutating_copy(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy = copy_repo.add(Copy(copy_id="copy-1", book=sample_book))

        with pytest.raises(ValueError, match="borrower_name"):
            service.checkout(sample_book.isbn, "   ")

        assert copy.is_available is True


class TestLibraryServiceReturn:
    def test_successful_return_makes_copy_available_again(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy = copy_repo.add(Copy(copy_id="copy-1", book=sample_book))

        loan = service.checkout(sample_book.isbn, "Alice")
        returned_loan = service.return_copy(loan.loan_id)

        assert returned_loan is loan
        assert loan.returned is True
        assert copy.is_available is True

        # Copy can be checked out again after being returned.
        next_loan = service.checkout(sample_book.isbn, "Bob")
        assert next_loan.copy is copy
        assert copy.is_available is False

    def test_return_unknown_loan_raises(self, service: LibraryService) -> None:
        with pytest.raises(LoanNotFoundError):
            service.return_copy("non-existent-loan-id")

    def test_return_already_returned_loan_raises(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy_repo.add(Copy(copy_id="copy-1", book=sample_book))

        loan = service.checkout(sample_book.isbn, "Alice")
        service.return_copy(loan.loan_id)

        with pytest.raises(LoanAlreadyReturnedError):
            service.return_copy(loan.loan_id)


class TestLibraryServiceOverdue:
    def test_list_overdue_with_fixed_fake_today(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, loan_repo = repos
        book_repo.add(sample_book)
        for idx in range(1, 5):
            copy_repo.add(Copy(copy_id=f"c{idx}", book=sample_book))

        # Check out on different days using a mutable fake clock.
        current_day = date(2026, 12, 1)
        svc = LibraryService(
            book_repo=book_repo,
            copy_repo=copy_repo,
            loan_repo=loan_repo,
            clock=lambda: current_day,
        )

        # Due 2026-12-15 (past due on fake_today = 2026-12-20)
        overdue_active_loan = svc.checkout(sample_book.isbn, "Alice")

        # Also due 2026-12-15, returned before fake_today
        overdue_returned_loan = svc.checkout(sample_book.isbn, "Bob")
        svc.return_copy(overdue_returned_loan.loan_id)

        # Due 2026-12-20 (exactly due on fake_today, not yet overdue)
        current_day = date(2026, 12, 6)
        due_today_loan = svc.checkout(sample_book.isbn, "Charlie")
        assert due_today_loan.due_date == date(2026, 12, 20)

        # Due 2026-12-24 (in the future relative to fake_today)
        current_day = date(2026, 12, 10)
        future_loan = svc.checkout(sample_book.isbn, "Dana")
        assert future_loan.due_date == date(2026, 12, 24)

        fake_today = date(2026, 12, 20)
        overdue = svc.list_overdue(fake_today)

        assert overdue == [overdue_active_loan]

    def test_list_overdue_returns_empty_when_none_overdue(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy_repo.add(Copy(copy_id="c1", book=sample_book))

        service.checkout(sample_book.isbn, "Alice")  # due FIXED_TODAY + 14 days

        assert service.list_overdue(FIXED_TODAY + timedelta(days=14)) == []

    def test_list_overdue_rejects_invalid_date_type(
        self, service: LibraryService
    ) -> None:
        with pytest.raises(TypeError, match="datetime.date"):
            service.list_overdue("2026-12-20")  # type: ignore[arg-type]

        with pytest.raises(TypeError, match="datetime.date"):
            service.list_overdue(datetime(2026, 12, 20, 12, 0))


class TestLibraryServiceSearchAndLookup:
    def test_get_loan_and_list_books(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
        sample_book: Book,
    ) -> None:
        book_repo, copy_repo, _ = repos
        book_repo.add(sample_book)
        copy_repo.add(Copy(copy_id="c1", book=sample_book))

        assert service.list_books() == [sample_book]

        loan = service.checkout(sample_book.isbn, "Alice")
        assert service.get_loan(loan.loan_id) is loan

        with pytest.raises(LoanNotFoundError):
            service.get_loan("missing-loan")

    def test_search_books_ranks_exact_title_then_partial_title_then_author(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
    ) -> None:
        book_repo, _, _ = repos
        author_match = book_repo.add(
            Book(title="Systems Handbook", author="Python Collective", isbn="isbn-1")
        )
        partial_title = book_repo.add(
            Book(title="Fluent Python", author="Luciano Ramalho", isbn="isbn-2")
        )
        exact_title = book_repo.add(
            Book(title="Python", author="Guido van Rossum", isbn="isbn-3")
        )
        partial_title_and_author = book_repo.add(
            Book(title="Python Tricks", author="Pythonista", isbn="isbn-4")
        )
        unrelated = book_repo.add(
            Book(title="Clean Code", author="Robert Martin", isbn="isbn-5")
        )

        results = service.search_books("python")

        assert results == [
            exact_title,              # +10 exact title
            partial_title_and_author, # +5 title +3 author = 8
            partial_title,            # +5 title
            author_match,             # +3 author
        ]
        assert unrelated not in results

    def test_search_books_caps_at_top_10_and_handles_empty_or_bad_limit(
        self,
        repos: tuple[BookRepository, CopyRepository, LoanRepository],
        service: LibraryService,
    ) -> None:
        book_repo, _, _ = repos
        for i in range(15):
            book_repo.add(Book(title=f"Python Book {i}", author="Author", isbn=f"isbn-{i}"))

        results = service.search_books("  PYTHON  ")
        assert len(results) == 10
        assert service.search_books("   ") == []

        with pytest.raises(ValueError, match="limit"):
            service.search_books("python", limit=0)
