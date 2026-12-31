# error: tuple_variable_loop_mixed.py:5: error: cannot iterate over tuple[int,str]: its items have different types
# a tuple held in a variable keeps its item types: iterating one of several is rejected as before,
# also where a display of the same items in the loop would be accepted
t = (1, "x")
for v in t:
    print(v)
