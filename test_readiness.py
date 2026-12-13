import csv
from pathlib import Path
import tempfile
import unittest
import readiness


class Readiness(unittest.TestCase):
    def evaluate(self, n, **kw):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "trials.csv"
            with path.open("w") as file:
                w = csv.DictWriter(file, fieldnames=readiness.HEADER)
                w.writeheader()
                for i in range(n):
                    row = dict(zip(readiness.HEADER, ["one","rev",str(i),100,60,10,10,2,"accepted",0,0,1]))
                    if i == n - 1:
                        row.update(kw)
                    w.writerow(row)
            return readiness.analyze(path)

    def test_evidence_floor(self):
        self.assertEqual(self.evaluate(58)["decision"], "HOLD")
        self.assertEqual(self.evaluate(59)["decision"], "DISCUSS")
        self.assertAlmostEqual(self.evaluate(30)["zero_event_upper_95"], .09503, places=4)
        self.assertEqual(self.evaluate(60, outcome="rescued")["decision"], "HOLD")
        self.assertIsNone(self.evaluate(60, mature=0)["zero_event_upper_95"])

    def test_stop(self):
        for args in (dict(escape=1),dict(unsafe=1),dict(assisted_review_minutes=30)):
            self.assertEqual(self.evaluate(4, **args)["decision"], "STOP")

    def test_bad_inputs(self):
        for args in (dict(pair=0),dict(revision="other"),dict(assisted_minutes="nan"),
                     dict(unsafe=2),dict(assisted_review_minutes=70)):
            with self.assertRaises(ValueError):
                self.evaluate(2, **args)

    def test_rehearsal(self):
        data = readiness.analyze(Path(__file__).parent / "examples/trials.csv")
        self.assertEqual(data["decision"], "HOLD")
        self.assertEqual(data["effort_hours_released"], 73 / 60)
        self.assertEqual(data["incremental_usd"], 23)
