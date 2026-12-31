import ea
try:
    print(ea.X)
except AttributeError as e:
    print("AttributeError")
