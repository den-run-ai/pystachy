class C:
    color = "red"

a = C()
b = C()
b.color = "blue"
C.color = "green"
print(a.color, b.color, C.color)
