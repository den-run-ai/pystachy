counter = 0
def bump(k: int) -> None:
    global counter
    counter += k

for i in range(4):
    bump(i)
print(counter)
