def make():
    class Settings:
        level = 1
        name = "s"
    s = Settings()
    print(getattr(s, "level"), getattr(s, "missing", "dflt"))
    setattr(s, "level", 5)
    print(s.level, Settings.level, hasattr(s, "name"))

make()
