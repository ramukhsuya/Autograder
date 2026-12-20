import json

with open("eval/results.json", encoding="utf-8") as f:
    details = json.load(f)["details"]

diffs = [x["ai_score"] - x["human_avg_10"] for x in details]
n = len(details)

print(f"Total samples : {n}")
print(f"Avg bias (AI - Human): {round(sum(diffs) / n, 2):+.2f} marks")
print(
    f"Too harsh : {sum(1 for d in diffs if d < 0)} | "
    f"Exact : {sum(1 for d in diffs if d == 0)} | "
    f"Too lenient : {sum(1 for d in diffs if d > 0)}"
)

bands = [
    ("Low (0-4) ", [x for x in details if x["human_avg_10"] <= 4]),
    ("Mid (5-7) ", [x for x in details if 5 <= x["human_avg_10"] <= 7]),
    ("High (8-10)", [x for x in details if x["human_avg_10"] >= 8]),
]
print("\nBias by human score band:")
for name, rows in bands:
    if rows:
        b_diffs = [x["ai_score"] - x["human_avg_10"] for x in rows]
        mae = sum(abs(d) for d in b_diffs) / len(rows)
        print(f"  {name} (n={len(rows):2d}): bias={sum(b_diffs)/len(rows):+.2f}, MAE={mae:.2f}")

def get_abs_error(row):
    return row["abs_error"]

print("\nTop 5 biggest misses:")
for x in sorted(details, key=get_abs_error, reverse=True)[:5]:
    diff = x["ai_score"] - x["human_avg_10"]
    print("-" * 60)
    print(f"id={x['id']} | Human={x['human_avg_10']} (me={x['human_me_10']}, other={x['human_other_10']}) | AI={x['ai_score']} ({diff:+d})")
    print(f"Q: {x['question']}")
    print(f"Model  : {x['model_answer']}")
    print(f"Student: {x['student_answer']}")