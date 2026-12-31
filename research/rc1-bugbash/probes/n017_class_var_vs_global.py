x = "global"
class C:
    x = "class"
    def m(self) -> str:
        return x

print(C().m(), C.x)
