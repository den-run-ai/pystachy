# A while test that binds a parameter passed None with := before it reads it (or that never
# gives it another value) compiles; one that reads it first is rejected
# (tests/errors/language/walrus_none_while_*.py).
def pop(xs: list[int]) -> int | None:
    return xs.pop() if xs else None


def drain(xs: list[int], p=None) -> None:
    while (p := pop(xs)) is not None:
        print("item", p)
    print("drain", p)


def bound_first(p=None) -> None:
    n = 0
    while (p := n + 1) and p < 3:
        n += 1
        print("body", p)
    print("bound first", p)


def condition_first(p=None) -> None:
    n = 0
    while (p if (p := n + 1) else 0) < 3:
        n += 1
    print("condition first", p)


def with_else(p=None) -> None:
    n = 0
    while (p := n + 1) < 3:
        n += 1
        print("body", p)
    else:
        print("else", p)
    print("with else", p)


def display(p=None) -> None:
    n = 0
    while ((p := n + 1), print(p), n < 2)[2]:
        n += 1
    print("display", p)


def cleared(p=None) -> None:
    n = 0
    while [(p := None), print(p), (p := n + 1)] and n < 2:
        n += 1
    print("cleared", p)


def both_arms(p=None) -> None:
    n = 0
    while [(p := None) if n % 2 else (p := None), print(p), (p := n + 1)] and n < 2:
        n += 1
    print("both arms", p)


def literal_skip(p=None) -> None:
    n = 0
    while [False and print(p), True or print(p), 0 if True else print(p), (p := n + 1)] and n < 2:
        n += 1
    print("literal skip", p)


def filter_first(p=None) -> None:
    n = 0
    while ([print(p) for i in range(1) if (p := None) is None], (p := n + 1)) and n < 2:
        n += 1
    print("filter first", p)


def dead_clause(p=None) -> None:
    n = 0
    while ([print(p) for i in range(1) if False], (p := n + 1)) and n < 2:
        n += 1
    print("dead clause", p)


def generator_filter(p=None) -> None:
    n = 0
    while (list(print(p) for i in range(1) if (p := None) is None), (p := n + 1)) and n < 2:
        n += 1
    print("generator filter", p)


def literal_values(p=None) -> None:
    # a literal's truth is its value's: 1e-999 is 0.0, as are -0.0, 0x0 and (0 or 0)
    n = 0
    while [print(p) if 1e-999 else 0, -0.0 and print(p), print(p) if 0x0 else (0 or 0) and print(p), (p := n + 1)] and n < 2:
        n += 1
    print("literal values", p)


def unused_generator(p=None) -> None:
    # a generator expression that nothing runs reads nothing
    n = 0
    while ((print(p) for i in range(1)), not (print(p) for i in range(1)), (p := n + 1)) and n < 2:
        n += 1
    print("unused generator", p)


def unused_items(p=None) -> None:
    # nor do the generator expressions that an unused list or dict holds
    n = 0
    while ([(print(p) for j in range(1)) for i in range(1)], {0: (print(p) for i in range(1))}, {i: (print(p) for j in range(1)) for i in range(1)}, (p := n + 1)) and n < 2:
        n += 1
    print("unused items", p)


def truth_only(p=None) -> None:
    # nor one that is only tested for truth: a filter, an operand that decides an and
    n = 0
    while ([i for i in range(1) if (print(p) for j in range(1))], len([(print(p) for j in range(1)) and (print(0) for j in range(1))]), (p := n + 1)) and n < 2:
        n += 1
    print("truth only", p)


def runs_once(p=None) -> None:
    # a test that a literal makes false runs once, so its read is of None
    while [print(p), (p := 1)] and False:
        pass
    print("runs once", p)


def leaves_once(p=None) -> None:
    # as it does where the body ends in a break and has no continue
    while [print(p), (p := 2)]:
        print("body", p)
        break
    print("leaves once", p)


def consume(x, y):
    return 0


def star_first(p=None) -> None:
    # a starred argument runs before a keyword argument written ahead of it
    n = 0
    while [consume(y=print(p), *((p := n + 1),)), n][0] == 0 and n < 2:
        n += 1
    print("star first", p)


def closure(p=None) -> None:
    n = 0
    while (p := n + 1) and (lambda: p)() < 3:
        n += 1
    print("closure", p)


def stays_none(p=None) -> None:
    n = 0
    while (print(p), (p := None), n < 2)[2]:
        n += 1
    print("stays None", p)


def narrowed(p=None) -> None:
    n = 0
    while (p := n + 1) < 3:
        n += 1
        if p is None:
            print("none")
        else:
            print("int", p + 1)
    print("narrowed", p)


def generator(p=None):
    n = 0
    while (p := n + 1) < 3:
        n += 1
        yield p
    print("generator", p)


def annotated(p: int | None = None) -> None:
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
    print("annotated", p)


def given(p=None) -> None:
    n = 0
    while [print(p), (p := n + 1)] and n < 2:
        n += 1
    print("given", p)


drain([1, 2, 3])
bound_first()
condition_first()
with_else()
display()
cleared()
both_arms()
literal_skip()
filter_first()
dead_clause()
generator_filter()
literal_values()
unused_generator()
unused_items()
truth_only()
runs_once()
leaves_once()
star_first()
closure()
stays_none()
narrowed()
print(list(generator()))
annotated()
given(7)
