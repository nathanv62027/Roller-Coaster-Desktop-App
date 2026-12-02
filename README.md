# Roller Coaster Mania — Tkinter Desktop App

Design a coaster track, add loops, and simulate a ride in a native Tkinter window.

## Requirements

- Python 3.10 or newer
- Tkinter (included with most standard Python installations)

## Run

From this folder, start the app with:

```powershell
python app.py
```

## Controls

- Drag a control point to reshape the track.
- Choose **Add point**, then click the track grid to insert a point.
- Select a low interior point and choose **Add loop** to add an editable loop.
- Use **Remove selected**, **Clear**, or **Reset track** to edit the design.
- Choose **Start ride** to animate the lift and ride simulation.

The editor uses 10 feet per grid square. The simulation includes gravity,
rolling resistance (`μ = 0.01`), air drag (`k = 0.0005 ft⁻¹`), signed track
curvature, a speed/g-force readout, and a ride plot. The displayed safety
limits are ±1000 g. Completed safe rides receive a score equal to seconds
spent above 3 g.

This is an entertainment simulator, not an engineering design or real-world
safety certification.

## Validate

Run the focused calculation tests with:

```powershell
python -m unittest
```
