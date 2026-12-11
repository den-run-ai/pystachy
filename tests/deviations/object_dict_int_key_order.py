# An object looked up among a dict's native int keys (#2060) is compared with the keys of its hash
# in the order they were added. CPython compares them in its table's slot order, and a key added
# after a deletion takes the deleted key's slot: here CPython compares T with the last key first
# and finds "d", where this compares it with 2**61 first and finds "b".


class T:
    def __eq__(self, o: object) -> bool:
        print("eq", o)
        return True

    def __hash__(self) -> int:
        return 1


d: dict[int, str] = {1: "a", 2305843009213693952: "b", 4611686018427387903: "c"}
del d[1]
d[6917529027641081854] = "d"
q: object = T()
print(q in d)
print(d[q])
