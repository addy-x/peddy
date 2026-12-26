"""How the pet moves; no window here. Distances are in pixels at 100 % scaling, places are on the track (ground.py)."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace
from typing import Callable

FAST, SLOW = 95, 14      # pixels a second with everything left, and with almost nothing left
PUSH = 130               # how fast it speeds up and slows down, pixels a second each second
STRIDE = 52              # pixels a runner covers with one round of its legs (two steps)
STRIDES = {"Hugo": 29}   # upright on short legs: with longer steps its feet would slide
STROLL = {"Hugo": 0.55}   # times the speed of the others: it does not scurry
REACH = 40               # pixels a crawler covers each time it reaches forward and gathers itself again
STICKY = 0.5             # how fast it is, of the speed of the others
TURN = 3.4               # turning round takes 2 / TURN seconds
NEAR = 70                # after you have put it somewhere it stays this close
NEAR_S = 10 * 60         # for this long
TRICK_EVERY = (25, 60)   # seconds between two tricks
NAP_EVERY = (6 * 60, 12 * 60)   # seconds between two naps
NAP = (30, 70)           # how long one takes
LEAN_STEP = 3            # degrees; leaning is drawn in steps so the drawings can be kept
SPIN_STEP = 6
HOP, DUCK = 0.3, 0.12     # turning round: how high it hops (of its room), and how much lower it makes itself
LOOP, LOOP_ON = 30, 80    # radius of a flyer's loop, and how far it gets ahead with it


def speed(rem: float | None) -> float:
    """Pixels a second. 0 once the bubble would show 0 %."""
    if rem is None:
        return (FAST + SLOW) / 2
    return 0.0 if round(rem * 100) <= 0 else SLOW + (FAST - SLOW) * min(1.0, rem)


@dataclass(frozen=True)
class Pose:
    x: float             # the middle of the character
    up: float            # how far its feet are above the ground
    face: float = 1      # 1 = looks to the right, -1 = to the left, between = turning round
    lean: int = 0        # degrees, nose up is positive
    high: float = 1      # height, 1 = normal
    phase: float = 0     # of its legs or wings, 0 to 1; asleep: of a breath
    look: str = "move"   # or 'stand', 'sleep', 'held', 'trick', 'show0', 'show1'...: which drawing


# ---- tricks --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Act:
    """What a trick adds to the pose at one moment."""
    spin: float = 0      # degrees, forwards
    up: float = 0        # share of the height it can jump or fly
    high: float = 1
    pace: float = 0      # pixels a second, the way it looks
    along: float = 0     # pixels from where the trick began, the way it looks
    rise: float = 0      # pixels above its usual height
    turn: float = 1      # times the way it looks, -1 to 1
    beats: float = 0     # extra rounds of legs or wings a second
    posed: bool = False  # the trick's own drawing


@dataclass(frozen=True)
class Trick:
    seconds: float
    at: Callable[[float], Act]   # from 0 to 1


def ease(u: float) -> float:
    return u * u * (3 - 2 * u)


def arch(u: float) -> float:
    return 4 * u * (1 - u)


def _somersault(u: float) -> Act:       # Bonk: crouch, one roll in the air, land
    if u < 0.2:
        return Act(high=1 - 0.25 * ease(u / 0.2))
    if u > 0.85:
        return Act(high=0.8 + 0.2 * ease((u - 0.85) / 0.15))
    v = (u - 0.2) / 0.65
    return Act(spin=360 * ease(v), up=arch(v), pace=70, posed=0.12 < v < 0.88)


def _wheel(u: float) -> Act:            # Donut: rolls away on its shell, twice round
    return Act(spin=720 * ease(u), pace=190 * arch(u), posed=0.1 < u < 0.9)


def _hide(u: float) -> Act:             # Tank: ducks under its shell, trembles, pops up
    if u < 0.75:
        down = ease(min(1, u / 0.1))
        return Act(high=1 - 0.12 * down, spin=4 * math.sin(u * 70) * down, posed=u > 0.06)
    v = (u - 0.75) / 0.25
    return Act(high=0.88 + 0.12 * min(1, v * 3) + 0.1 * arch(v), up=0.7 * arch(v))


def _loop(u: float) -> Act:             # Manto: a loop like a roller coaster's, slow at the top and fast below
    def at(u: float) -> tuple[float, float]:
        turn = 2 * math.pi * (u + 0.08 * math.sin(2 * math.pi * u))
        return LOOP_ON * u + 1.8 * LOOP * math.sin(turn), LOOP * (1 - math.cos(turn))
    (x, y), (x0, y0), (x1, y1) = at(u), at(u - 0.01), at(u + 0.01)
    nose = math.degrees(math.atan2(y1 - y0, x1 - x0)) % 360    # it points along the way
    if u > 0.9 and nose < 90 or u < 0.1 and nose > 270:
        nose = 0
    return Act(spin=-nose, along=x, rise=y, beats=0.6)


def _pirouette(u: float) -> Act:        # Twirl: three turns on the spot, rising with a fast propeller
    return Act(turn=math.cos(6 * math.pi * ease(u)), up=arch(u), beats=4, posed=0.15 < u < 0.85)


def _dance(u: float) -> Act:            # Mochi: sways to and fro
    return Act(spin=20 * math.sin(6 * math.pi * u) * arch(u), up=abs(math.sin(4 * math.pi * u)) * 0.8, beats=3, posed=0.08 < u < 0.92)


def _puff(u: float) -> Act:             # Bloop: blows itself up and floats up and down again
    return Act(up=arch(u), high=1 + 0.06 * math.sin(6 * math.pi * u) * arch(u), spin=8 * math.sin(4 * math.pi * u), posed=0.12 < u < 0.88)


def _cheer(u: float) -> Act:            # Lotl: three happy jumps
    return Act(up=0.9 * abs(math.sin(3 * math.pi * u)), high=1 - 0.1 * abs(math.cos(3 * math.pi * u)) * ease(min(1, 8 * min(u, 1 - u))), posed=0.03 < u < 0.97)


def _slide(u: float) -> Act:            # Pip: throws itself on its belly and slides
    return Act(pace=210 * arch(min(1, u * 1.1)), up=0.5 * arch(min(1, u / 0.2)), posed=0.1 < u < 0.9)


def _breach(u: float) -> Act:           # Echo: leaps out of the water in an arc
    return Act(up=arch(u), pace=100, spin=-32 * math.cos(math.pi * u) * ease(min(1, 5 * min(u, 1 - u))), posed=0.15 < u < 0.85)


def _pounce(u: float) -> Act:           # Maple: ducks, wiggles, and dives at something
    if u < 0.4:
        return Act(high=1 - 0.18 * ease(min(1, u / 0.15)), spin=2 * math.sin(u * 80))
    v = (u - 0.4) / 0.6
    return Act(up=arch(v), pace=150 * (1 - v * v), spin=(30 * (v - 0.4)) * ease(min(1, 6 * min(v, 1 - v))), posed=0.05 < v < 0.9)


def _bask(u: float) -> Act:             # Yuzu: sits down with a fruit on its head and hums, hardly moving
    still = ease(min(1, 6 * min(u, 1 - u)))
    return Act(high=1 + 0.03 * math.sin(6 * math.pi * u) * still, spin=4 * math.sin(4 * math.pi * u) * still, posed=0.06 < u < 0.94)


def _stretch(u: float) -> Act:          # Inky: a long stretch, trembling at its longest
    far = ease(min(1, 4 * min(u, 1 - u)))
    return Act(high=1 - 0.12 * far, spin=1.5 * math.sin(u * 90) * far * (0.4 < u < 0.7), posed=0.1 < u < 0.9)


def _prance(u: float) -> Act:           # Coco: dances on its hind legs, a hop to each side
    return Act(up=0.6 * abs(math.sin(4 * math.pi * u)), spin=12 * math.sin(4 * math.pi * u), posed=0.05 < u < 0.95)


def _jump(u: float) -> Act:             # any other picture
    return Act(up=abs(math.sin(2 * math.pi * u)), high=1 + 0.08 * math.sin(4 * math.pi * u))


TRICKS = {"Bonk": Trick(1.3, _somersault), "Donut": Trick(2.0, _wheel), "Tank": Trick(2.6, _hide),
          "Manto": Trick(2.4, _loop), "Twirl": Trick(2.2, _pirouette), "Mochi": Trick(2.4, _dance),
          "Bloop": Trick(2.8, _puff), "Echo": Trick(1.8, _breach), "Zip": Trick(1.4, _somersault), "Lotl": Trick(1.8, _cheer),
          "Maple": Trick(1.9, _pounce), "Nimbus": Trick(2.2, _wheel), "Pip": Trick(1.9, _slide),
          "Yuzu": Trick(3.0, _bask), "Inky": Trick(2.4, _stretch), "Coco": Trick(2.2, _prance),
          "Hugo": Trick(4.0, _jump), "Lime": Trick(2.4, _jump)}   # these two have four rows of drawings instead; this is how long each takes
JUMP = Trick(1.0, _jump)
GROUNDED = {"Manto": (1,), "Twirl": (0,), "Zip": (0, 1)}    # flyers' newer tricks with soil, water or shells on the ground
RISING = {"Nimbus": (0,)}      # newer tricks in which the pet goes up and comes down again
SHOW = 2.4                # seconds a row of 16 drawings for a trick takes, of a newer one or in a pet of your own


# ---- everyday moving -----------------------------------------------------------------------------

def step_of(degrees: float, step: int = LEAN_STEP) -> int:
    return round(degrees / step) * step


def towards(value: float, goal: float, most: float) -> float:
    return value + max(-most, min(most, goal - value))


class Motion:
    """It picks a place, goes there (starting and stopping gently), looks around for a moment and picks the next.
    `step` moves it on."""

    def __init__(self, flies: bool, x: float, trick: Trick = JUMP, beat: float = 2, rng: random.Random | None = None,
                 crawls: bool = False, shows: int = 0, stride: float = STRIDE, stroll: float = 1, drawn: bool = False,
                 newer: bool = False, grounded: tuple = (), rising: tuple = ()) -> None:
        self.flies, self.x, self.trick, self.beat, self.crawls = flies, x, trick, beat, crawls
        self.stride, self.stroll = stride, stroll
        self.drawn = drawn       # its drawings already go up and down and sway with each step
        self.stay = False        # it walks, looks around and does its tricks in one place
        self.newer, self.grounded, self.rising = newer, grounded, rising    # its tricks are `trick` and the rows of drawings
        self.show_s = SHOW       # longer while its clothes go and come back in clouds
        self.shows, self.show = shows, 0     # how many tricks are rows of drawings, and which one it does now
        self.rng = rng or random.Random()
        self.goal: float | None = None
        self.gait = 1.0          # this walk's own pace
        self.pause = 0.5
        self.v = 0.0
        self.face = self.look = self.rng.choice((-1, 1))   # `look` is the way it wants to face
        self.phase = 0.0         # of a runner's legs, a crawler's reach, or a flyer's wing beat
        self.clock = self.rng.uniform(0, 100)
        self.height = 1.0        # 1 = flying, 0 = landed
        self.near: float | None = None   # where you put it
        self.near_for = 0.0
        self.off_x = self.off_up = self.fall = 0.0         # still on its way down to the taskbar
        self.tilt = 0.0          # while held
        self.trick_u: float | None = None
        self.along = 0.0
        self.trick_in = self.rng.uniform(*TRICK_EVERY)
        self.nap = 0.0           # seconds of sleep left
        self.nap_in = self.rng.uniform(*NAP_EVERY)
        self.asleep = False
        self.room = 0.0

    def scale(self, k: float) -> None:
        """The pet has another size, so its pixels do too: every place and way is `k` times as many of them."""
        self.x, self.v, self.off_x, self.off_up, self.fall = (k * v for v in (self.x, self.v, self.off_x, self.off_up, self.fall))
        self.goal, self.near = (None if v is None else k * v for v in (self.goal, self.near))

    # ---- held by the mouse

    def hang(self, dt: float, pull: float) -> Pose:
        """While you hold it: it dangles and swings behind the mouse (`pull`: pixels a second)."""
        self.clock += dt
        self.wake()
        self.trick_u, self.v = None, 0.0
        self.tilt += (max(-27, min(27, pull * 0.06)) - self.tilt) * min(1, 10 * dt)
        return Pose(0, 0, self.look, step_of(self.tilt * self.look), 1, self.phase, "held")

    def drop(self, x: float, off_x: float, off_up: float) -> None:
        """Let go: it comes down to `x` on the track and stays near there for a while."""
        self.x = self.near = x
        self.near_for, self.goal, self.pause = NEAR_S, None, 2.0
        self.off_x, self.off_up, self.fall, self.tilt = off_x, off_up, 0.0, 0.0

    # ---- on its own

    def wake(self) -> None:
        self.nap, self.asleep = 0.0, False

    def do_trick(self) -> None:
        self.wake()
        if self.trick_u is None:
            self.along = 0.0
            if self.shows:
                self.show = self.rng.randrange(self.shows + self.newer)
            self.trick_u, self.look = 0.0, 1 if self.face >= 0 else -1

    def learn(self, shows: int, newer: bool, drawings: int) -> None:
        """It looks different now: how many tricks are rows of drawings, and how many of these are in one. A trick that has not
        the same drawings any more is over, so it never goes on without clothes."""
        seconds = SHOW * drawings / 16
        if (shows, newer, seconds) != (self.shows, self.newer, self.show_s):
            self.trick_u = None
        self.shows, self.newer, self.show_s = shows, newer, seconds

    def showing(self) -> bool:
        """It does a trick that is a row of drawings."""
        return self.trick_u is not None and self.show < self.shows

    def choose(self, left: float, right: float) -> None:
        self.gait = self.rng.uniform(0.65, 1.1)
        if self.stay:
            self.goal = self.x + self.rng.choice((-1, 1)) * self.rng.uniform(80, 400)
            return
        if self.near is not None:
            left, right = max(left, self.near - NEAR), min(right, self.near + NEAR)
        if self.rng.random() < 0.3 or right - left < 500:
            self.goal = self.rng.uniform(left, max(left, right))
        else:  # mostly not far; now and then anywhere, also on another monitor
            self.goal = max(left, min(right, self.x + self.rng.choice((-1, 1)) * self.rng.uniform(120, 600)))

    def step(self, dt: float, pace: float, left: float, right: float, room: float, still: bool = False,
             sleep: bool = False, stay: bool = False) -> Pose:
        """`pace` in pixels a second; `room`: how high it goes over the taskbar (twice that in a trick); `still` holds it in
        place, e.g. while its bubble is open; `sleep`: it should sleep now. It also takes a nap now and then, and
        sleeps when nothing is left. `stay`: it does all that in one place."""
        self.clock += dt
        if stay != self.stay:
            self.stay, self.goal = stay, None
        if self.crawls:
            pace *= STICKY
        pace *= self.stroll
        before = self.x
        self.room = room
        if self.nap > 0:
            self.nap -= dt
        elif not still and self.trick_u is None:
            self.nap_in -= dt
            if self.nap_in <= 0 and self.v == 0:   # between two walks
                self.nap, self.nap_in = self.rng.uniform(*NAP), self.rng.uniform(*NAP_EVERY)
        tired = (sleep or self.nap > 0 or pace <= 0) and not still and self.trick_u is None
        self.asleep = tired and self.v == 0 and not self.off_up
        resting, quiet = tired or pace <= 0, tired or pace <= 0 or still
        self.settle(dt)
        if self.near is not None:
            self.near_for -= dt
            if self.near_for <= 0:
                self.near = None
        low = self.showing() and self.show in self.grounded
        self.height = towards(self.height, 0 if resting or low else 1, 4 * dt if low else dt)
        act = self.act(dt, quiet)
        want = 0.0
        if self.trick_u is not None:
            self.x += self.look * (act.pace * dt + act.along - self.along)
            self.along = act.along
            self.v = towards(self.v, 0, PUSH * dt)
        elif not quiet:
            want = self.wander(dt, pace, left, right)
        self.v = towards(self.v, want, PUSH * dt * (2 if still else 1))
        self.x += self.v * dt
        if self.stay:       # the ground moves back under it, and the place it goes to comes closer
            self.goal = None if self.goal is None else self.goal - (self.x - before)
            self.x = before
        if not left <= self.x <= right:
            self.x, self.v, self.goal = max(left, min(self.x, right)), 0.0, None
        self.face = towards(self.face, self.look, TURN * dt)
        pose = self.flying(dt, pace, room, resting, act) if self.flies else self.crawling(dt, act) if self.crawls else \
            self.running(dt, room, resting, act)
        return pose

    def act(self, dt: float, quiet: bool) -> Act:
        if self.trick_u is None and not quiet and not self.off_up:
            self.trick_in -= dt
            if self.trick_in <= 0 and self.v == 0:   # between two walks
                self.do_trick()
        if self.trick_u is None:
            return Act()
        self.trick_u += dt / (self.show_s if self.shows and (self.trick is JUMP or self.newer and self.showing()) else self.trick.seconds)
        if self.trick_u >= 1:
            self.trick_u, self.trick_in = None, self.rng.uniform(*TRICK_EVERY)
            return Act()
        if self.showing():
            return Act(up=0.8 * arch(self.trick_u)) if self.show in self.rising else Act()
        return self.trick.at(self.trick_u)

    def settle(self, dt: float) -> None:
        """The way from where you let go down to the taskbar: a runner falls, a flyer glides."""
        self.off_x = 0.0 if abs(self.off_x) < 1 else self.off_x * max(0.0, 1 - 4 * dt)
        if self.off_up > 0 and not self.flies:
            self.fall += 1500 * dt
            self.off_up = max(0.0, self.off_up - self.fall * dt)
        elif self.off_up:
            self.off_up = 0.0 if abs(self.off_up) < 1 else towards(self.off_up, 0, max(50, abs(self.off_up) * 2.5) * dt)

    def wander(self, dt: float, pace: float, left: float, right: float) -> float:
        """The speed it wants now."""
        if self.pause > 0:
            self.pause -= dt
            return 0.0
        if self.goal is None:
            self.choose(left, right)
        way = self.goal - self.x
        if abs(way) < 3:
            self.goal = None
            self.pause = self.rng.uniform(1, 4) if self.rng.random() < 0.7 else 0.05
            return 0.0
        self.look = 1 if way > 0 else -1
        if self.face * self.look < 0:   # first turn round
            return 0.0
        return self.look * min(pace * self.gait, max(6, math.sqrt(2 * PUSH * 0.8 * abs(way))))

    def flying(self, dt: float, pace: float, room: float, resting: bool, act: Act) -> Pose:
        t = self.clock
        rate = self.beat * (0.75 + 0.45 * min(1, abs(self.v) / FAST)) * (1 if self.height > 0 else 0.12) + act.beats
        self.phase = (self.phase + rate * dt) % 1
        lift = (0.45 + 0.27 * math.sin(t * 1.7) + 0.16 * math.sin(t * 0.73 + 1)) * self.height
        climb = 0.46 * math.cos(t * 1.7) + 0.12 * math.cos(t * 0.73 + 1)
        up = max(0.0, min(2.0, lift + act.up * (2 - lift))) * room
        breathing = self.breath()
        return self.pose(up, (9 * climb - 3 * abs(self.v) / FAST) * self.height, breathing * act.high, act)

    def running(self, dt: float, room: float, resting: bool, act: Act) -> Pose:
        pace = abs(self.v)
        if self.drawn and self.phase and pace <= 4 and self.trick_u is None and not self.off_up:   # puts its foot down first
            half = int(self.phase * 2)
            self.phase += 1.2 * dt
            if int(self.phase * 2) == half:
                return self.pose(0, 0, act.high, act)
        if pace <= 4:   # stands, or does a trick
            self.phase = 0.0
            return self.pose(2 * act.up * room, 0, self.breath() * act.high, act, "move" if act.up else "stand")
        self.phase = (self.phase + max(0.5, pace / self.stride) * dt) % 1
        if self.drawn:
            return self.pose(0, 0, act.high, act)
        step = abs(math.sin(2 * math.pi * self.phase))    # up and down with each of the two steps
        fast = min(1.0, pace / FAST)
        return self.pose(0.35 * room * step * fast, 3 * math.sin(4 * math.pi * self.phase) * fast, act.high, act)

    def crawling(self, dt: float, act: Act) -> Pose:
        """It never leaves the ground: it reaches forward and pulls the rest of itself along, so it hardly moves while it is
        gathered and glides while it is long. A reach that has begun is finished."""
        pace = abs(self.v)
        if self.off_up or pace <= 2 and not self.phase:
            self.phase = 0.0
            return self.pose(0, 0, self.breath() * act.high, act, "stand")
        rate = max(0.6, pace / REACH)
        self.phase += rate * dt
        if self.phase >= 1:
            self.phase = self.phase % 1 if pace > 2 else 0.0
        pose = self.pose(0, 0, act.high, act)
        glide = 0.0 if self.stay else -0.5 * self.v / rate * math.sin(2 * math.pi * self.phase) / (2 * math.pi)
        return replace(pose, x=pose.x + glide)

    def breath(self) -> float:
        return 1 if self.asleep else 1 + 0.02 * math.sin(self.clock * 2)

    def pose(self, up: float, lean: float, high: float, act: Act, look: str = "move") -> Pose:
        if self.asleep:
            return Pose(self.x + self.off_x, up, self.face, 0, 1, self.clock * 0.3 % 1, "sleep")
        round_ = arch((self.face + 1) / 2) if self.trick_u is None else 0.0   # 1 in the middle of turning round
        high -= DUCK * arch(round_)      # it ducks, hops round and lands softly
        if self.showing():
            return Pose(self.x + self.off_x, up + self.off_up, 1 if self.look > 0 else -1, 0, 1, self.trick_u, f"show{self.show}")
        spin = -act.spin
        lean = step_of(spin, SPIN_STEP) if abs(spin) > 25 else step_of(lean + spin)
        return Pose(self.x + self.off_x, up + act.rise + self.off_up + (0 if self.crawls else HOP) * self.room * round_ ** 2, self.face * act.turn, lean, high, self.phase,
                    "trick" if act.posed else "held" if self.off_up > 12 and not self.flies else look)
