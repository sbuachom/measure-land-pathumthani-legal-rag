"""Train, evaluate, and log V1/V2/V3 clause rerankers on PT_SUBDIVISION_2552.

Usage:
    python -m experiments.train
"""
from __future__ import annotations

import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from .model import (
    FEATURE_NAMES,
    TARGET_DOC_ID,
    build_feature_matrix,
    fit_vectorizers,
    load_clause_records,
    model_definitions,
    ablation_explanation,
    predict_scores,
    split_for_clause,
)

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = ROOT / "artifacts"

CLAUSE_QUERIES: dict[int, list[str]] = {
    7: [
        "หลักฐานประกอบการขออนุญาตจัดสรรที่ดินและวิธีปรับปรุงพื้นที่ดิน",
        "เงื่อนไขการอนุญาตแหล่งรองรับน้ำทิ้งและรายงานผลกระทบสิ่งแวดล้อม",
    ],
    8: [
        "ขนาดโครงการจัดสรรที่ดินขนาดเล็ก กลาง ใหญ่ กี่แปลงและกี่ไร่",
        "การแบ่งขนาดโครงการจัดสรรที่ดินเพื่อที่อยู่อาศัยและพาณิชยกรรม",
    ],
    9: [
        "บ้านแฝดต้องมีเนื้อที่ดินแปลงย่อยเท่าไร",
        "ขนาดเนื้อที่ดินและความกว้างต่ำสุดของบ้านเดี่ยวและบ้านแถว",
    ],
    10: [
        "ระยะห่างของตัวอาคารจากเขตที่ดินและการเว้นช่องว่างระหว่างแปลง",
        "กฎหมายควบคุมอาคารเรื่องระยะร่นระหว่างแปลงที่ดินจัดสรร",
    ],
    11: [
        "ห้ามแบ่งแปลงที่ดินเป็นแนวตะเข็บหรือเศษเสี้ยว",
        "ข้อห้ามการแบ่งแปลงที่ดินที่มีรูปร่างไม่สามารถใช้ประโยชน์ได้",
    ],
    12: [
        "เกณฑ์เฉลี่ยเนื้อที่ 100 ตารางวาต่อ 1 แปลงสำหรับคำนวณสาธารณูปโภค",
        "กรณีจัดสรรบ้านแฝดและบ้านแถวรวมกันเกินร้อยละ 50 ของพื้นที่จัดจำหน่าย",
    ],
    13: [
        "การกำจัดขยะมูลฝอยและสิ่งปฏิกูลในโครงการจัดสรรที่ดิน",
        "ข้อบัญญัติท้องถิ่นเรื่องการจัดการขยะในบริเวณจัดสรร",
    ],
    14: [
        "ระบบท่อและรางระบายน้ำในโครงการ",
        "ความลาดเอียงและขนาดเส้นผ่าศูนย์กลางท่อระบายน้ำและบ่อพัก",
    ],
    15: [
        "ระบบบำบัดน้ำเสียกลางและบ่อตรวจคุณภาพน้ำทิ้ง",
        "มาตรฐานค่าน้ำทิ้งและการจัดสรรตั้งแต่ 300 แปลงขึ้นไป",
    ],
    16: [
        "ความกว้างหน้าที่ดินแปลงย่อยที่ติดถนนทางเข้าออกรถยนต์",
        "ทางเดินเท้ายกระดับคันหินและทางราดรถยนต์เข้าออกแปลงย่อย",
    ],
    17: [
        "ความกว้างเขตทางและผิวจราจรของถนนตามจำนวนแปลงย่อย",
        "ขนาดถนนและเกาะกลางถนนโครงการขนาดตั้งแต่ 500 แปลงขึ้นไป",
    ],
    18: [
        "ถนนทางเข้าออกโครงการที่บรรจบกับทางหลวงแผ่นดินหรือถนนภาระจำยอม",
        "เงื่อนไขความกว้างผิวจราจรของทางภาระจำยอมที่บรรจบทางสาธารณประโยชน์",
    ],
    19: [
        "ความยาวถนนแต่ละสายจากทางแยกหนึ่งถึงอีกทางแยกหนึ่งไม่เกินกี่เมตร",
        "ข้อกำหนดความยาวแนวตรงของถนนในโครงการจัดสรร",
    ],
    20: [
        "ถนนปลายตันต้องจัดให้มีที่กลับรถทุกระยะกี่เมตร",
        "มาตรฐานวงเวียนและที่กลับรถรูปตัวที ตัวแอล ตัววาย",
    ],
    21: [
        "ที่จอดรถระหว่างผิวจราจรกับทางเท้ากว้างไม่น้อยกว่า 2.50 เมตร",
        "การจัดที่จอดรถหน้าอาคารพาณิชย์และปากทางเข้าออกโครงการ",
    ],
    22: [
        "การจัดให้มีทางเดินและทางเท้าสำหรับคนเดินริมถนนเข้าออกแปลงย่อย",
        "ข้อกำหนดทางเท้าสำหรับผู้เดินในโครงการจัดสรรที่อยู่อาศัย",
    ],
    23: [
        "ระดับความสูงของหลังถนนและวัสดุผิวจราจรคอนกรีตเสริมเหล็ก",
        "มาตรฐานการบดอัดชั้นวัสดุพื้นทางและระดับถนนให้สอดคล้องระบบระบายน้ำ",
    ],
    24: [
        "ความลาดชันของผิวจราจรสูงสุดและมุมทางเลี้ยว",
        "ข้อกำหนดมุมป้านเมื่อทางเลี้ยวห่างกันน้อยกว่า 37 เมตร",
    ],
    25: [
        "การปาดมุมถนนที่ปากทางเขตทางต่ำกว่า 12 เมตร",
        "ข้อกำหนดการปาดมุมถนนเมื่อมุมปากทางเล็กกว่า 90 องศา",
    ],
    26: [
        "สะพานคอนกรีตเสริมเหล็กข้ามลำรางสาธารณประโยชน์",
        "การใช้สะพานท่อหรือท่อลอดเมื่อลำรางสาธารณประโยชน์กว้างต่ำกว่า 3 เมตร",
    ],
    27: [
        "การติดตั้งป้ายสัญญาณจราจรและอุปกรณ์สะท้อนแสงที่เกาะกลางและทางแยก",
        "อุปกรณ์สะท้อนแสงไฟตรงวงเวียน ร่อง หรือสันนูนขวางถนน",
    ],
    28: [
        "ระบบไฟส่องสว่างและหัวดับเพลิงตามมาตรฐานการประปา",
        "ข้อกำหนดการติดตั้งหัวดับเพลิงและแสงสว่างในโครงการจัดสรร",
    ],
    29: [
        "อำนาจคณะกรรมการจัดสรรที่ดินจังหวัดปทุมธานีในการสั่งปรับเปลี่ยนแบบถนน",
        "การปรับเปลี่ยนขนาดเขตทาง ทิศทางเดินรถ และองค์ประกอบถนนโดยคณะกรรมการ",
    ],
    30: [
        "การจัดให้มีระบบไฟฟ้าตามแบบแปลนแผนผังที่ได้รับความเห็นชอบ",
        "การดำเนินการระบบไฟฟ้าในโครงการจัดสรรที่ดิน",
    ],
    31: [
        "ระบบประปาส่วนภูมิภาค นครหลวง และกรณีอยู่นอกเขตบริการประปา",
        "การใช้น้ำบาดาลหรือน้ำผิวดินผลิตน้ำประปาและสัมปทานการจัดจำหน่ายน้ำ",
    ],
    32: [
        "การแสดงแผนบริการระบบโทรศัพท์ต่อคณะกรรมการจัดสรรที่ดิน",
        "ข้อกำหนดกรณีผู้จัดสรรที่ดินจัดให้มีบริการโทรศัพท์แก่ผู้ซื้อ",
    ],
    33: [
        "การใช้ประโยชน์ที่ดินภายในเขตผังเมืองรวมตามกฎหมายผังเมือง",
        "ข้อกำหนดเกี่ยวกับการใช้ประโยชน์ที่ดินในเขตผังเมืองรวม",
    ],
    34: [
        "สวนและสนามเด็กเล่นต้องกันพื้นที่จากยอดจัดจำหน่ายเท่าไร",
        "ข้อกำหนดการจัดทำสวน สนามกีฬา และห้ามแบ่งแยกแปลงย่อยต่ำกว่า 1 ไร่",
    ],
    35: [
        "การจัดสรรขนาดใหญ่ต้องกันพื้นที่ตั้งโรงเรียนอนุบาลเนื้อที่เท่าไร",
        "จำนวนที่ตั้งโรงเรียนอนุบาลเพิ่มทุก 500 แปลงหรือ 100 ไร่",
    ],
    36: [
        "การให้บริการรักษาความปลอดภัยของชุมชนในโครงการจัดสรร",
        "การแสดงแผนการรักษาความปลอดภัยต่อคณะกรรมการจัดสรรที่ดิน",
    ],
    37: [
        "การจัดให้มีสโมสรหรือสระว่ายน้ำและค่าบำรุงรักษา",
        "วิธีดำเนินงานและเรียกเก็บค่าใช้บริการสโมสรและสระว่ายน้ำ",
    ],
    38: [
        "ขนาดที่ดินและพื้นที่ใช้สอยสำนักงานนิติบุคคลหมู่บ้านจัดสรร",
        "การจัดตั้งนิติบุคคลหมู่บ้านจัดสรรบนที่ดินเปล่าหรืออาคารสโมสร",
    ],
    39: [
        "การโอนที่ดินสำนักงานนิติบุคคลหมู่บ้านจัดสรรเป็นสาธารณูปโภค",
        "การถือกรรมสิทธิ์รวมในที่ดินเนื้อที่ไม่น้อยกว่า 20 ตารางวาของนิติบุคคล",
    ],
    40: [
        "การอำนวยความสะดวกเอกสารและบัญชีรายชื่อผู้ซื้อในการประชุมจัดตั้งนิติบุคคล",
        "หน้าที่ผู้จัดสรรที่ดินในการประชุมจัดตั้งนิติบุคคลหมู่บ้านจัดสรร",
    ],
}


