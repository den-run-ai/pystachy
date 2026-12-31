class K:
    factor = 3
    @staticmethod
    def apply(x: int) -> int:
        return x * K.factor

print(K.apply(2))
K.factor = 5
print(K().apply(2))
