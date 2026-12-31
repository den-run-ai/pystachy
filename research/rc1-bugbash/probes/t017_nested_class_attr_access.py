class Outer:
    class Inner:
        level = 2
    level = Inner.level + 1

print(Outer.level, Outer.Inner.level)
Outer.Inner.level = 7
print(Outer.Inner.level, Outer.level)