def build_queries_and_pairs() -> tuple[list[dict], list[dict]]:
    """Construct the 68 queries and 1,112 split-isolated (query, clause, label) pairs."""
    queries: list[dict] = []
    pairs: list[dict] = []
    split_clauses: dict[str, list[int]] = {"train": [], "validation": [], "test": []}
    for cid in sorted(CLAUSE_QUERIES):
        split_clauses[split_for_clause(cid)].append(cid)

    qid = 1
    for cid in sorted(CLAUSE_QUERIES):
        split = split_for_clause(cid)
        pool = split_clauses[split]
        for q_text in CLAUSE_QUERIES[cid]:
            q_code = f"Q{qid:03d}"
            queries.append(
                {
                    "query_id": q_code,
                    "query": q_text,
                    "gold_clause": cid,
                    "split": split,
                }
            )
            for candidate_cid in pool:
                pairs.append(
                    {
                        "split": split,
                        "query_id": q_code,
                        "query": q_text,
                        "gold_clause": cid,
                        "clause": candidate_cid,
                        "label": 1 if candidate_cid == cid else 0,
                    }
                )
            qid += 1
    return queries, pairs


def evaluate_split(
    bundle: dict,
    X: np.ndarray,
    y: np.ndarray,
    pairs: list[dict],
) -> dict:
    """Compute classification + ranking metrics on a split without touching other splits."""
    t0 = time.perf_counter()
    probs = predict_scores(bundle, X)
    predict_ms = (time.perf_counter() - t0) * 1000.0
    preds = (probs >= 0.5).astype(int)

    precision = float(precision_score(y, preds, zero_division=0))
    recall = float(recall_score(y, preds, zero_division=0))
    f1 = float(f1_score(y, preds, zero_division=0))
    cm = confusion_matrix(y, preds, labels=[0, 1]).tolist()

    by_query: dict[str, list[tuple[float, int, int]]] = {}
    for pair, score in zip(pairs, probs):
        by_query.setdefault(pair["query_id"], []).append(
            (float(score), int(pair["clause"]), int(pair["label"]))
        )

    reciprocal_ranks: list[float] = []
    r1_hits = 0
    r3_hits = 0
    per_query: list[dict] = []
    for q_id, items in sorted(by_query.items()):
        ranked = sorted(items, key=lambda x: (-x[0], x[1]))
        gold_rank = next(
            idx + 1 for idx, (_, _, lbl) in enumerate(ranked) if lbl == 1
        )
        reciprocal_ranks.append(1.0 / gold_rank)
        if gold_rank == 1:
            r1_hits += 1
        if gold_rank <= 3:
            r3_hits += 1
        per_query.append(
            {
                "query_id": q_id,
                "gold_clause": next(c for _, c, lbl in items if lbl == 1),
                "gold_rank": gold_rank,
                "top_clauses": [c for _, c, _ in ranked[:3]],
                "top_scores": [round(s, 4) for s, _, _ in ranked[:3]],
            }
        )

    n_queries = max(1, len(by_query))
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "mrr": round(float(np.mean(reciprocal_ranks)), 4),
        "recall_at_1": round(r1_hits / n_queries, 4),
        "recall_at_3": round(r3_hits / n_queries, 4),
        "confusion_matrix": cm,
        "predict_batch_ms": round(predict_ms, 3),
        "per_query": per_query,
    }


