# Only the imported module opts in to dynamic Any. Compare a boxed miss
# with an inferred one and check which occurrence a successful remove deletes.
import dumpsvalues

xs: list[str | tuple[str, str]] = ["a", ("a", "b"), "a"]
missing: object = dumpsvalues.scalar("none")
plain = None
print(missing in xs, plain in xs, xs.count(missing), xs.count(plain))
try:
    xs.remove(missing)
except ValueError:
    print("miss", xs)
first: object = "a"
print(xs.index(first), xs.count(first))
xs.remove(first)
print(xs)
