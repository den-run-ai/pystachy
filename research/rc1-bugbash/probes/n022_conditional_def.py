import sys
if len(sys.argv) > 5:
    def h() -> str:
        return "many"
else:
    def h() -> str:
        return "few"
print(h())
