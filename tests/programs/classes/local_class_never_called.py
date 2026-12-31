# A class statement inside a function that no code calls never runs: its class is never made
def f() -> None:
    class G:
        pass


print(f.__name__)
