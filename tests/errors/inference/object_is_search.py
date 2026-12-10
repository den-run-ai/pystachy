# error: object_is_search.py:6: error: 'is' of a value annotated object and int is not supported where no module opts in to dynamic Any: the identity of a number, a tuple or a bound method is not tracked there
# A search tests the same object and then ==, so it finds 7; 'is' alone would show two boxes of it
n = 7
t: tuple[object, ...] = (n,)
print(t.count(n), t.index(n))
print(t[0] is n)
