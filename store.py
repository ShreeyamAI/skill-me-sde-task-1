"""In-memory repository implementations backed by plain Python dicts."""

from typing import Generic, Optional, TypeVar

from models import Book, Copy, Loan

T = TypeVar("T")


class DuplicateRecordError(ValueError):
    """Raised when adding an item whose ID already exists in the repository."""


class InMemoryRepository(Generic[T]):
    """Generic dict-backed in-memory repository keyed by entity ID."""

    def __init__(self) -> None:
        self._items: dict[str, T] = {}

    def _get_id(self, item: T) -> str:
        """Return the unique string identifier for an entity."""
        raise NotImplementedError

    def add(self, item: T) -> T:
        """Store a new entity, raising DuplicateRecordError if its ID exists."""
        item_id = self._get_id(item)
        if not item_id or not item_id.strip():
            raise ValueError("Entity ID must not be empty")
        if item_id in self._items:
            raise DuplicateRecordError(f"Record with id '{item_id}' already exists")
        self._items[item_id] = item
        return item

    def get(self, item_id: str) -> Optional[T]:
        """Return the entity with the given ID, or None if not found."""
        return self._items.get(item_id)

    def list(self) -> list[T]:
        """Return all stored entities in insertion order."""
        return list(self._items.values())


class BookRepository(InMemoryRepository[Book]):
    """In-memory repository for Book entities keyed by ISBN."""

    def _get_id(self, item: Book) -> str:
        return item.isbn


class CopyRepository(InMemoryRepository[Copy]):
    """In-memory repository for Copy entities keyed by copy_id."""

    def _get_id(self, item: Copy) -> str:
        return item.copy_id

    def list_by_isbn(self, isbn: str) -> list[Copy]:
        """Return all copies matching the given book ISBN."""
        return [copy for copy in self._items.values() if copy.book.isbn == isbn]

    def find_available_by_isbn(self, isbn: str) -> Optional[Copy]:
        """Return the first available copy for the given ISBN, or None."""
        for copy in self._items.values():
            if copy.book.isbn == isbn and copy.is_available:
                return copy
        return None


class LoanRepository(InMemoryRepository[Loan]):
    """In-memory repository for Loan entities keyed by loan_id."""

    def _get_id(self, item: Loan) -> str:
        return item.loan_id
