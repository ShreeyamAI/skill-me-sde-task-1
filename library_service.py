"""Business logic for the library lending service."""

from datetime import date, datetime, timedelta
from typing import Callable, Optional, Protocol
import uuid

from models import Book, Copy, Loan


class BookRepositoryProtocol(Protocol):
    """Repository interface required by LibraryService for catalog lookups."""

    def get(self, item_id: str) -> Optional[Book]: ...

    def list(self) -> list[Book]: ...


class CopyRepositoryProtocol(Protocol):
    """Repository interface required by LibraryService for copy availability."""

    def find_available_by_isbn(self, isbn: str) -> Optional[Copy]: ...


class LoanRepositoryProtocol(Protocol):
    """Repository interface required by LibraryService for loan persistence."""

    def add(self, item: Loan) -> Loan: ...

    def get(self, item_id: str) -> Optional[Loan]: ...

    def list(self) -> list[Loan]: ...


class LibraryError(Exception):
    """Base exception for library service domain errors."""


class NoCopyAvailableError(LibraryError):
    """Raised when no copy of a requested book is available for checkout."""


class BookNotFoundError(NoCopyAvailableError):
    """Raised when a requested ISBN does not exist in the catalog."""


class LoanNotFoundError(LibraryError):
    """Raised when a loan ID cannot be found."""


class LoanAlreadyReturnedError(LibraryError):
    """Raised when attempting to return a loan that has already been returned."""


class LibraryService:
    """Coordinates book lending and return workflows across repositories."""

    LOAN_PERIOD_DAYS = 14

    def __init__(
        self,
        book_repo: BookRepositoryProtocol,
        copy_repo: CopyRepositoryProtocol,
        loan_repo: LoanRepositoryProtocol,
        clock: Callable[[], date] = date.today,
    ) -> None:
        self._books = book_repo
        self._copies = copy_repo
        self._loans = loan_repo
        self._clock = clock

    def checkout(self, isbn: str, borrower_name: str) -> Loan:
        """Check out an available copy of the given ISBN to a borrower."""
        normalized_borrower = borrower_name.strip()
        if not normalized_borrower:
            raise ValueError("borrower_name must not be empty")

        if self._books.get(isbn) is None:
            raise BookNotFoundError(f"Book with ISBN '{isbn}' not found")

        copy = self._copies.find_available_by_isbn(isbn)
        if copy is None:
            raise NoCopyAvailableError(f"No available copy for ISBN '{isbn}'")

        copy.is_available = False
        loan = Loan(
            loan_id=str(uuid.uuid4()),
            copy=copy,
            borrower_name=normalized_borrower,
            due_date=self._clock() + timedelta(days=self.LOAN_PERIOD_DAYS),
            returned=False,
        )
        return self._loans.add(loan)

    def return_copy(self, loan_id: str) -> Loan:
        """Mark an active loan as returned and make its copy available again."""
        loan = self.get_loan(loan_id)

        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan '{loan_id}' has already been returned")

        loan.returned = True
        loan.copy.is_available = True
        return loan

    def get_loan(self, loan_id: str) -> Loan:
        """Return a loan by ID, raising LoanNotFoundError if it does not exist."""
        loan = self._loans.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan '{loan_id}' not found")
        return loan

    def list_books(self) -> list[Book]:
        """Return all books currently in the catalog."""
        return self._books.list()

    @staticmethod
    def _score_book(book: Book, normalized_query: str) -> int:
        """Score a book against a case-folded non-empty search query."""
        score = 0
        title = book.title.casefold()
        author = book.author.casefold()
        if title == normalized_query:
            score += 10
        elif normalized_query in title:
            score += 5
        if normalized_query in author:
            score += 3
        return score

    def search_books(self, query: str, limit: int = 10) -> list[Book]:
        """Return up to `limit` books matching `query`, sorted by relevance descending."""
        if limit < 1:
            raise ValueError("limit must be at least 1")

        normalized = query.strip().casefold()
        if not normalized:
            return []

        scored: list[tuple[int, Book]] = []
        for book in self._books.list():
            score = self._score_book(book, normalized)
            if score > 0:
                scored.append((score, book))

        ranked = sorted(scored, key=lambda entry: entry[0], reverse=True)
        return [book for _, book in ranked[:limit]]

    def list_overdue(self, today: Optional[date] = None) -> list[Loan]:
        """Return all unreturned loans whose due_date is strictly before today."""
        if today is not None and (not isinstance(today, date) or isinstance(today, datetime)):
            raise TypeError("today must be a datetime.date instance")

        reference_date = today if today is not None else self._clock()
        return [
            loan
            for loan in self._loans.list()
            if not loan.returned and loan.due_date < reference_date
        ]
