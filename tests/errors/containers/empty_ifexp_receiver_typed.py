# error: empty_ifexp_receiver_typed.py:6: error: expected list[int], got list[str]
# one arm is a list of str, the other an empty list that the append gives ints: no union of lists
names: list[str] = ["x"]
nums = []
for i in range(3):
    (nums if i > 0 else names).append(i)
print(nums, names)
