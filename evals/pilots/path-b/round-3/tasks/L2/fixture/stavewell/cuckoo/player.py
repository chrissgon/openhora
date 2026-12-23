"""The state of the player: speed and the passage that repeats. The sound itself is the browser's job."""

from dataclasses import dataclass, replace
from typing import Optional, Tuple

from . import limits


@dataclass(frozen=True)
class Player:
    seconds: int
    speed: int = 100
    loop: Optional[Tuple[float, float]] = None

    def with_speed(self, percent):
        """Round to the next step and stay inside the limits. 100 is always reachable."""
        step = limits.SPEED_STEP
        rounded = int((percent + step / 2) // step * step)
        return replace(self, speed=max(limits.SLOWEST, min(limits.FASTEST, rounded)))

    def with_loop(self, start, end):
        """Repeat from `start` to `end`. The order in which somebody taps does not matter."""
        start, end = sorted((max(0.0, start), min(float(self.seconds), end)))
        if end - start < limits.SHORTEST_LOOP:
            end = min(float(self.seconds), start + limits.SHORTEST_LOOP)
            start = max(0.0, end - limits.SHORTEST_LOOP)
        return replace(self, loop=(start, end))

    def without_loop(self):
        return replace(self, loop=None)

    def real_seconds(self):
        """How long the passage, or the whole track, takes at this speed."""
        start, end = self.loop or (0.0, float(self.seconds))
        return round((end - start) * 100 / self.speed, 1)
