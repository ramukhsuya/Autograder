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

CSV_PATH = os.path.join(os.path.dirname(__file__), "mohler_dataset_edited.csv")
OUT_PATH = os.path.join(os.path.dirname(__file__), "results.json")

SAMPLE_SIZE = 25      # Keep small for fast runs & free-tier rate limits
RANDOM_SEED = 42      # Frozen seed so every prompt change tests the exact same rows
MAX_SCORE = 10


def load_clean_rows(path):
    rows = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for r in csv.DictReader(f):
            ans = (r.get("student_answer") or "").strip()
            # Filter out Excel corruption like '#NAME?' and empty answers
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
                "human_avg_10": int(round(avg * 2)),      # 0-5 -> 0-10 int
                "human_me_10": int(round(me * 2)),
                "human_other_10": int(round(other * 2)),
            })
    return rows


def stratified_sample(rows, n, seed=42):
    """Sample across low (0-4), mid (5-7), and high (8-10) bands so QWK has real spread."""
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


def main():
    all_rows = load_clean_rows(CSV_PATH)
    sample = stratified_sample(all_rows, SAMPLE_SIZE, RANDOM_SEED)
    print(f"Loaded {len(all_rows)} clean rows. Evaluating {len(sample)} stratified samples...\n")

    human_scores = []
    ai_scores = []
    human_me = []
    human_other = []
    details = []

    for idx, item in enumerate(sample, 1):
        try:
            result = grade_submission(
                item["question"],
                item["model_answer"],
                item["student_answer"],
            )
            # Works whether grade_submission returns a dict or a Pydantic model
            ai_score = result["score"] if isinstance(result, dict) else result.score
            ai_score = int(round(float(ai_score)))
        except Exception as e:
            print(f"[{idx}/{len(sample)}] ERROR on id={item['id']}: {e}")
            continue

        h = item["human_avg_10"]
        human_scores.append(h)
        ai_scores.append(ai_score)
        human_me.append(item["human_me_10"])
        human_other.append(item["human_other_10"])

        diff = ai_score - h
        print(f"[{idx:02d}/{len(sample)}] id={item['id']} | Human={h:2d} | AI={ai_score:2d} | Diff={diff:+d}")

        details.append({
            **item,
            "ai_score": ai_score,
            "abs_error": abs(diff),
        })

        # Small pause to stay gentle on Gemini API rate limits
        time.sleep(1.5)

    n = len(human_scores)
    qwk = cohen_kappa_score(human_scores, ai_scores, weights="quadratic", labels=list(range(MAX_SCORE + 1)))
    human_qwk = cohen_kappa_score(human_me, human_other, weights="quadratic", labels=list(range(MAX_SCORE + 1)))
    mae = sum(abs(h - a) for h, a in zip(human_scores, ai_scores)) / n
    within_1 = sum(1 for h, a in zip(human_scores, ai_scores) if abs(h - a) <= 1) / n * 100

    summary = {
        "n_evaluated": n,
        "ai_vs_human_qwk": round(qwk, 4),
        "human_vs_human_qwk": round(human_qwk, 4),
        "mae": round(mae, 4),
        "within_1_point_pct": round(within_1, 2),
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "details": details}, f, indent=2)

    print("\n=== EVALUATION SUMMARY (0-10 scale) ===")
    print(f"Samples evaluated : {n}")
    print(f"QWK (AI vs Human) : {summary['ai_vs_human_qwk']}")
    print(f"QWK (Human-Human) : {summary['human_vs_human_qwk']}  (professor baseline)")
    print(f"MAE               : {summary['mae']} marks")
    print(f"±1-Point Agree    : {summary['within_1_point_pct']}%")
    print(f"Saved details to  : {OUT_PATH}")


if __name__ == "__main__":
    main()