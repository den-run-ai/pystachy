# json.loads() values (closed recursive unions) order and add up as CPython's do: numbers by
# value, strs and lists as they order, and CPython's TypeError for a pair with no ordering
# (one function per part keeps each within the Lean union-read check's block bound)
import json


DATA = '[{"n": 1, "s": "b", "l": [1, 2]}, {"n": 3, "s": "a", "l": [1, 3]}, {"n": 2.5, "s": "c", "l": [0]}]'


def number_orders() -> None:
    data = json.loads(DATA)
    print(data[0]["n"] + data[1]["n"])
    print(data[0]["n"] < data[1]["n"], data[0]["n"] <= data[2]["n"], data[1]["n"] > data[2]["n"], data[1]["n"] >= data[1]["n"])


def number_bounds() -> None:
    data = json.loads(DATA)
    print(max(item["n"] for item in data), min(item["n"] for item in data))


def number_sums() -> None:
    data = json.loads(DATA)
    print(sum(item["n"] for item in data), sum(data[i]["n"] for i in range(2)))
    print(sum((data[i]["n"] for i in range(2)), 0.5))


def strs_and_lists() -> None:
    data = json.loads(DATA)
    print(data[0]["s"] < data[1]["s"], max(item["s"] for item in data))
    print(data[0]["l"] < data[1]["l"], data[2]["l"] < data[0]["l"], max(item["l"] for item in data))


def sorts() -> None:
    data = json.loads(DATA)
    print(sorted([item["n"] for item in data]), sorted([item["s"] for item in data]), sorted([item["l"] for item in data]))


def pair_orders() -> None:
    pairs = json.loads('[[1, "a"], ["a", 1], [null, 1], [1, null], [null, null], [{"k": 1}, {"k": 2}], [[1], 2], [[1, "x"], [1, 2]], [[1, [2]], [1, [3]]], [true, 2], [1.5, true], ["b", "ab"]]')
    for p in pairs:
        try:
            print(p[0] < p[1], p[0] >= p[1])
        except TypeError as e:
            print("TypeError", e)
    for p in pairs:
        try:
            print(p[0] <= p[1], p[0] > p[1])
        except TypeError as e:
            print("TypeError", e)


ROWS = '[[1, 2], [true, true], [1.5, 2], [1, "a"], [1.5, "a"], [null], [1, null], [1, [2]], [2, {"k": 1}], ["a"], []]'


def row_sums() -> None:
    for row in json.loads(ROWS):
        try:
            print(sum(row[i] for i in range(len(row))))
        except TypeError as e:
            print("TypeError", e)


def row_bounds() -> None:
    rows = json.loads(ROWS)
    for row in rows:
        try:
            print(max(row[i] for i in range(len(row))))
        except (TypeError, ValueError) as e:
            print(type(e).__name__, e)
    for row in rows:
        try:
            print(min(row[i] for i in range(len(row))))
        except (TypeError, ValueError) as e:
            print(type(e).__name__, e)


def row_sorts() -> None:
    for row in json.loads(ROWS):
        try:
            print(sorted([row[i] for i in range(len(row))]))
        except TypeError as e:
            print("TypeError", e)


number_orders()
number_bounds()
number_sums()
strs_and_lists()
sorts()
pair_orders()
row_sums()
row_bounds()
row_sorts()
