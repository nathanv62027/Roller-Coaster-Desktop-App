import math
import tkinter as tk
from dataclasses import dataclass
from tkinter import messagebox, ttk


GRAVITY_FTPS2 = 32.2
ROLLING_RESISTANCE = 0.01
AIR_DRAG_FT_INV = 0.0005
SAFETY_G_LIMIT = 1000.0
FEET_PER_MILE = 5280.0
SECONDS_PER_HOUR = 3600.0

BACKGROUND = "#09121f"
PANEL = "#101d2d"
PANEL_LIGHT = "#17273a"
TEXT = "#eef5ff"
MUTED = "#91a4bc"
ACCENT = "#d5f66a"
TEAL = "#63dfcf"
VIOLET = "#b29aff"
TRACK = "#dbe6f5"


@dataclass(frozen=True)
class TrackSample:
    x: float
    y: float
    s: float
    curvature: float
    angle: float


@dataclass(frozen=True)
class RideFrame:
    sample_index: int
    distance_ft: float
    speed_fps: float
    vertical_g: float
    elapsed_s: float
    direction: int


@dataclass
class RideResult:
    samples: list
    frames: list
    release_index: int
    completed: bool
    failure_reason: str
    failure_index: int
    thrill_seconds: float


def ideal_speed_ft_s(start_height, height, gravity=GRAVITY_FTPS2):
    return math.sqrt(max(0.0, 2.0 * gravity * (start_height - height)))


def vertical_g(sample, speed_fps, gravity=GRAVITY_FTPS2):
    return math.cos(sample.angle) + speed_fps * speed_fps * sample.curvature / gravity


