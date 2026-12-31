from enum import Enum

class Planet(Enum):
    MERCURY = (3.3e23, 2.4397e6)
    EARTH = (5.976e24, 6.37814e6)
    def __init__(self, mass: float, radius: float) -> None:
        self.mass = mass
        self.radius = radius
    def gravity(self) -> float:
        return 6.673e-11 * self.mass / (self.radius * self.radius)

print(round(Planet.EARTH.gravity(), 3), Planet.MERCURY.radius)
