"""Business logic for the library lending service."""

from datetime import date, timedelta
from typing import Callable
import uuid

from models import Loan
from store import BookRepository, CopyRepository, LoanRepository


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
        book_repo: BookRepository,
        copy_repo: CopyRepository,
        loan_repo: LoanRepository,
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
        loan = self._loans.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan '{loan_id}' not found")

        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan '{loan_id}' has already been returned")

        loan.returned = True
        loan.copy.is_available = True
        return loan
