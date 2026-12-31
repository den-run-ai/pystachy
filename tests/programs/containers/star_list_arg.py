# A list unpacked into a function's annotated parameters: its items fill them, as the run time
# finds them (it was a compile-time rejection before)
def three(a: int, b: int, c: int) -> int:
    return a + b + c


xs = [1, 2, 3]
print(three(*xs))
