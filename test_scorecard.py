"""Regression checks for the scorecard and its CLI."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scorecard import compare, main

FIXTURE = Path(__file__).with_name("replay_fixture.json")


class ScorecardTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))

    def test_fixture_metrics(self):
        result = compare(self.fixture, k=3)
        self.assertEqual(result["query_count"], 3)
        self.assertAlmostEqual(result["baseline"]["recall_at_k"], 5 / 6)
        self.assertAlmostEqual(result["baseline"]["mrr_at_k"], 11 / 18)
        self.assertEqual(result["candidate"]["recall_at_k"], 1.0)
        self.assertAlmostEqual(result["candidate"]["mrr_at_k"], 5 / 6)
        self.assertEqual(result["regressed_query_ids"], [])

    def test_duplicate_file_does_not_increase_recall_or_free_slots(self):
        report = compare(self.fixture, k=2)
        cache = report["queries"][1]
        self.assertEqual(cache["baseline"]["recall_at_k"], 0.5)
        self.assertEqual(cache["baseline"]["hits"], [
            {"file_path": "src/cache_key.py", "rank": 1}
        ])
        self.assertEqual(cache["candidate"]["recall_at_k"], 1.0)
        self.assertIsNone(report["queries"][0]["baseline"]["first_relevant_rank"])

    def test_nonzero_offset_rejected(self):
        self.fixture["queries"][0]["candidate"]["offset"] = 2
        with self.assertRaisesRegex(ValueError, "must start at rank 1"):
            compare(self.fixture, k=3)

    def test_failed_search_is_invalid_input(self):
        self.fixture["queries"][0]["candidate"]["success"] = False
        with self.assertRaisesRegex(ValueError, "must be a successful search response"):
            compare(self.fixture, k=3)

    def test_cli_flags_regression_when_average_still_improves(self):
        case = self.fixture["queries"][2]
        case["baseline"]["results"] = [{"file_path": "src/csv_reader.py"}]
        case["candidate"]["results"] = [
            {"file_path": "src/helpers.py"}, {"file_path": "src/csv_reader.py"}
        ]
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "regression.json"
            file.write_text(json.dumps(self.fixture), encoding="utf-8")
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(main([str(file), "--k", "3"]), 1)
        report = json.loads(stdout.getvalue())
        self.assertEqual(report["regressed_query_ids"], ["csv-header"])
        self.assertGreater(
            report["candidate"]["mrr_at_k"], report["baseline"]["mrr_at_k"]
        )


if __name__ == "__main__":
    unittest.main()
