import csv
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from experiments.model import (
    FEATURE_NAMES,
    TEST_CLAUSES,
    TRAIN_CLAUSES,
    VALIDATION_CLAUSES,
)
from legal_rag.rerank import _load_bundle
from selenium_dpt_server import app

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"


class RerankerTests(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_rerank_queries_and_explanation(self):
        cases = [
            ("บ้านแฝดต้องมีเนื้อที่ดินแปลงย่อยเท่าไร", 9),
            ("ระบบท่อและรางระบายน้ำในโครงการ", 14),
            ("สวนและสนามเด็กเล่นต้องกันพื้นที่จากยอดจัดจำหน่ายเท่าไร", 34),
        ]
        for query, expected_clause in cases:
            with self.subTest(query=query):
                res = self.client.post(
                    "/api/v1/legal/rerank",
                    json={"query": query, "top_k": 3},
                )
                self.assertEqual(res.status_code, 200)
                data = res.json
                self.assertEqual(data["model_version"], "V3")
                self.assertEqual(data["candidate_count"], 34)
                self.assertIsNone(data["legal_eligibility"])
                self.assertEqual(len(data["results"]), 3)
                top_clauses = [r["clause"] for r in data["results"]]
                self.assertIn(expected_clause, top_clauses)
                first = data["results"][0]
                self.assertEqual(first["document_id"], "PT_SUBDIVISION_2552")
                self.assertTrue(first["pages"])
                self.assertEqual(len(first["explanation"]), 3)
                self.assertIn("score_delta", first["explanation"][0])

    def test_rerank_validation_and_http_errors(self):
        self.assertEqual(
            self.client.post("/api/v1/legal/rerank", json={"query": "ab"}).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/legal/rerank", json={"query": "ก" * 301}
            ).status_code,
            422,
        )
        for bad_k in (0, 6, True, "3"):
            self.assertEqual(
                self.client.post(
                    "/api/v1/legal/rerank",
                    json={"query": "ระบบระบายน้ำ", "top_k": bad_k},
                ).status_code,
                422,
            )
        self.assertEqual(
            self.client.post(
                "/api/v1/legal/rerank",
                json={"query": "ระบบระบายน้ำ", "extra": 1},
            ).status_code,
            422,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/legal/rerank", data="{", content_type="application/json"
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/legal/rerank", data="{}", content_type="text/plain"
            ).status_code,
            415,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/legal/rerank",
                data="x" * 16385,
                content_type="application/json",
            ).status_code,
            413,
        )

    def test_rerank_ui_page_and_missing_model(self):
        page = self.client.get("/experiments/rerank")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"/api/v1/legal/rerank", page.data)

        _load_bundle.cache_clear()
        try:
            with patch(
                "legal_rag.rerank.SELECTED_MODEL_PATH",
                ARTIFACTS / "nonexistent_selected.joblib",
            ):
                res = self.client.post(
                    "/api/v1/legal/rerank",
                    json={"query": "ระบบระบายน้ำ", "top_k": 3},
                )
                self.assertEqual(res.status_code, 503)
                self.assertEqual(res.json["error"], "MODEL_UNAVAILABLE")
        finally:
            _load_bundle.cache_clear()

    def test_split_isolation_and_artifacts(self):
        self.assertEqual(len(FEATURE_NAMES), 9)
        train_set, val_set, test_set = (
            set(TRAIN_CLAUSES),
            set(VALIDATION_CLAUSES),
            set(TEST_CLAUSES),
        )
        self.assertTrue(train_set.isdisjoint(val_set))
        self.assertTrue(train_set.isdisjoint(test_set))
        self.assertTrue(val_set.isdisjoint(test_set))
        self.assertEqual(len(train_set) + len(val_set) + len(test_set), 34)

        queries = json.loads((ARTIFACTS / "queries.json").read_text(encoding="utf-8"))
        self.assertEqual(len(queries), 68)
        with (ARTIFACTS / "pairs.csv").open(encoding="utf-8") as f:
            pairs = list(csv.DictReader(f))
        self.assertEqual(len(pairs), 1112)
        for p in pairs:
            cid = int(p["clause"])
            if p["split"] == "train":
                self.assertIn(cid, train_set)
            elif p["split"] == "validation":
                self.assertIn(cid, val_set)
            else:
                self.assertIn(cid, test_set)

        results = json.loads(
            (ARTIFACTS / "experiment_results.json").read_text(encoding="utf-8")
        )
        self.assertEqual(results["selected_model"], "V3")
        self.assertTrue((ARTIFACTS / "selected.joblib").is_file())
        self.assertTrue((ARTIFACTS / "experiment_tracking.html").is_file())


if __name__ == "__main__":
    unittest.main()
