# A list of int | str items sorts by its items' members: CPython raises TypeError where a str and
# an int meet, and sorts strs with strs
xs: list[int | str] = [1, "a"]
try:
    print(sorted(xs))
except TypeError as e:
    print("TypeError", e)
ys: list[int | str] = ["b", "a", "c"]
print(sorted(ys))
