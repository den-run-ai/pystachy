"""Append-only rows of integer pairs, stored in five flat integer arrays.

This explicit representation preserves row insertion order and stable edge IDs.
It does not expose list or tuple identity. Ordinary Python and native Pystachy
execute the same source; Pystachy's numeric arrays hold unboxed integer slots.
"""


class PairRows:
    def __init__(self, rows: int, capacity: int = 0) -> None:
        if rows < 0 or capacity < 0:
            raise ValueError("rows and capacity must be nonnegative")
        self._heads: list[int] = [-1] * rows
        self._tails: list[int] = [-1] * rows
        self._next: list[int] = [-1] * capacity
        self._left: list[int] = [0] * capacity
        self._right: list[int] = [0] * capacity
        self._length = 0

    def rows(self) -> int:
        return len(self._heads)

    def count(self) -> int:
        return self._length

    def storage_words(self) -> int:
        """Logical numeric slots; excludes list headers and spare native capacity."""
        return 2 * len(self._heads) + 3 * len(self._next)

    def _check_row(self, row: int) -> None:
        if row < 0 or row >= len(self._heads):
            raise IndexError("row index out of range")

    def _check_edge(self, edge: int) -> None:
        if edge < 0 or edge >= self._length:
            raise IndexError("edge index out of range")

    def append(self, row: int, left: int, right: int) -> int:
        """Append to a row and return its stable, zero-based edge ID."""
        self._check_row(row)
        edge = self._length
        if edge == len(self._next):
            self._next.append(-1)
            self._left.append(left)
            self._right.append(right)
        else:
            self._next[edge] = -1
            self._left[edge] = left
            self._right[edge] = right
        previous = self._tails[row]
        if previous == -1:
            self._heads[row] = edge
        else:
            self._next[previous] = edge
        self._tails[row] = edge
        self._length = edge + 1
        return edge

    def first_edge(self, row: int) -> int:
        """First edge ID, or -1 for an empty row."""
        self._check_row(row)
        return self._heads[row]

    def next_edge(self, edge: int) -> int:
        """Next edge in this row, or -1 at its end."""
        self._check_edge(edge)
        return self._next[edge]

    def pair(self, edge: int) -> tuple[int, int]:
        self._check_edge(edge)
        return self._left[edge], self._right[edge]

    def values(self, row: int) -> list[tuple[int, int]]:
        """Return an independent list; use edge IDs to avoid materializing it."""
        result: list[tuple[int, int]] = []
        edge = self.first_edge(row)
        while edge != -1:
            result.append(self.pair(edge))
            edge = self.next_edge(edge)
        return result
