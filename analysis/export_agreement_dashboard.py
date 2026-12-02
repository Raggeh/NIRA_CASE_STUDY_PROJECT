"""Build the dashboard tables that depend on the 3,200-row training run.

Reads saved predictions. Does not refit a model.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "outputs/06_results_predictions/20261202_agreement"
PREP = ROOT / "outputs/01_data_preparation/20261125_final"
TOPIC = ROOT / "outputs/04_topic_modeling/20261125_final"
EVENT = ROOT / "outputs/07_events_timeline/20261125_final"
OUT_EVENT = ROOT / "outputs/07_events_timeline/20261202_agreement"
TASKS = ["policy_relevance", "feedback_type", "topic", "sentiment"]
SEED = 42


def redact(text):
    import re
    phone = re.compile(r"(?i)(?:\+?252[\s\-]?\d[\d\s\-]{6,}\d|\btell\s*:\s*\+?\d[\d\s\-]+|\b\d{10,15}\b)")
    return phone.sub("[PHONE REDACTED]", str(text))


def main():
    predictions = pd.read_csv(RUN / "corpus_predictions.csv", dtype=str)
    agreed_ids = set(pd.read_csv(RUN.parent.parent / "03_annotation/20261202_agreement/excluded_disagreement_ids.csv", dtype=str)["annotation_id"])
    linked = pd.read_csv(PREP / "annotation_linked.csv", dtype=str)
    agreed = linked.loc[~linked["annotation_id"].isin(agreed_ids)].set_index("record_key")
    if len(agreed) != 3200:
        raise SystemExit(f"agreed rows {len(agreed)}")
    working = pd.read_csv(PREP / "raw_corpus_working.csv", dtype=str)
    text = working.set_index("record_key")["comment_whitespace_normalized"].astype(str)
    topics = pd.read_csv(TOPIC / "topic_assignments.csv", dtype=str).set_index("record_key")
    terms = pd.read_csv(TOPIC / "selected_topic_terms.csv", dtype=str).set_index("topic_id")["top_terms"]
    periods = pd.read_csv(EVENT / "posts_by_event_period.csv", dtype=str).set_index("post_id")["event_period"]

    pred = predictions.copy()
    pred["event_period"] = pred["post_id"].map(periods)
    if pred["event_period"].isna().any():
        raise SystemExit("A prediction has no event period.")
    shares = []
    for period_name, part in pred.groupby("event_period"):
        for task in TASKS:
            counts = part[f"pred_{task}"].astype(str).value_counts()
            for label, count in counts.items():
                shares.append({
                    "event_period": period_name,
                    "task": task,
                    "label": label,
                    "n": int(count),
                    "denominator": int(len(part)),
                    "share": float(count) / float(len(part)),
                    "label_source": "refit prediction on the 3,200 agreed rows, not a manual label and not an effect of the event",
                })
    OUT_EVENT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(shares).to_csv(OUT_EVENT / "predicted_label_shares_by_event_period.csv", index=False)

    rng = np.random.RandomState(SEED)
    agreed_keys = predictions.loc[predictions["training_label"].eq("True"), "record_key"].to_numpy()
    other_keys = predictions.loc[predictions["training_label"].eq("False"), "record_key"].to_numpy()
    picked = list(rng.choice(agreed_keys, 10, replace=False))
    picked += list(rng.choice(other_keys, 10, replace=False))
    remaining = predictions.loc[~predictions["record_key"].isin(picked), "record_key"].to_numpy()
    picked += list(rng.choice(remaining, 10, replace=False))
    groups = (["annotated_manual_vs_predicted"] * 10) + (["unlabeled_raw_with_prediction"] * 10) + (["additional_predicted_comments"] * 10)
    by_key = predictions.set_index("record_key")
    rows = []
    for key, group in zip(picked, groups):
        row = by_key.loc[key]
        manual = agreed.loc[key] if key in agreed.index else None
        topic_id = str(topics.loc[key, "topic_id"])
        rows.append({
            "record_key": key,
            "post_id": row["post_id"],
            "is_annotated": bool(row["training_label"] == "True"),
            "sample_group": group,
            **{f"pred_{task}": row[f"pred_{task}"] for task in TASKS},
            **{f"manual_{task}": "" if manual is None else manual[task] for task in TASKS},
            "excerpt": redact(text.loc[key])[:240],
            "unsupervised_topic_id": topic_id,
            "unsupervised_topic_terms": "" if topic_id not in terms.index else terms.loc[topic_id],
        })
    sample = pd.DataFrame(rows)
    if len(sample) != 30 or sample["record_key"].nunique() != 30:
        raise SystemExit("Sample is not 30 unique comments.")
    sample.to_csv(RUN / "comment_comparison_sample.csv", index=False)
    (RUN / "sample_overlap.json").write_text(json.dumps({
        "unique_record_keys": 30,
        "overlap_between_samples": 0,
        "note": "Ten agreed comments, ten comments without an agreed training label, and ten further comments. The third group is not a separate dataset.",
    }, indent=2), encoding="utf-8")
    print("shares", len(shares), "sample", len(sample))


if __name__ == "__main__":
    main()
