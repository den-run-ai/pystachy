"""Independent nested-list oracles for the compact adjacency representation."""
from pair_rows import PairRows
from road_compact import distance
import pytest


@pytest.mark.parametrize("capacity", [0, 1, 31, 300])
def test_interleaved_rows_preserve_order_and_stable_edges(capacity: int):
    rows = PairRows(17, capacity)
    reference: list[list[tuple[int, int]]] = [[] for _ in range(17)]
    for i in range(300):
        row = (i * 13 + i // 5) % 17
        pair = (i - 151, i % 9 - 4)
        assert rows.append(row, pair[0], pair[1]) == i
        reference[row].append(pair)
    assert rows.rows() == 17
    assert rows.count() == 300
    assert rows.storage_words() == 34 + 900
    for row in range(17):
        assert rows.values(row) == reference[row]
    for edge in range(300):
        assert rows.pair(edge) == (edge - 151, edge % 9 - 4)


def test_aliases_and_materialized_rows():
    rows = PairRows(3, 9)
    alias = rows
    first = rows.append(1, 7, 11)
    exported = rows.values(1)
    second = alias.append(1, 7, 11)
    exported.append((99, 100))
    assert rows.values(0) == []
    assert rows.values(1) == [(7, 11), (7, 11)]
    assert rows.first_edge(1) == first
    assert rows.next_edge(first) == second
    assert rows.next_edge(second) == -1
    assert rows.storage_words() == 6 + 27


def test_zero_rows_and_invalid_access_do_not_mutate():
    empty = PairRows(0)
    assert empty.rows() == 0 and empty.count() == 0
    with pytest.raises(IndexError):
        empty.append(0, 1, 2)
    rows = PairRows(2)
    rows.append(0, 5, 6)
    for invalid in [-1, 2]:
        with pytest.raises(IndexError):
            rows.append(invalid, 7, 8)
        with pytest.raises(IndexError):
            rows.first_edge(invalid)
    for invalid in [-1, 1, 2]:
        with pytest.raises(IndexError):
            rows.pair(invalid)
        with pytest.raises(IndexError):
            rows.next_edge(invalid)
    assert rows.count() == 1
    assert rows.values(0) == [(5, 6)]
    assert rows.values(1) == []


def test_negative_sizes():
    with pytest.raises(ValueError):
        PairRows(-1)
    with pytest.raises(ValueError):
        PairRows(3, -1)


def test_routing_against_floyd_warshall():
    count = 9
    graph = PairRows(count + 1)
    infinity = 1000000
    expected = [[infinity] * (count + 1) for _ in range(count + 1)]
    for row in range(1, count + 1):
        expected[row][row] = 0
    for edge in range(67):
        left = (edge * 7 + edge // 3) % (count - 1) + 1
        right = (edge * 5 + 1) % (count - 1) + 1
        weight = edge % 13
        graph.append(left, right, weight)
        if weight < expected[left][right]:
            expected[left][right] = weight
    for middle in range(1, count + 1):
        for left in range(1, count + 1):
            for right in range(1, count + 1):
                expected[left][right] = min(expected[left][right], expected[left][middle] + expected[middle][right])
    for left in range(1, count + 1):
        for right in range(1, count + 1):
            want = -1 if expected[left][right] == infinity else expected[left][right]
            assert distance(graph, left, right) == want
    with pytest.raises(ValueError):
        distance(graph, 0, 1)
