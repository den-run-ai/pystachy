class Bag(dict[str, int]):
    pass


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag())

configs = [{"k": 1}, {}]
for c in configs:
    c |= {"debug": 0}
first = configs[0]
first |= {"x": 9}
print(configs, first is configs[0])
