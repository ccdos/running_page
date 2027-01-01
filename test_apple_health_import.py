"""Offline checks for the Apple Health route importer."""

import tempfile
import unittest
from pathlib import Path

from run_page import apple_health_import as importer


class ProvinceTests(unittest.TestCase):
    def test_workouts_with_and_without_gps(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "route.gpx").write_text(
                '<gpx xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                '<trkpt lat="31.23" lon="121.47"/><trkpt lat="31.24" lon="121.48"/>'
                '</trkseg></trk></gpx>', encoding="utf-8"
            )
            export = root / "export.xml"
            export.write_text(
                "".join(
                    f'<Workout workoutActivityType="HKWorkoutActivityTypeWalking" '
                    f'startDate="2026-01-0{day} 08:00:00 +0800" '
                    f'endDate="2026-01-0{day} 08:10:00 +0800">\n'
                    f'{route}\n</Workout>\n'
                    for day, route in enumerate([
                        '<WorkoutRoute><FileReference path="/workout-routes/route.gpx"/></WorkoutRoute>',
                        "",
                    ], 1)
                ), encoding="utf-8"
            )
            walk, indoor = importer.parse_workouts(export, "", root)
            self.assertEqual(walk["location_country"], "上海市")
            self.assertTrue(walk["summary_polyline"])
            self.assertIsNone(indoor["location_country"])

    def test_majority_and_unknown(self):
        shanghai = (31.23, 121.47, None)
        beijing = (39.91, 116.4, None)
        abroad = (48.86, 2.35, None)
        self.assertEqual(importer.route_province([shanghai, beijing, beijing]), "北京市")
        self.assertIsNone(importer.route_province([shanghai, abroad, beijing]))
        self.assertIsNone(importer.route_province([abroad, abroad]))
        self.assertIsNone(importer.route_province([]))
        self.assertIsNone(importer.route_province([shanghai]))


if __name__ == "__main__":
    unittest.main()
