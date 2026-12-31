import functools

def retry(times):
    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            for attempt in range(1, times + 1):
                try:
                    return fn(*args, **kwargs)
                except ValueError as e:
                    print(f"attempt {attempt} failed: {e}")
            return None
        return wrapper
    return deco

calls = [0]

@retry(3)
def flaky(x):
    calls[0] += 1
    if calls[0] < 3:
        raise ValueError("not yet")
    return x * 2

print(flaky(21))
