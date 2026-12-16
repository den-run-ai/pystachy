import json


def maybe(fail: bool) -> None:
    if fail:
        raise ValueError("caught")


# The handler's attribute read is never reached.
try:
    maybe(False)
except ValueError as json:
    print(json.dumps([0]))
print(json.dumps([1]))

# Rebinding in the handler depends on which branch actually runs.
for restore in [False, True]:
    import json
    try:
        maybe(True)
    except ValueError as json:
        print(json, str(json))
        if restore:
            import json
        try:
            print(json.dumps([2]))
        except AttributeError as err:
            print(err)
    try:
        print(json.dumps([3]))
    except NameError as err:
        print(err)
