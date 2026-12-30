# A class deriving from a bare set with nothing stored: len() reads its header alone.
class Tags(set):
    pass


print(len(Tags()))