def permutation_importance_f1(
    bundle: dict,
    X_test: np.ndarray,
    y_test: np.ndarray,
    repeats: int = 20,
    seed: int = 42,
) -> list[dict]:
    """Measure F1 decrease when shuffling each active feature on held-out test pairs."""
    rng = np.random.default_rng(seed)
    base_preds = (predict_scores(bundle, X_test) >= 0.5).astype(int)
    base_f1 = float(f1_score(y_test, base_preds, zero_division=0))

    rows: list[dict] = []
    for feat_idx in bundle["feature_indices"]:
        drops: list[float] = []
        for _ in range(repeats):
            X_perm = X_test.copy()
            X_perm[:, feat_idx] = rng.permutation(X_perm[:, feat_idx])
            perm_preds = (predict_scores(bundle, X_perm) >= 0.5).astype(int)
            drops.append(base_f1 - float(f1_score(y_test, perm_preds, zero_division=0)))
        rows.append(
            {
                "feature": FEATURE_NAMES[feat_idx],
                "mean_f1_decrease": round(float(np.mean(drops)), 4),
                "std_f1_decrease": round(float(np.std(drops)), 4),
            }
        )
    rows.sort(key=lambda r: (-r["mean_f1_decrease"], r["feature"]))
    return rows


def render_tracking_html(results: dict) -> str:
    """Generate a standalone local HTML experiment tracking dashboard."""
    rows_html = []
    for run in results["runs"]:
        v = run["validation"]
        t = run["test"]
        badge = " (SELECTED)" if run["name"] == results["selected_model"] else ""
        rows_html.append(
            f"<tr><td><strong>{run['name']}{badge}</strong></td>"
            f"<td>{run['feature_count']}</td>"
            f"<td>{v['mrr']:.3f}</td><td>{v['f1']:.3f}</td>"
            f"<td>{t['precision']:.3f}</td><td>{t['recall']:.3f}</td>"
            f"<td>{t['f1']:.3f}</td><td>{t['recall_at_1']:.3f}</td>"
            f"<td>{t['mrr']:.3f}</td><td>{run['train_ms']:.2f}</td>"
            f"<td>{t['predict_batch_ms']:.2f}</td><td>{run['bundle_kb']:.1f}</td></tr>"
        )
    imp_html = "".join(
        f"<li><code>{x['feature']}</code>: {x['mean_f1_decrease']:.3f} +/- {x['std_f1_decrease']:.3f}</li>"
        for x in results["permutation_importance"]
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Legal Reranker Experiment Tracker</title>
<style>
body {{ font-family: system-ui, sans-serif; margin: 24px; color: #0f172a; }}
table {{ border-collapse: collapse; width: 100%; margin: 16px 0; }}
th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; font-size: 14px; }}
th {{ background: #f1f5f9; }}
.note {{ background: #fefce8; border: 1px solid #fde047; padding: 10px 14px; border-radius: 6px; }}
</style>
</head>
<body>
<h1>Legal Reranker Experiment Tracking</h1>
<p class="note"><strong>Scope:</strong> {TARGET_DOC_ID} clauses 7-40 ({results['dataset']['total_queries']} queries, {results['dataset']['total_pairs']} pairs). Relevance score only; not legal eligibility.</p>
<p><strong>Selected Model:</strong> {results['selected_model']} | <strong>Selection Criterion:</strong> (Validation MRR, Validation F1, -feature_count)</p>
<table>
<thead>
<tr><th>Version</th><th>Features</th><th>Val MRR</th><th>Val F1</th><th>Test P</th><th>Test R</th><th>Test F1</th><th>R@1</th><th>Test MRR</th><th>Train ms</th><th>Batch ms</th><th>Bundle KB</th></tr>
</thead>
<tbody>
{''.join(rows_html)}
</tbody>
</table>
<h2>Permutation Importance ({results['selected_model']}, Test 72 pairs, 20 repeats)</h2>
<ul>{imp_html}</ul>
</body>
</html>
"""


def train_and_save() -> dict:
    """Run the end-to-end training pipeline and persist all artifacts."""
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    clause_records = load_clause_records()
    queries, pairs = build_queries_and_pairs()

    (ARTIFACTS_DIR / "queries.json").write_text(
        json.dumps(queries, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (ARTIFACTS_DIR / "pairs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f, fieldnames=["split", "query_id", "query", "gold_clause", "clause", "label"]
        )
        writer.writeheader()
        writer.writerows(pairs)

    train_texts = [
        rec["feature_text"]
        for rec in clause_records.values()
        if rec["split"] == "train"
    ] + [q["query"] for q in queries if q["split"] == "train"]
    vectorizers = fit_vectorizers(train_texts)

    split_pairs = {
        sp: [p for p in pairs if p["split"] == sp]
        for sp in ("train", "validation", "test")
    }
    split_xy = {
        sp: build_feature_matrix(split_pairs[sp], clause_records, vectorizers)
        for sp in ("train", "validation", "test")
    }
    X_train, y_train = split_xy["train"]
    train_medians = np.median(X_train, axis=0).tolist()

    runs: list[dict] = []
    bundles: dict[str, dict] = {}
    for name, (idx, estimator) in model_definitions().items():
        t0 = time.perf_counter()
        estimator.fit(X_train[:, idx], y_train)
        train_ms = (time.perf_counter() - t0) * 1000.0

        bundle = {
            "version": name,
            "doc_id": TARGET_DOC_ID,
            "feature_names": FEATURE_NAMES,
            "feature_indices": idx,
            "vectorizers": vectorizers,
            "estimator": estimator,
            "train_medians": train_medians,
        }
        v_path = ARTIFACTS_DIR / f"{name}.joblib"
        joblib.dump(bundle, v_path, compress=3)
        bundle_kb = v_path.stat().st_size / 1024.0

        val_metrics = evaluate_split(
            bundle, split_xy["validation"][0], split_xy["validation"][1], split_pairs["validation"]
        )
        test_metrics = evaluate_split(
            bundle, split_xy["test"][0], split_xy["test"][1], split_pairs["test"]
        )
        runs.append(
            {
                "name": name,
                "feature_count": len(idx),
                "train_ms": round(train_ms, 3),
                "bundle_kb": round(bundle_kb, 2),
                "validation": val_metrics,
                "test": test_metrics,
            }
        )
        bundles[name] = bundle

    selected_run = max(
        runs,
        key=lambda r: (
            r["validation"]["mrr"],
            r["validation"]["f1"],
            -r["feature_count"],
        ),
    )
    selected_name = selected_run["name"]
    selected_bundle = bundles[selected_name]
    joblib.dump(selected_bundle, ARTIFACTS_DIR / "selected.joblib", compress=3)

    X_test, y_test = split_xy["test"]
    perm_imp = permutation_importance_f1(selected_bundle, X_test, y_test)

    # Diagnostic fairness slices across test topics
    physical_clauses = {9, 14, 18, 24}
    community_clauses = {34, 36}
    per_q = selected_run["test"]["per_query"]
    phys_hits = [1 if q["gold_rank"] == 1 else 0 for q in per_q if q["gold_clause"] in physical_clauses]
    comm_hits = [1 if q["gold_rank"] == 1 else 0 for q in per_q if q["gold_clause"] in community_clauses]
    phys_r1 = float(np.mean(phys_hits)) if phys_hits else 0.0
    comm_r1 = float(np.mean(comm_hits)) if comm_hits else 0.0

    # Local ablation examples on held-out test queries
    example_targets = [
        "บ้านแฝดต้องมีเนื้อที่ดินแปลงย่อยเท่าไร",
        "ระบบท่อและรางระบายน้ำในโครงการ",
        "สวนและสนามเด็กเล่นต้องกันพื้นที่จากยอดจัดจำหน่ายเท่าไร",
    ]
    examples: list[dict] = []
    for q_text in example_targets:
        q_pairs = [p for p in split_pairs["test"] if p["query"] == q_text]
        X_q, _ = build_feature_matrix(q_pairs, clause_records, vectorizers)
        scores = predict_scores(selected_bundle, X_q)
        ranked = sorted(
            zip(scores, q_pairs, X_q), key=lambda item: (-float(item[0]), int(item[1]["clause"]))
        )
        top_score, top_pair, top_row = ranked[0]
        top_cid = int(top_pair["clause"])
        examples.append(
            {
                "query": q_text,
                "expected_clause": int(top_pair["gold_clause"]),
                "predicted_clause": top_cid,
                "rank": 1,
                "score": round(float(top_score), 4),
                "pages": clause_records[top_cid]["pages"],
                "ablation": ablation_explanation(selected_bundle, top_row, top_k=3),
            }
        )

    lengths = [len(rec["text"]) for rec in clause_records.values()]
    results = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope": f"{TARGET_DOC_ID} clauses 7-40",
        "dataset": {
            "total_clauses": len(clause_records),
            "total_queries": len(queries),
            "total_pairs": len(pairs),
            "positive_pairs": sum(int(p["label"]) for p in pairs),
            "negative_pairs": sum(1 - int(p["label"]) for p in pairs),
            "clause_char_min": min(lengths),
            "clause_char_mean": round(float(np.mean(lengths)), 1),
            "clause_char_max": max(lengths),
            "splits": {
                sp: {
                    "clauses": len({p["clause"] for p in split_pairs[sp]}),
                    "queries": len({p["query_id"] for p in split_pairs[sp]}),
                    "pairs": len(split_pairs[sp]),
                    "positives": sum(int(p["label"]) for p in split_pairs[sp]),
                }
                for sp in ("train", "validation", "test")
            },
        },
        "selected_model": selected_name,
        "runs": runs,
        "permutation_importance": perm_imp,
        "fairness_slices": {
            "physical_infrastructure": {"n": len(phys_hits), "recall_at_1": round(phys_r1, 4)},
            "community_services": {"n": len(comm_hits), "recall_at_1": round(comm_r1, 4)},
            "abs_diff": round(abs(phys_r1 - comm_r1), 4),
        },
        "examples": examples,
    }
    (ARTIFACTS_DIR / "experiment_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (ARTIFACTS_DIR / "experiment_tracking.html").write_text(
        render_tracking_html(results), encoding="utf-8"
    )
    return results


if __name__ == "__main__":
    summary = train_and_save()
    print(
        json.dumps(
            {
                "selected_model": summary["selected_model"],
                "dataset": summary["dataset"]["splits"],
                "runs": [
                    {
                        "name": r["name"],
                        "val_mrr": r["validation"]["mrr"],
                        "val_f1": r["validation"]["f1"],
                        "test_f1": r["test"]["f1"],
                        "test_r1": r["test"]["recall_at_1"],
                    }
                    for r in summary["runs"]
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
