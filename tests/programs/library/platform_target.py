# A target's folded branches and its runtime platform must agree on both Wasm routes and native.
import sys

runtime_platform = sys.platform
if sys.platform == "wasi":
    equal = True
else:
    equal = False
if sys.platform != "wasi":
    different = True
else:
    different = False
if sys.platform in ("wasi", "other"):
    member = True
else:
    member = False
if sys.platform not in ("wasi", "other"):
    absent = True
else:
    absent = False
if sys.platform.startswith(("wa", "ems")):
    prefix = True
else:
    prefix = False

IS_WASI = sys.platform == "wasi"
if IS_WASI:
    flag = True
else:
    flag = False


def target() -> str:
    if sys.platform == "wasi":
        return "wasi"
    return sys.platform


print("equal", equal == (runtime_platform == "wasi"))
print("different", different == (runtime_platform != "wasi"))
print("member", member == (runtime_platform in ("wasi", "other")))
print("absent", absent == (runtime_platform not in ("wasi", "other")))
print("prefix", prefix == runtime_platform.startswith(("wa", "ems")))
print("flag", flag == (runtime_platform == "wasi"))
print("function", target() == runtime_platform)
print("known", runtime_platform in ("wasi", "linux", "darwin", "freebsd"))
