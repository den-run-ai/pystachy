classes = []
for i in range(3):
    class K:
        tag = i
    classes.append(K)
print([c.tag for c in classes], classes[0] is classes[1])
