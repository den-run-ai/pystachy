class Ver:
    major = 1
    minor = 2
    label = "v"
    label += str(major)
    label += "." + str(minor)
    major += 10

print(Ver.label, Ver.major, Ver().label)
