"""Shared end-to-end consumer; every result field is checked on every iteration."""
import sys
from time import perf_counter_ns


def check(events, count: int) -> int:
    assert len(events) == count
    checksum = 0
    for i in range(count):
        event = events[i]
        assert event.id == i
        assert event.amount == 1000 + i % 1000
        assert event.detail.name == "event-" + str(i) + "-é"
        assert event.detail.tags == ["api", "paid" if i % 2 else "pending", "地域"]
        assert event.active == (i % 3 != 0)
        if i % 4 == 0:
            assert event.weight is None
        else:
            assert event.weight == float(i % 100) + 0.25
        checksum += event.id + event.amount + len(event.detail.name) + len(event.detail.tags)
    return checksum


def run(load):
    path = sys.argv[1]
    count = int(sys.argv[2])
    loops = int(sys.argv[3])
    with open(path, encoding="utf-8") as source:
        text = source.read()
    events = load(text)
    expected = check(events, count)
    elapsed = 0
    checksum = 0
    for _ in range(loops):
        start = perf_counter_ns()
        events = load(text)
        checksum = check(events, count)
        elapsed += perf_counter_ns() - start
        assert checksum == expected
    print("typed_json", count, loops, checksum)
    if len(sys.argv) > 4 and sys.argv[4] == "full":
        print(events)
    print("seconds", float(elapsed) / 1000000000.0, file=sys.stderr)
