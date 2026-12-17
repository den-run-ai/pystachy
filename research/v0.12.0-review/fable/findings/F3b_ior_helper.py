class Bag(dict[str, int]):
    pass


def merge(target: dict[str, int], extra: dict[str, int]) -> None:
    target |= extra


bags: list[dict[str, int]] = [{"a": 1}]
bags.append(Bag())
configs = [{"k": 1}, {}]
for c in configs:
    merge(c, {"m": 2})
table = {"x": {"k": 1}}
for name in table:
    t = table[name]
    t |= {"n": 3}
print(configs, table)
