# A stored generator expression made in a loop reads the loop's variable when it runs, from the
# function's cell, so every generator sees its last value (#2269; v0.14.0 rejected it).
def main() -> None:
    gs = []
    for i in range(3):
        gs.append(c * i for c in [1, 2])
    print([list(g) for g in gs])


main()
