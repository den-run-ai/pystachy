class Record(dict[str, int]):
    pass

class Special(list[int]):
    def __getitem__(self, i: int) -> int:
        return 99

def make_records(n: int):
    return [{"x": n} for _ in range(1)]

records = make_records(3)
records.append(Record({"x": 4}))

rows = [[1]]
rows.append(Special([2]))

plain = [[5]]
print(plain[0][:])
print(type(records[1]).__name__)
