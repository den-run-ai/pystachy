class Loud:
    def speak(self) -> str:
        return "LOUD"
class Quiet:
    def speak(self) -> str:
        return "quiet"
    def whisper(self) -> str:
        return "..."
class Mixed(Quiet, Loud):
    pass

m = Mixed()
print(m.speak(), m.whisper(), isinstance(m, Loud))
