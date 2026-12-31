import array
a = array.array("b")
try:
    a.append(200)
except OverflowError as e:
    print("OverflowError", e)
print(array.array("B", [255]).tolist())
