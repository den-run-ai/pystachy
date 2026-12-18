# error: zip() cannot be nested in enumerate() here
# (enumerate(zip(...)) is zip's loop with a count, and zip() of no argument has no such loop)
for k, ab in enumerate(zip()):
    print(k, ab)
