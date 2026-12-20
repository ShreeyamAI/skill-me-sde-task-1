"""Seed catalog with 24 varied books and physical copies for the in-memory store."""

from models import Book, Copy
from store import BookRepository, CopyRepository

SEED_CATALOG: tuple[tuple[str, str, str], ...] = (
    # Overlapping "Python" titles and author match to exercise relevance ranking
    ("Python", "Guido van Rossum", "978-0000000001"),
    ("Fluent Python", "Luciano Ramalho", "978-1492056355"),
    ("Learning Python", "Mark Lutz", "978-1449355739"),
    ("Effective Python", "Brett Slatkin", "978-0134853987"),
    ("Python Cookbook", "David Beazley", "978-1449340377"),
    ("Python Tricks", "Dan Bader", "978-1775093305"),
    ("Data Structures and Algorithms in Python", "Michael Goodrich", "978-1118290279"),
    ("Automate the Boring Stuff", "Python Press Collective", "978-1593279929"),
    # Overlapping "Clean" and "Martin" entries
    ("Clean Code", "Robert C. Martin", "978-0132350884"),
    ("Clean Architecture", "Robert C. Martin", "978-0134494166"),
    ("The Clean Coder", "Robert C. Martin", "978-0137081073"),
    ("Designing Data-Intensive Applications", "Martin Kleppmann", "978-1449373320"),
    ("Refactoring", "Martin Fowler", "978-0134757599"),
    ("Patterns of Enterprise Application Architecture", "Martin Fowler", "978-0321127426"),
    # Overlapping "Design", "Data", "Systems", and "Algorithms" entries (> 10 matches test)
    ("Design", "Don Norman", "978-0000000015"),
    ("Design Patterns", "Erich Gamma", "978-0201633610"),
    ("System Design Interview", "Alex Xu", "978-1736049112"),
    ("Domain-Driven Design", "Eric Evans", "978-0321125217"),
    ("Designing Distributed Systems", "Brendan Burns", "978-1491983645"),
    ("The Design of Everyday Things", "Don Norman", "978-0465050659"),
    ("Algorithms", "Robert Sedgewick", "978-0321573513"),
    ("Introduction to Algorithms", "Thomas H. Cormen", "978-0262046305"),
    ("Grokking Algorithms", "Aditya Bhargava", "978-1617292231"),
    ("Operating Systems: Three Easy Pieces", "Remzi Arpaci-Dusseau", "978-1985086593"),
)


def seed_library(
    book_repo: BookRepository,
    copy_repo: CopyRepository,
    copies_per_book: int = 1,
) -> None:
    """Populate `book_repo` and `copy_repo` with the starter catalog."""
    for idx, (title, author, isbn) in enumerate(SEED_CATALOG, start=1):
        book = book_repo.add(Book(title=title, author=author, isbn=isbn))
        for copy_num in range(1, copies_per_book + 1):
            copy_id = f"copy-{idx:03d}-{copy_num}"
            copy_repo.add(Copy(copy_id=copy_id, book=book))