def _catmull_rom(p0, p1, p2, p3, t):
    t2 = t * t
    t3 = t2 * t
    position = 0.5 * (
        2.0 * p1
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
    )
    first = 0.5 * (
        (-p0 + p2)
        + 2.0 * (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t
        + 3.0 * (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t2
    )
    second = 0.5 * (
        2.0 * (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3)
        + 6.0 * (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t
    )
    return position, first, second


def sample_track(points, steps_per_segment=40):
    if len(points) < 2:
        return []

    raw = []
    for segment in range(len(points) - 1):
        p0 = points[max(0, segment - 1)]
        p1 = points[segment]
        p2 = points[segment + 1]
        p3 = points[min(len(points) - 1, segment + 2)]
        chord = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        steps = max(steps_per_segment, int(chord * 5.0))
        end = steps if segment == len(points) - 2 else steps - 1
        for step in range(end + 1):
            t = step / steps
            x, dx, ddx = _catmull_rom(p0[0], p1[0], p2[0], p3[0], t)
            y, dy, ddy = _catmull_rom(p0[1], p1[1], p2[1], p3[1], t)
            denominator = (dx * dx + dy * dy) ** 1.5
            curvature = (dx * ddy - dy * ddx) / denominator if denominator > 1e-8 else 0.0
            raw.append((x, y, curvature, math.atan2(dy, dx)))

    samples = []
    distance = 0.0
    previous = None
    for x, y, curvature, angle in raw:
        if previous is not None:
            distance += math.hypot(x - previous[0], y - previous[1])
        samples.append(TrackSample(x, y, distance, curvature, angle))
        previous = (x, y)
    return samples


def make_loop_points(center_x, base_y, radius_x=8.0, radius_y=8.0):
    return [
        (center_x - radius_x, base_y),
        (center_x - radius_x * 0.75, base_y + radius_y * 0.5),
        (center_x - radius_x * 0.5, base_y + radius_y * 1.25),
        (center_x, base_y + radius_y * 2.0),
        (center_x + radius_x * 0.5, base_y + radius_y * 1.25),
        (center_x + radius_x * 0.75, base_y + radius_y * 0.5),
        (center_x + radius_x, base_y),
    ]


def default_track():
    return [
        (0.0, 10.0),
        (12.0, 12.0),
        (22.0, 42.0),
        (36.0, 120.0),
        (45.0, 93.0),
        (56.0, 34.0),
        (112.0, 18.0),
        (130.0, 55.0),
        (145.0, 30.0),
        (165.0, 9.0),
        (182.0, 26.0),
        (200.0, 16.0),
    ]


def _release_index(samples):
    if len(samples) < 3:
        return 0
    starting_height = samples[0].y
    peak = None
    for index in range(1, len(samples) - 1):
        if (
            samples[index].y >= starting_height + 1.0
            and samples[index].y >= samples[index - 1].y
            and samples[index].y > samples[index + 1].y
        ):
            peak = index
            break
    if peak is None:
        peak = max(range(len(samples)), key=lambda index: samples[index].y)

    for index in range(peak + 1, len(samples)):
        previous = samples[index - 1]
        current = samples[index]
        ds = current.s - previous.s
        grade = (current.y - previous.y) / ds if ds > 0 else 0.0
        if grade < -ROLLING_RESISTANCE * 1.2:
            return index - 1 if index - peak > 1 else peak
    return peak


def simulate_ride(
    points,
    rolling=ROLLING_RESISTANCE,
    drag=AIR_DRAG_FT_INV,
    safety_limit=SAFETY_G_LIMIT,
):
    samples = sample_track(points)
    if len(samples) < 3:
        raise ValueError("Add at least two control points to create a rideable track.")

    release = _release_index(samples)
    initial = samples[release]
    frames = [RideFrame(release, 0.0, 0.0, vertical_g(initial, 0.0), 0.0, 1)]
    elapsed = 0.0
    traveled = 0.0
    speed = 0.0
    failure_reason = ""
    failure_index = -1
    direction = 1
    turning_index = -1

    for index in range(release + 1, len(samples)):
        previous = samples[index - 1]
        current = samples[index]
        ds = current.s - previous.s
        if ds <= 0:
            continue
        dh = current.y - previous.y
        energy = speed * speed - 2.0 * GRAVITY_FTPS2 * dh - 2.0 * rolling * GRAVITY_FTPS2 * ds
        if energy <= 0.0:
            failure_reason = "The car ran out of energy and rolled back."
            failure_index = index - 1
            turning_index = index - 1
            elapsed += 0.05
            frames.append(
                RideFrame(
                    turning_index,
                    traveled,
                    0.0,
                    vertical_g(samples[turning_index], 0.0),
                    elapsed,
                    1,
                )
            )
            speed = 0.0
            break
        next_speed = math.sqrt(energy / (1.0 + 2.0 * drag * ds))
        elapsed += 2.0 * ds / max(speed + next_speed, 0.1)
        traveled += ds
        speed = next_speed
        load = vertical_g(current, speed)
        frames.append(RideFrame(index, traveled, speed, load, elapsed, 1))
        if load > safety_limit or load < -safety_limit:
            failure_reason = "Vertical g-force exceeded the safety limit."
            failure_index = index
            break

    completed = not failure_reason and frames[-1].sample_index == len(samples) - 1
    if turning_index >= 0:
        for index in range(turning_index - 1, release - 1, -1):
            current = samples[index + 1]
            destination = samples[index]
            ds = current.s - destination.s
            dh = destination.y - current.y
            energy = speed * speed - 2.0 * GRAVITY_FTPS2 * dh - 2.0 * rolling * GRAVITY_FTPS2 * ds
            if energy <= 0.0:
                break
            next_speed = math.sqrt(energy / (1.0 + 2.0 * drag * ds))
            elapsed += 2.0 * ds / max(speed + next_speed, 0.1)
            traveled += ds
            speed = next_speed
            load = vertical_g(destination, speed)
            frames.append(RideFrame(index, traveled, speed, load, elapsed, -1))
            if load > safety_limit or load < -safety_limit:
                failure_reason = "Vertical g-force exceeded the safety limit."
                failure_index = index
                break

    thrill_seconds = 0.0
    if completed:
        for previous, current in zip(frames, frames[1:]):
            if current.vertical_g > 3.0:
                thrill_seconds += max(0.0, current.elapsed_s - previous.elapsed_s)

    return RideResult(
        samples,
        frames,
        release,
        completed,
        failure_reason,
        failure_index,
        thrill_seconds,
    )


class CoasterApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Roller Coaster Mania · Desktop")
        self.geometry("1420x920")
        self.minsize(1000, 720)
        self.configure(bg=BACKGROUND)

        self.points = default_track()
        self.loop_count = 0
        self.selected_index = -1
        self.add_mode = False
        self.drag_index = -1
        self.ride = None
        self.ride_frame_index = 0
        self.stage = "ready"
        self.lift_started_at = 0
        self.lift_duration_ms = 1800

        self._style()
        self._build_ui()
        self._render_all()

    def _style(self):
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Coaster.TButton",
            background=PANEL_LIGHT,
            foreground=TEXT,
            padding=(10, 7),
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Coaster.TButton",
            background=[("active", "#263a52"), ("disabled", "#121c29")],
            foreground=[("disabled", "#526277")],
        )
        style.configure(
            "Accent.TButton",
            background=ACCENT,
            foreground="#172112",
            padding=(14, 8),
            borderwidth=0,
            font=("Segoe UI", 10, "bold"),
        )
        style.map("Accent.TButton", background=[("active", "#e7ff8e")])

    def _build_ui(self):
        header = tk.Frame(self, bg=BACKGROUND)
        header.pack(fill="x", padx=20, pady=(16, 10))
        tk.Label(
            header,
            text="ROLLER COASTER MANIA",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text="DESKTOP SIMULATOR  ·  10 FT PER GRID SQUARE",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 9, "bold"),
        ).pack(side="right", pady=6)

        toolbar = tk.Frame(self, bg=BACKGROUND)
        toolbar.pack(fill="x", padx=20, pady=(0, 12))
        self.add_button = ttk.Button(toolbar, text="＋ Add point", style="Coaster.TButton", command=self._toggle_add)
        self.add_button.pack(side="left", padx=(0, 6))
        ttk.Button(toolbar, text="◎ Add loop", style="Coaster.TButton", command=self._add_loop).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Remove selected", style="Coaster.TButton", command=self._remove_point).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Clear", style="Coaster.TButton", command=self._clear_track).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Reset track", style="Coaster.TButton", command=self._reset_track).pack(side="left", padx=6)
        self.start_button = ttk.Button(toolbar, text="Start ride", style="Accent.TButton", command=self._start_ride)
        self.start_button.pack(side="right")

        body = tk.Frame(self, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=20)
        left = tk.Frame(body, bg=BACKGROUND)
        left.pack(side="left", fill="both", expand=True, padx=(0, 12))
        right = tk.Frame(body, bg=BACKGROUND, width=286)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self.track_canvas = tk.Canvas(left, bg=PANEL, highlightthickness=0, height=490)
        self.track_canvas.pack(fill="both", expand=True)
        self.track_canvas.bind("<Configure>", lambda _event: self._draw_track())
        self.track_canvas.bind("<Button-1>", self._track_click)
        self.track_canvas.bind("<B1-Motion>", self._track_drag)
        self.track_canvas.bind("<ButtonRelease-1>", lambda _event: setattr(self, "drag_index", -1))

        self.status_var = tk.StringVar(value="Select and drag points to shape the track.")
        status_bar = tk.Frame(left, bg=PANEL, padx=12, pady=8)
        status_bar.pack(fill="x", pady=(8, 0))
        tk.Label(
            status_bar,
            textvariable=self.status_var,
            bg=PANEL,
            fg=MUTED,
            anchor="w",
            font=("Segoe UI", 9),
        ).pack(side="left", fill="x", expand=True)
        self.summary_var = tk.StringVar()
        tk.Label(
            status_bar,
            textvariable=self.summary_var,
            bg=PANEL,
            fg=TEAL,
            font=("Segoe UI", 8, "bold"),
        ).pack(side="right", padx=(8, 0))

        self._readout(right, "SPEED", "speed_var", "mph")
        self._readout(right, "VERTICAL G-FORCE", "g_var", "g")
        self._readout(right, "DISTANCE TRAVELED", "distance_var", "ft")
        self._readout(right, "THRILL SCORE", "score_var", "seconds")

        safety = tk.Frame(right, bg=PANEL, padx=14, pady=14)
        safety.pack(fill="x", pady=(0, 10))
        tk.Label(safety, text="SAFETY LIMIT", bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(
            safety,
            text="−1000 g to 1000 g",
            bg=PANEL,
            fg=ACCENT,
            font=("Segoe UI", 12, "bold"),
        ).pack(anchor="w", pady=(4, 0))
        tk.Label(
            safety,
            text="Rolling resistance  0.01\nAir drag  0.0005 ft⁻¹",
            bg=PANEL,
            fg=MUTED,
            justify="left",
            font=("Segoe UI", 9),
        ).pack(anchor="w", pady=(9, 0))

        self.pov = tk.Canvas(right, bg="#86c8e9", height=190, highlightthickness=0)
        self.pov.pack(fill="x", pady=(0, 10))
        self.pov.bind("<Configure>", lambda _event: self._draw_pov())

        self.chart = tk.Canvas(right, bg=PANEL, height=190, highlightthickness=0)
        self.chart.pack(fill="x")
        self.chart.bind("<Configure>", lambda _event: self._draw_chart())

        tk.Label(
            self,
            text="Entertainment simulation only — not an engineering design or real-world safety certification.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 8),
        ).pack(side="bottom", pady=(8, 12))

    def _readout(self, parent, title, variable_name, unit):
        card = tk.Frame(parent, bg=PANEL, padx=14, pady=10)
        card.pack(fill="x", pady=(0, 8))
        tk.Label(card, text=title, bg=PANEL, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w")
        variable = tk.StringVar(value="0.0")
        setattr(self, variable_name, variable)
        value = tk.Frame(card, bg=PANEL)
        value.pack(fill="x", pady=(2, 0))
        tk.Label(value, textvariable=variable, bg=PANEL, fg=TEXT, font=("Segoe UI", 21, "bold")).pack(side="left")
        tk.Label(value, text=unit, bg=PANEL, fg=MUTED, font=("Segoe UI", 9)).pack(side="left", padx=(6, 0), pady=(8, 0))

    def _dimensions(self):
        width = max(self.track_canvas.winfo_width(), 500)
        height = max(self.track_canvas.winfo_height(), 300)
        scale = min((width - 72) / 210.0, (height - 50) / 150.0)
        return width, height, scale, 48.0, height - 34.0

    def _to_screen(self, x, y):
        _width, _height, scale, left, bottom = self._dimensions()
        return left + x * scale, bottom - y * scale

    def _from_screen(self, sx, sy):
        _width, _height, scale, left, bottom = self._dimensions()
        x = max(0.0, min(210.0, (sx - left) / scale))
        y = max(0.0, min(145.0, (bottom - sy) / scale))
        return x, y

    def _draw_track(self):
        canvas = self.track_canvas
        canvas.delete("all")
        width, height, scale, left, bottom = self._dimensions()
        top = bottom - 145 * scale
        right = left + 210 * scale
        canvas.create_rectangle(left, top, right, bottom, outline="#26364a", fill="#0c1725")

        for x in range(0, 211, 10):
            sx = left + x * scale
            canvas.create_line(sx, top, sx, bottom, fill="#1e2d40", width=1)
            if x % 20 == 0:
                canvas.create_text(sx, bottom + 15, text=f"{x}", fill=MUTED, font=("Segoe UI", 8))
        for y in range(0, 146, 10):
            sy = bottom - y * scale
            canvas.create_line(left, sy, right, sy, fill="#1e2d40", width=1)
            if y % 20 == 0:
                canvas.create_text(left - 20, sy, text=f"{y}", fill=MUTED, font=("Segoe UI", 8))
        canvas.create_text((left + right) / 2, height - 6, text="HORIZONTAL DISTANCE (FT)", fill=MUTED, font=("Segoe UI", 8, "bold"))
        canvas.create_text(12, (top + bottom) / 2, text="HEIGHT (FT)", fill=MUTED, font=("Segoe UI", 8, "bold"), angle=90)

        samples = sample_track(self.points)
        if len(samples) > 1:
            coords = []
            for sample in samples:
                coords.extend(self._to_screen(sample.x, sample.y))
            canvas.create_line(*coords, fill=TRACK, width=3, smooth=False, capstyle="round", joinstyle="round")
            for offset in (-3, 3):
                rail = []
                for sample in samples:
                    sx, sy = self._to_screen(sample.x, sample.y + offset / max(scale, 0.01))
                    rail.extend((sx, sy))
                canvas.create_line(*rail, fill="#64809d", width=1, smooth=False)

        for index, (x, y) in enumerate(self.points):
            sx, sy = self._to_screen(x, y)
            fill = ACCENT if index == self.selected_index else (VIOLET if index > 5 and index < 12 else TEAL)
            radius = 6 if index == self.selected_index else 4
            canvas.create_oval(sx - radius, sy - radius, sx + radius, sy + radius, fill=fill, outline="#07101b", width=1)

        if self.ride and self.ride.frames:
            frame = self.ride.frames[min(self.ride_frame_index, len(self.ride.frames) - 1)]
            sample = self.ride.samples[frame.sample_index]
            sx, sy = self._to_screen(sample.x, sample.y)
            canvas.create_oval(sx - 9, sy - 9, sx + 9, sy + 9, fill="#ffb24c", outline="#fff0d6", width=2)
            if self.ride.failure_index >= 0:
                fail = self.ride.samples[self.ride.failure_index]
                fx, fy = self._to_screen(fail.x, fail.y)
                canvas.create_line(fx - 9, fy - 9, fx + 9, fy + 9, fill="#ff5c69", width=3)
                canvas.create_line(fx - 9, fy + 9, fx + 9, fy - 9, fill="#ff5c69", width=3)

    def _track_click(self, event):
        if self.stage in ("lift", "ride", "rollback"):
            return
        if self.add_mode:
            self._insert_point(self._from_screen(event.x, event.y))
            self.add_mode = False
            self.add_button.configure(text="＋ Add point")
            return

        closest = -1
        closest_distance = 15.0
        for index, point in enumerate(self.points):
            sx, sy = self._to_screen(*point)
            distance = math.hypot(event.x - sx, event.y - sy)
            if distance < closest_distance:
                closest, closest_distance = index, distance
        self.selected_index = closest
        self.drag_index = closest
        self._render_all()

    def _track_drag(self, event):
        if self.drag_index < 0 or self.stage in ("lift", "ride", "rollback"):
            return
        position = self._from_screen(event.x, event.y)
        self.points[self.drag_index] = position
        self._invalidate_ride()
        self.status_var.set(f"Point {self.drag_index + 1}: {position[0]:.0f} ft across, {position[1]:.0f} ft high.")
        self._draw_track()

    def _insert_point(self, position):
        if len(self.points) < 2:
            self.points.append(position)
            self.selected_index = len(self.points) - 1
        else:
            x, y = position
            nearest = 0
            nearest_distance = float("inf")
            for index in range(len(self.points) - 1):
                start = self.points[index]
                end = self.points[index + 1]
                dx = end[0] - start[0]
                dy = end[1] - start[1]
                length_squared = dx * dx + dy * dy
                amount = (
                    max(0.0, min(1.0, ((x - start[0]) * dx + (y - start[1]) * dy) / length_squared))
                    if length_squared
                    else 0.0
                )
                projected_x = start[0] + amount * dx
                projected_y = start[1] + amount * dy
                distance = math.hypot(projected_x - x, projected_y - y)
                if distance < nearest_distance:
                    nearest, nearest_distance = index, distance
            self.points.insert(nearest + 1, position)
            self.selected_index = nearest + 1
        self._invalidate_ride()
        self.status_var.set("Point added. Drag it to refine the curve.")
        self._render_all()

    def _toggle_add(self):
        self.add_mode = not self.add_mode
        self.add_button.configure(text="Click track to add…" if self.add_mode else "＋ Add point")
        self.status_var.set("Click the track grid to place a point." if self.add_mode else "Point placement cancelled.")

    def _add_loop(self):
        if len(self.points) < 3:
            self.status_var.set("Add at least three points before adding a loop.")
            return
        index = self.selected_index
        if index <= 0 or index >= len(self.points) - 1:
            candidates = [
                i for i, point in enumerate(self.points[1:-1], 1)
                if point[1] <= 92 and 20 <= point[0] <= 180
            ]
            index = min(candidates, key=lambda i: self.points[i][1]) if candidates else -1
        if index < 1:
            self.status_var.set("Select a low interior point to make room for a loop.")
            return
        x, y = self.points[index]
        loop = make_loop_points(x, y)
        self.points[index:index + 1] = loop
        self.selected_index = index + 3
        self.loop_count += 1
        self._invalidate_ride()
        self.status_var.set("Loop added. Drag its control points to reshape it.")
        self._render_all()

    def _remove_point(self):
        if self.selected_index < 0 or len(self.points) <= 2:
            self.status_var.set("Select a point first; at least two points are required.")
            return
        self.points.pop(self.selected_index)
        self.selected_index = min(self.selected_index, len(self.points) - 1)
        self._invalidate_ride()
        self.status_var.set("Selected point removed.")
        self._render_all()

    def _clear_track(self):
        self.points = []
        self.selected_index = -1
        self.loop_count = 0
        self._invalidate_ride()
        self.status_var.set("Track cleared. Use Add point to start a new design.")
        self._render_all()

    def _reset_track(self):
        self.points = default_track()
        self.selected_index = -1
        self.loop_count = 0
        self._invalidate_ride()
        self.status_var.set("Default coaster track restored.")
        self._render_all()

    def _invalidate_ride(self):
        self.ride = None
        self.ride_frame_index = 0
        self.stage = "ready"
        self._set_readouts(None)

    def _start_ride(self):
        if len(self.points) < 2:
            messagebox.showinfo("Track needed", "Add at least two control points before starting a ride.")
            return
        try:
            self.ride = simulate_ride(self.points)
        except ValueError as error:
            messagebox.showerror("Could not simulate ride", str(error))
            return
        self.ride_frame_index = 0
        self.stage = "lift"
        self.lift_started_at = int(self.tk.call("clock", "milliseconds"))
        release = self.ride.samples[self.ride.release_index]
        self.status_var.set(f"Lift hill pulling to release at {release.y:.0f} ft. Car releases from rest.")
        self._animate()

    def _animate(self):
        if not self.ride:
            return
        if self.stage == "lift":
            now = int(self.tk.call("clock", "milliseconds"))
            progress = min(1.0, (now - self.lift_started_at) / self.lift_duration_ms)
            index = int(progress * self.ride.release_index)
            self._draw_track_at_sample(index)
            self._draw_pov(sample_index=index, direction=1)
            if progress < 1.0:
                self.after(30, self._animate)
                return
            self.stage = "ride"
        if self.ride_frame_index < len(self.ride.frames) - 1:
            self.ride_frame_index = min(self.ride_frame_index + 4, len(self.ride.frames) - 1)
            frame = self.ride.frames[self.ride_frame_index]
            if frame.direction < 0:
                self.stage = "rollback"
            self._set_readouts(frame)
            self._draw_track()
            self._draw_pov(frame.sample_index, frame.direction)
            self._draw_chart()
            self.after(26, self._animate)
            return
        if self.ride.completed:
            self.stage = "complete"
            self.score_var.set(f"{self.ride.thrill_seconds:.1f}")
            self.status_var.set(
                f"Ride complete — {self.ride.thrill_seconds:.1f} seconds above 3 g. Safe within the displayed limits."
            )
        else:
            self.stage = "failed"
            self.score_var.set("—")
            self.status_var.set(self.ride.failure_reason or "Ride ended before the track was completed.")
        self._draw_track()
        self._draw_chart()
        self._draw_pov()

    def _draw_track_at_sample(self, sample_index):
        self._draw_track()
        if self.ride and self.ride.samples:
            sample = self.ride.samples[min(sample_index, len(self.ride.samples) - 1)]
            sx, sy = self._to_screen(sample.x, sample.y)
            self.track_canvas.create_oval(sx - 8, sy - 8, sx + 8, sy + 8, fill="#ffb24c", outline="#fff0d6", width=2)

    def _set_readouts(self, frame):
        if frame is None:
            self.speed_var.set("0.0")
            self.g_var.set("0.00")
            self.distance_var.set("0.0")
            self.score_var.set("—")
            return
        self.speed_var.set(f"{frame.speed_fps * SECONDS_PER_HOUR / FEET_PER_MILE:.1f}")
        self.g_var.set(f"{frame.vertical_g:.2f}")
        self.distance_var.set(f"{frame.distance_ft:.0f}")
        if self.ride and self.ride.completed:
            self.score_var.set(f"{self.ride.thrill_seconds:.1f}")
        else:
            self.score_var.set("—")

    def _draw_chart(self):
        canvas = self.chart
        canvas.delete("all")
        width = max(canvas.winfo_width(), 240)
        height = max(canvas.winfo_height(), 140)
        left, right, top, bottom = 38, width - 12, 14, height - 28
        canvas.create_text(10, 8, text="RIDE PROFILE", anchor="nw", fill=MUTED, font=("Segoe UI", 8, "bold"))
        canvas.create_line(left, top, left, bottom, fill="#3b4e64")
        canvas.create_line(left, bottom, right, bottom, fill="#3b4e64")
        for fraction in (0.25, 0.5, 0.75):
            y = top + fraction * (bottom - top)
            canvas.create_line(left, y, right, y, fill="#203044")
        if not self.ride or len(self.ride.frames) < 2:
            canvas.create_text((left + right) / 2, (top + bottom) / 2, text="Start a ride to plot speed and g-force", fill=MUTED, font=("Segoe UI", 8))
            return
        max_distance = max(frame.distance_ft for frame in self.ride.frames) or 1.0
        max_speed = max(frame.speed_fps * SECONDS_PER_HOUR / FEET_PER_MILE for frame in self.ride.frames) or 1.0
        max_g = max(4.0, max(abs(frame.vertical_g) for frame in self.ride.frames))
        speed_coords = []
        g_coords = []
        for frame in self.ride.frames:
            x = left + frame.distance_ft / max_distance * (right - left)
            speed = frame.speed_fps * SECONDS_PER_HOUR / FEET_PER_MILE
            y_speed = bottom - speed / max_speed * (bottom - top)
            y_g = bottom - (frame.vertical_g + max_g) / (2 * max_g) * (bottom - top)
            speed_coords.extend((x, y_speed))
            g_coords.extend((x, y_g))
        if len(speed_coords) >= 4:
            canvas.create_line(*speed_coords, fill=TEAL, width=2, smooth=True)
            canvas.create_line(*g_coords, fill=VIOLET, width=2, smooth=True)
        canvas.create_text(left, height - 12, text="0 ft", anchor="w", fill=MUTED, font=("Segoe UI", 7))
        canvas.create_text(right, height - 12, text=f"{max_distance:.0f} ft", anchor="e", fill=MUTED, font=("Segoe UI", 7))

    def _draw_pov(self, sample_index=None, direction=1):
        canvas = self.pov
        canvas.delete("all")
        width = max(canvas.winfo_width(), 220)
        height = max(canvas.winfo_height(), 140)
        horizon = height * 0.54
        canvas.create_rectangle(0, 0, width, horizon, fill="#75b9df", outline="")
        canvas.create_rectangle(0, horizon, width, height, fill="#527e55", outline="")
        canvas.create_polygon(
            0, horizon, width * 0.12, height * 0.24, width * 0.28, horizon,
            width * 0.42, height * 0.3, width * 0.62, horizon,
            width * 0.78, height * 0.27, width, horizon,
            fill="#8195a3", outline="",
        )
        canvas.create_oval(width * 0.78, 16, width * 0.88, 16 + width * 0.1, fill="#ffd47a", outline="")
        for index in range(7):
            x = width * (0.05 + index * 0.14)
            building_height = 10 + (index * 17 % 36)
            canvas.create_rectangle(x, horizon - building_height, x + 12, horizon, fill="#465a68", outline="")
        for x in (width * 0.12, width * 0.84):
            canvas.create_line(x, horizon + 8, x, horizon - 48, fill="#3b3426", width=3)
            for leaf in (-1, 0, 1):
                canvas.create_line(x, horizon - 48, x + leaf * 22, horizon - 54 - abs(leaf) * 2, fill="#327a48", width=4)
        canvas.create_text(10, 8, text="LOS ANGELES · RIDER VIEW", anchor="nw", fill="#f3f7ff", font=("Segoe UI", 8, "bold"))

        if not self.ride:
            canvas.create_line(width * 0.48, height, width * 0.45, horizon, fill="#d9e3ed", width=3)
            canvas.create_line(width * 0.52, height, width * 0.55, horizon, fill="#d9e3ed", width=3)
            return
        if sample_index is None:
            frame = self.ride.frames[min(self.ride_frame_index, len(self.ride.frames) - 1)]
            sample_index, direction = frame.sample_index, frame.direction
        current = self.ride.samples[sample_index]
        points = []
        for ahead in range(1, 90, 3):
            index = sample_index + ahead * direction
            if index < 0 or index >= len(self.ride.samples):
                break
            sample = self.ride.samples[index]
            forward = max(3.0, abs(sample.s - current.s))
            perspective = 260.0 / (forward + 12.0)
            lateral = sample.x - current.x
            sx = width / 2 + lateral * perspective * 0.9
            sy = horizon + 170.0 / (forward + 8.0) - (sample.y - current.y) * perspective * 0.65
            points.append((sx, sy))
        if len(points) > 1:
            for offset in (-7.0, 7.0):
                coords = []
                for sx, sy in points:
                    coords.extend((sx + offset * (1.0 + max(0.0, horizon - sy) / 35.0), sy))
                canvas.create_line(*coords, fill="#dce8f4", width=3)
            canvas.create_line(*[coord for point in points for coord in point], fill=ACCENT, width=2)

    def _render_all(self):
        self.summary_var.set(
            f"{len(self.points)} POINTS  ·  {self.loop_count} "
            f"{'LOOP' if self.loop_count == 1 else 'LOOPS'}"
        )
        self._draw_track()
        self._draw_chart()
        self._draw_pov()


def main():
    app = CoasterApp()
    app.mainloop()


if __name__ == "__main__":
    main()
