class C:
    def m(self) -> int:
        return 1
a = C()
b = C()
print(a.m == a.m, a.m == b.m, a.m is a.m, C.m == C.m, a.m() + b.m())
ms = [a.m, b.m]
print(a.m in ms, ms.index(b.m), ms.count(a.m))
