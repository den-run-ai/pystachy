import cmod
from cmod import Settings

s = Settings()
print(s.level, cmod.Settings.level)
Settings.level = 5
print(s.level, cmod.Settings.level, cmod.read_level())
