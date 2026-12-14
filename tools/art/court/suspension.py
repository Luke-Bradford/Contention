"""Visual pitch about the axle midpoint. Metres, seconds, positive pitch lifts the nose."""
from dataclasses import dataclass
from math import cos, exp, isfinite, pi, radians, sin, sqrt


@dataclass(frozen=True)
class Ride:
    hz: float
    damping: float
    degrees_per_g: float
    travel: float  # maximum vertical movement of one end at the axle


# Art settings for a short wheelbase patrol vehicle and a more heavily laden one.
RIDES = {"adc": Ride(1.39, .57, 6.8, .062), "edp": Ride(1.14, .64, 7.7, .072)}


@dataclass
class Pitch:
    angle: float = 0.
    rate: float = 0.

    def advance(self, ride, acceleration, dt, wheelbase):
        """Exact damped oscillator for one interval of constant longitudinal acceleration."""
        if not all(map(isfinite, (acceleration, dt, wheelbase))) or dt < 0 or wheelbase <= 0:
            raise ValueError("Invalid motion sample")
        if dt == 0:
            return self.angle
        decay = 2*pi*ride.hz*ride.damping
        frequency = 2*pi*ride.hz*sqrt(1-ride.damping**2)
        limit = 2*ride.travel/wheelbase
        target = max(-limit, min(limit, radians(ride.degrees_per_g)*acceleration/9.81))
        x = self.angle-target
        v = self.rate
        e = exp(-decay*dt)
        c = cos(frequency*dt)
        s = sin(frequency*dt)/frequency
        self.angle = target + e*(x*c + (v+decay*x)*s)
        self.rate = e*(v*c - (decay*v+(decay**2+frequency**2)*x)*s)
        if abs(self.angle) > limit:
            self.angle = max(-limit, min(limit, self.angle))
            if self.rate*self.angle > 0:
                self.rate = 0.
        return self.angle


def crossing(ride, wheelbase, fps=30):
    """A standing start, coast, firm brake and stationary recovery. Sample at frame centres."""
    pitch = Pitch()
    distance = speed = 0.
    dt = 1/(fps*8)
    for step in range(6*fps*8):
        t = (step+.5)*dt
        # The two linear speed ramps have the same peak. No change to the game's movement.
        accel = 2.5 if .5 <= t < 2.5 else -5. if 3 <= t < 4 else 0.
        distance += (speed+.5*accel*dt)*dt
        speed += accel*dt
        pitch.advance(ride, accel, dt, wheelbase)
        if step%8 == 7:
            yield distance, speed, pitch.angle
