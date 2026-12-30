# Documented deviation (#2161): a failed import's module runs its code again at the next import
# (docs/language/modules.md), and CPython's class statements then make new classes, so that an
# object made during the failed run is no instance of the rerun's class: CPython prints "retry" and
# "False 2". Pystachy compiles one class per class statement, and prints "True 2".
def attempt() -> None:
    try:
        import rerun_a
    except ValueError:
        print("retry")


attempt()
import rerun_a  # noqa: E402
import rerun_b  # noqa: E402

print(isinstance(rerun_b.keep[0], rerun_a.Base), len(rerun_b.keep))
