# Roller Coaster Mania

## Purpose

Roller Coaster Mania is a desktop coaster-design and ride-simulation app for
students and coaster fans. Users edit a track, run a simulated ride, and see
how speed, track curvature, and energy losses affect the ride. It is for
entertainment and learning, not real-world coaster engineering.

## Inputs

- Track control points are edited directly in the track canvas; users do not
  type coordinates.
- Drag a point to change its horizontal position and height. The editor grid
  uses 10 ft per small square.
- **Add point** inserts a point near the closest track segment. **Remove
  selected**, **Clear**, and **Reset track** change the current design.
- **Add loop** inserts an editable loop at a selected or eligible low interior
  point.
- **Start ride** runs the lift and simulation. The car starts from rest at the
  release point. Gravity, rolling resistance, air drag, and the safety limit
  use documented defaults rather than user-entered values.

## Calculations

Use feet, seconds, and gravitational acceleration `g = 32.2 ft/s²`.

- Track distance `s` is distance along the sampled spline, not horizontal
  editor distance. The editor horizontal axis represents layout position.
- Ideal no-loss speed at height `h`, released from height `h0`, is
  `v_ideal = sqrt(2 g (h0 - h))`. This is a reference calculation.
- Simulated speed accounts for elevation change, rolling resistance
  `μ = 0.01`, and air-drag coefficient `k = 0.0005 ft⁻¹`. For a forward
  sample step of length `Δs` and height change `Δh`, update speed using
  `v_next² = (v² - 2 g Δh - 2 μ g Δs) / (1 + 2 k Δs)`. A non-positive
  available energy means the car turns back.
- Estimate signed curvature `κ` from the sampled track. Rider vertical
  acceleration in g units is
  `n = cos(θ) + v² κ / g`, where `θ` is the track tangent angle. Curvature
  sign distinguishes opposite bend directions.
- Stop the ride when vertical g-force is below `-1000 g` or above `1000 g`.
  The limits themselves are allowed.
- A safe completed ride's thrill score is the elapsed time for which vertical
  g-force is strictly greater than `3 g`.

## Outputs

- Show the editable track on a grid with horizontal distance and height in
  feet, plus the point and loop counts.
- Animate the lift, car movement, and track ahead in a stylized sunny Los
  Angeles rider view.
- Show live speed in mph, vertical g-force in g, and distance traveled in ft.
- Plot ride speed and vertical g-force against distance traveled.
- Show the thrill score in seconds only for a safe completed ride.
- Mark a failure point on the track and show the reason for an unsafe g-force
  or a rollback.

## Look and feel

Use a single-window desktop interface with a dark navy background, bright
teal and lime accents, readable labels, and a colorful but not childish style.
Open with an example track already visible. Keep track editing, ride
readouts, the rider view, and the ride plot visible together on a desktop
screen. Use clear button labels and include a reminder that the simulation is
not engineering certification.

## Validation

- With `g = 32.2 ft/s²`, release height `h0 = 130 ft`, and current height
  `h = 30 ft`, the ideal no-loss speed is `80.2496 ft/s`, or about
  `54.7156 mph`.
- At that speed in a valley with radius `R = 60 ft`, the vertical g-force is
  `1 + v² / (g R) = 4.3333 g`.
- With losses disabled, calculated speed agrees with the ideal no-loss
  equation within rounding tolerance.
- On the same track and at the same sample, rolling resistance alone and air
  drag alone each reduce speed relative to no losses; enabling both does not
  increase speed relative to either individual loss.
- The default track completes within the displayed safety limits. A track
  with a loop can be edited and simulated; an unsafe ride stops at the first
  sampled point beyond the safety limits and receives no score.
- The automated calculation checks are in `test_app.py` and run with
  `python -m unittest`.

## Out of scope

- The app does not calculate structural loads, certify a coaster, or guarantee
  real-world rider safety.
- It does not verify that a track is buildable or suitable for construction.
- The scenery is illustrative; the app is not a photorealistic 3D simulator.

## Platform

Desktop application built with Python's standard-library Tkinter GUI toolkit.
Start it from the project folder with `python app.py`.
