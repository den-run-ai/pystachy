import tomllib

data = [(3, 1.5), (1, 2.5), (2, 0.5), (1, 0.25)]
print(sorted(data), sorted(data, key=lambda p: p[1]), max(data, key=lambda p: p[0] * p[1]), min(data))
nums = [5, -2, 9, 0, -2]
nums.sort(key=abs)
print(nums, sorted(nums, reverse=True), nums.index(-2), nums.count(-2), -2 in nums, 2.0 in [2])
fl = [0.1, float("nan"), 1.0]
print(fl.count(float("nan")), float("nan") in fl, fl[1] in fl, [x for x in fl if x == x])
print(str(nums))
