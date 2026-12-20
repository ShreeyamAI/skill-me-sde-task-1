"""FastAPI HTTP layer over LibraryService with domain exception mapping."""

from datetime import date
from typing import Optional

from fastapi import FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from library_service import (
    BookNotFoundError,
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from models import Book, Loan
from seed import seed_library
from store import BookRepository, CopyRepository, LoanRepository


class CheckoutRequest(BaseModel):
    """Payload for checking out a copy of a book."""

    isbn: str = Field(..., min_length=1)
    borrower_name: str = Field(..., min_length=1)


class BookResponse(BaseModel):
    """Serialized representation of a Book."""

    title: str
    author: str
    isbn: str

    @classmethod
    def from_model(cls, book: Book) -> "BookResponse":
        return cls(title=book.title, author=book.author, isbn=book.isbn)


class BookListResponse(BaseModel):
    """Paginated response for GET /books."""

    items: list[BookResponse]
    page: int
    page_size: int
    total: int


class LoanResponse(BaseModel):
    """Serialized representation of a Loan."""

    loan_id: str
    copy_id: str
    isbn: str
    title: str
    author: str
    borrower_name: str
    due_date: date
    returned: bool

    @classmethod
    def from_model(cls, loan: Loan) -> "LoanResponse":
        return cls(
            loan_id=loan.loan_id,
            copy_id=loan.copy.copy_id,
            isbn=loan.copy.book.isbn,
            title=loan.copy.book.title,
            author=loan.copy.book.author,
            borrower_name=loan.borrower_name,
            due_date=loan.due_date,
            returned=loan.returned,
        )


def _create_default_service() -> LibraryService:
    book_repo = BookRepository()
    copy_repo = CopyRepository()
    loan_repo = LoanRepository()
    seed_library(book_repo, copy_repo)
    return LibraryService(book_repo=book_repo, copy_repo=copy_repo, loan_repo=loan_repo)


def _register_exception_handlers(app: FastAPI) -> None:
    """Map domain exceptions from LibraryService to HTTP status codes."""

    @app.exception_handler(BookNotFoundError)
    async def handle_book_not_found(_: Request, exc: BookNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(NoCopyAvailableError)
    async def handle_no_copy_available(
        _: Request, exc: NoCopyAvailableError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(LoanNotFoundError)
    async def handle_loan_not_found(_: Request, exc: LoanNotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @app.exception_handler(LoanAlreadyReturnedError)
    async def handle_loan_already_returned(
        _: Request, exc: LoanAlreadyReturnedError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @app.exception_handler(ValueError)
    async def handle_value_error(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_400_BAD_REQUEST,
            content={"detail": str(exc)},
        )


def create_app(service: Optional[LibraryService] = None) -> FastAPI:
    """Build and configure the FastAPI application around a LibraryService."""
    library_service = service if service is not None else _create_default_service()
    app = FastAPI(title="Library Lending Service API", version="2.0.0")
    _register_exception_handlers(app)

    @app.post("/checkout", response_model=LoanResponse, status_code=status.HTTP_201_CREATED)
    def checkout_book(payload: CheckoutRequest) -> LoanResponse:
        loan = library_service.checkout(payload.isbn, payload.borrower_name)
        return LoanResponse.from_model(loan)

    @app.post("/return/{loan_id}", response_model=LoanResponse)
    def return_book(loan_id: str) -> LoanResponse:
        loan = library_service.return_copy(loan_id)
        return LoanResponse.from_model(loan)

    @app.get("/books/search", response_model=list[BookResponse])
    def search_books(
        q: str = Query(..., description="Case-insensitive title/author query"),
    ) -> list[BookResponse]:
        books = library_service.search_books(q)
        return [BookResponse.from_model(book) for book in books]

    @app.get("/books", response_model=BookListResponse)
    def list_books(
        page: int = Query(1, ge=1, description="1-based page number"),
        page_size: int = Query(10, ge=1, le=100, description="Items per page"),
    ) -> BookListResponse:
        all_books = library_service.list_books()
        start = (page - 1) * page_size
        end = start + page_size
        page_items = [BookResponse.from_model(book) for book in all_books[start:end]]
        return BookListResponse(
            items=page_items,
            page=page,
            page_size=page_size,
            total=len(all_books),
        )

    @app.get("/loans/{loan_id}", response_model=LoanResponse)
    def get_loan(loan_id: str) -> LoanResponse:
        loan = library_service.get_loan(loan_id)
        return LoanResponse.from_model(loan)

    return app


app = create_app()
