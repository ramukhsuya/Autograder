import csv
import json
import os
import random
import sys
import time
from dotenv import load_dotenv
from sklearn.metrics import cohen_kappa_score

load_dotenv()

# Allow importing utils.grader from project root
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.grader import grade_submission

BASE_DIR = os.path.dirname(__file__)
CSV_PATH = os.path.join(BASE_DIR, "mohler_dataset_edited.csv")
DEV_RESULTS_PATH = os.path.join(BASE_DIR, "results.json")
OUT_PATH = os.path.join(BASE_DIR, "results_test_100.json")

DEV_SAMPLE_SIZE = 25
DEV_SEED = 42

TEST_SAMPLE_SIZE = 100
TEST_SEED = 100
MAX_SCORE = 10
SLEEP_SECONDS = 2.0
MAX_RETRIES = 3


def row_key(item):
    """Unique key per row (Mohler 'id' is per-question, not per-student)."""
    return (item["id"], item["student_answer"])


def load_clean_rows(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            ans = (r.get("student_answer") or "").strip()
            if not ans or ans.startswith("#"):
                continue
            try:
                avg = float(r["score_avg"])
                me = float(r["score_me"])
                other = float(r["score_other"])
            except (ValueError, KeyError):
                continue

            rows.append({
                "id": r["id"],
                "question": f"{r['question'].strip()} ({MAX_SCORE} marks)",
                "model_answer": r["desired_answer"].strip(),
                "student_answer": ans,
                "human_avg_10": int(round(avg * 2)),
                "human_me_10": int(round(me * 2)),
                "human_other_10": int(round(other * 2)),
            })
    return rows


def stratified_sample(rows, n, seed=42):
    """Sample across low (0-4), mid (5-7), and high (8-10) bands."""
    rng = random.Random(seed)
    low = [r for r in rows if r["human_avg_10"] <= 4]
    mid = [r for r in rows if 5 <= r["human_avg_10"] <= 7]
    high = [r for r in rows if r["human_avg_10"] >= 8]

    for bucket in (low, mid, high):
        rng.shuffle(bucket)

    per_band = n // 3
    sample = low[:per_band] + mid[:per_band] + high[: n - 2 * per_band]
    rng.shuffle(sample)
    return sample


def get_dev_keys(all_rows):
    """Get exact keys from the original 25-sample dev run."""
    if os.path.exists(DEV_RESULTS_PATH):
        with open(DEV_RESULTS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        details = data.get("details", [])
        if details:
            return {row_key(item) for item in details}

    # Fallback: reconstruct the exact dev split using the original seed
    dev_sample = stratified_sample(all_rows, DEV_SAMPLE_SIZE, DEV_SEED)
    return {row_key(item) for item in dev_sample}


def grade_with_retry(question, model_answer, student_answer):
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            result = grade_submission(question, model_answer, student_answer)
            ai_score = result["score"] if isinstance(result, dict) else result.score
            return int(round(float(ai_score)))
        except Exception as e:
            if attempt == MAX_RETRIES:
                raise e
            wait = 5 * attempt
            print(f"  Retry {attempt}/{MAX_RETRIES} after error: {e} (waiting {wait}s)")
            time.sleep(wait)


def compute_summary(details):
    human_scores = [d["human_avg_10"] for d in details]
    ai_scores = [d["ai_score"] for d in details]
    human_me = [d["human_me_10"] for d in details]
    human_other = [d["human_other_10"] for d in details]
    n = len(details)

    qwk = cohen_kappa_score(human_scores, ai_scores, weights="quadratic", labels=list(range(MAX_SCORE + 1)))
    human_qwk = cohen_kappa_score(human_me, human_other, weights="quadratic", labels=list(range(MAX_SCORE + 1)))
    mae = sum(abs(h - a) for h, a in zip(human_scores, ai_scores)) / n
    within_1 = sum(1 for h, a in zip(human_scores, ai_scores) if abs(h - a) <= 1) / n * 100

    return {
        "n_evaluated": n,
        "ai_vs_human_qwk": round(qwk, 4),
        "human_vs_human_qwk": round(human_qwk, 4),
        "mae": round(mae, 4),
        "within_1_point_pct": round(within_1, 2),
    }


def main():
    all_rows = load_clean_rows(CSV_PATH)
    dev_keys = get_dev_keys(all_rows)

    # Filter out the 25 dev rows
    remaining_rows = [r for r in all_rows if row_key(r) not in dev_keys]
    test_sample = stratified_sample(remaining_rows, TEST_SAMPLE_SIZE, TEST_SEED)

    # Resume support if OUT_PATH already has partial progress
    details = []
    done_keys = set()
    if os.path.exists(OUT_PATH):
        with open(OUT_PATH, encoding="utf-8") as f:
            existing = json.load(f)
            details = existing.get("details", [])
            done_keys = {row_key(d) for d in details}

    print(
        f"Loaded {len(all_rows)} clean rows | Excluded {len(dev_keys)} dev rows | "
        f"Testing on {len(test_sample)} unseen stratified samples ({len(done_keys)} already done)...\n"
    )

    for idx, item in enumerate(test_sample, 1):
        if row_key(item) in done_keys:
            continue

        try:
            ai_score = grade_with_retry(
                item["question"],
                item["model_answer"],
                item["student_answer"],
            )
        except Exception as e:
            print(f"[{idx:03d}/{len(test_sample)}] ERROR on id={item['id']}: {e}")
            continue

        h = item["human_avg_10"]
        diff = ai_score - h
        print(f"[{idx:03d}/{len(test_sample)}] id={item['id']} | Human={h:2d} | AI={ai_score:2d} | Diff={diff:+d}")

        details.append({
            **item,
            "ai_score": ai_score,
            "abs_error": abs(diff),
        })

        # Checkpoint after every sample
        summary = compute_summary(details)
        with open(OUT_PATH, "w", encoding="utf-8") as f:
            json.dump({"summary": summary, "details": details}, f, indent=2)

        time.sleep(SLEEP_SECONDS)

    summary = compute_summary(details)
    print("\n=== HELD-OUT TEST SUMMARY (0-10 scale) ===")
    print(f"Samples evaluated : {summary['n_evaluated']}")
    print(f"QWK (AI vs Human) : {summary['ai_vs_human_qwk']}")
    print(f"QWK (Human-Human) : {summary['human_vs_human_qwk']}  (inter-grader agreement)")
    print(f"MAE               : {summary['mae']} marks")
    print(f"±1-Point Agree    : {summary['within_1_point_pct']}%")
    print(f"Saved details to  : {OUT_PATH}")


if __name__ == "__main__":
    main()