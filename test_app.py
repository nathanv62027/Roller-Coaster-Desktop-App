import math
import unittest

from app import (
    TrackSample,
    default_track,
    ideal_speed_ft_s,
    make_loop_points,
    sample_track,
    simulate_ride,
    vertical_g,
)


class SimulationTests(unittest.TestCase):
    def test_ideal_speed_validation(self):
        speed = ideal_speed_ft_s(130.0, 30.0)
        self.assertAlmostEqual(speed, 80.2496, places=3)
        self.assertAlmostEqual(speed * 3600 / 5280, 54.7156, places=3)

    def test_valley_g_force_validation(self):
        speed = ideal_speed_ft_s(130.0, 30.0)
        sample = TrackSample(0.0, 0.0, 0.0, 1 / 60.0, 0.0)
        self.assertAlmostEqual(vertical_g(sample, speed), 4.3333, places=3)

    def test_losses_reduce_speed_on_same_track(self):
        points = default_track()
        no_losses = simulate_ride(points, rolling=0.0, drag=0.0)
        rolling_only = simulate_ride(points, rolling=0.01, drag=0.0)
        drag_only = simulate_ride(points, rolling=0.0, drag=0.0005)
        both = simulate_ride(points, rolling=0.01, drag=0.0005)
        index = min(no_losses.release_index + 80, len(no_losses.samples) - 1)

        def speed_at(result, sample_index):
            matching = [frame.speed_fps for frame in result.frames if frame.sample_index == sample_index]
            return matching[0] if matching else 0.0

        ideal = speed_at(no_losses, index)
        rolling = speed_at(rolling_only, index)
        drag = speed_at(drag_only, index)
        combined = speed_at(both, index)
        self.assertGreater(ideal, rolling)
        self.assertGreater(ideal, drag)
        self.assertLessEqual(combined, min(rolling, drag))

    def test_sampled_track_has_distance_and_curvature(self):
        samples = sample_track(default_track())
        self.assertGreater(samples[-1].s, 100.0)
        self.assertTrue(all(math.isfinite(sample.curvature) for sample in samples))

    def test_added_loop_is_simulatable(self):
        points = default_track()
        index = next(i for i, point in enumerate(points) if point == (165.0, 9.0))
        loop = make_loop_points(*points[index])
        ride = simulate_ride(points[:index] + loop + points[index + 1:])
        self.assertTrue(ride.completed, ride.failure_reason)


if __name__ == "__main__":
    unittest.main()
