"""Compare three fits and one retrain round.

Model A is fit on the 3,200 agreed human labels.
Model B is fit only on the other 2,092 comments. Those rows have no agreed
human label, so their training labels are predictions.
Model C is fit on all 5,292 comments: the agreed human label on the 3,200
and the same predictions on the other 2,092.
The retrain replaces the 2,092 labels with model C's new predictions and
fits B and C again. Model A stays the human-label fit.
Agreement between predictions is not a held-out test score.
"""

import json

import pandas as pd

from load_final_annotation import TASKS, load_final_annotation, read_workbook
from update_labeled_3500 import RAW, ROOT, WORKING, fit_task, record_key, stored_key

RUN = "20261202_agreement"
OUT = ROOT / "outputs/06_results_predictions" / RUN


def load_frames():
    book = read_workbook()
    agree_cols = [f"agree_{task}" for task in TASKS]
    agree = book[agree_cols].apply(lambda column: column.astype(str).str.strip().str.lower().eq("yes"))
    reason = book["disagreement_reason"].astype(str).str.strip().ne("")
    row_disagreement = (~agree).any(axis=1)
    if not row_disagreement.equals(reason):
        raise SystemExit("disagreement_reason does not match the agree columns")
    ann = load_final_annotation()
    raw = pd.read_csv(RAW, dtype=str, keep_default_na=False)
    working = pd.read_csv(WORKING, dtype=str, keep_default_na=False)
    raw["join_key"] = record_key(raw)
    raw["record_key"] = stored_key(raw)
    ann["join_key"] = record_key(ann)
    ann["record_key"] = ann["join_key"].map(raw.drop_duplicates("join_key").set_index("join_key")["record_key"])
    flags = book[["annotation_id"]].copy()
    flags["agreed_all_four"] = ~row_disagreement.to_numpy()
    ann = ann.merge(flags, on="annotation_id", how="left")
    agreed = ann.loc[ann["agreed_all_four"]].reset_index(drop=True)
    text = working.set_index("record_key")["comment_whitespace_normalized"].astype(str)
    corpus = raw[["record_key"]].copy()
    corpus["model_text"] = corpus["record_key"].map(text)
    agreed["model_text"] = agreed["record_key"].map(text)
    if len(agreed) != 3200 or len(corpus) != 5292:
        raise SystemExit("Expected 3,200 agreed rows and 5,292 corpus rows.")
    if agreed["model_text"].isna().any() or corpus["model_text"].isna().any():
        raise SystemExit("A row has no working text.")
    return agreed, corpus


def same_count(left, right):
    same = pd.Series(left).astype(str).to_numpy() == pd.Series(right).astype(str).to_numpy()
    return int(same.sum()), float(same.mean())


def main():
    agreed, corpus = load_frames()
    selected = json.loads((ROOT / "outputs/05_model_development" / RUN / "selected_models.json").read_text(encoding="utf-8"))
    winners = {task: selected["tasks"][task]["model"] for task in TASKS}
    agreed_keys = set(agreed["record_key"])
    other = ~corpus["record_key"].isin(agreed_keys)
    if int(other.sum()) != 2092:
        raise SystemExit("The complement of the agreed rows is not 2,092.")
    saved_a = pd.read_csv(OUT / "corpus_predictions.csv", dtype=str, keep_default_na=False)
    saved_c = pd.read_csv(OUT / "full_corpus_fit_predictions.csv", dtype=str, keep_default_na=False)

    rows = []
    pred_out = corpus[["record_key"]].copy()
    pred_out["group"] = other.map({True: "other_2092", False: "agreed_3200"}).to_numpy()
    for task in TASKS:
        winner = winners[task]
        y_human = agreed[task].astype(str)
        pred_a = fit_task(winner, agreed["model_text"], y_human, corpus["model_text"], None, None)
        saved_match, _ = same_count(pred_a, saved_a.set_index("record_key").loc[corpus["record_key"], f"pred_{task}"])
        if saved_match != 5292:
            raise SystemExit(f"{task} model A does not match the saved 3,200 refit.")
        pseudo = pd.Series(pred_a, index=corpus["record_key"]).loc[corpus.loc[other, "record_key"]]
        print(task, "pseudo classes", pseudo.value_counts().to_dict(), flush=True)
        pred_b = fit_task(winner, corpus.loc[other, "model_text"], pseudo.astype(str), corpus["model_text"], None, None)
        y_all = pd.Series(pred_a, index=corpus["record_key"])
        y_all.loc[agreed["record_key"].to_numpy()] = y_human.to_numpy()
        y_all = y_all.loc[corpus["record_key"]].astype(str)
        pred_c = fit_task(winner, corpus["model_text"], y_all, corpus["model_text"], None, None)
        saved_c_match, _ = same_count(pred_c, saved_c.set_index("record_key").loc[corpus["record_key"], f"pred_{task}"])
        if saved_c_match != 5292:
            raise SystemExit(f"{task} model C does not match the saved 5,292 fit.")

        pred_b2 = fit_task(
            winner,
            corpus.loc[other, "model_text"],
            pd.Series(pred_c, index=corpus["record_key"]).loc[corpus.loc[other, "record_key"]].astype(str),
            corpus["model_text"],
            None,
            None,
        )
        y_retrain = pd.Series(pred_c, index=corpus["record_key"])
        y_retrain.loc[agreed["record_key"].to_numpy()] = y_human.to_numpy()
        y_retrain = y_retrain.loc[corpus["record_key"]].astype(str)
        pred_c2 = fit_task(winner, corpus["model_text"], y_retrain, corpus["model_text"], None, None)

        pred_out[f"a_{task}"] = pred_a
        pred_out[f"b_{task}"] = pred_b
        pred_out[f"c_{task}"] = pred_c
        pred_out[f"b_retrain_{task}"] = pred_b2
        pred_out[f"c_retrain_{task}"] = pred_c2
        for round_name, left_name, left, right_name, right in (
            ("first", "model_3200", pred_a, "model_2092", pred_b),
            ("first", "model_3200", pred_a, "model_5292", pred_c),
            ("first", "model_2092", pred_b, "model_5292", pred_c),
            ("retrain", "model_3200", pred_a, "model_2092", pred_b2),
            ("retrain", "model_3200", pred_a, "model_5292", pred_c2),
            ("retrain", "model_2092", pred_b2, "model_5292", pred_c2),
        ):
            for group, mask in (
                ("all_5292", pd.Series(True, index=corpus.index)),
                ("agreed_3200", ~other),
                ("other_2092", other),
            ):
                n_same, share = same_count(pd.Series(left)[mask.to_numpy()], pd.Series(right)[mask.to_numpy()])
                rows.append({
                    "task": task,
                    "model": winner,
                    "round": round_name,
                    "left": left_name,
                    "right": right_name,
                    "group": group,
                    "n_same": n_same,
                    "n_rows": int(mask.sum()),
                    "share_same": share,
                })
        three_first = (
            (pd.Series(pred_a).astype(str) == pd.Series(pred_b).astype(str))
            & (pd.Series(pred_a).astype(str) == pd.Series(pred_c).astype(str))
        )
        three_second = (
            (pd.Series(pred_a).astype(str) == pd.Series(pred_b2).astype(str))
            & (pd.Series(pred_a).astype(str) == pd.Series(pred_c2).astype(str))
        )
        for round_name, same in (("first", three_first), ("retrain", three_second)):
            for group, mask in (
                ("all_5292", pd.Series(True, index=corpus.index)),
                ("agreed_3200", ~other),
                ("other_2092", other),
            ):
                n_same = int(same.to_numpy()[mask.to_numpy()].sum())
                n_rows = int(mask.sum())
                rows.append({
                    "task": task,
                    "model": winner,
                    "round": round_name,
                    "left": "all_three",
                    "right": "all_three",
                    "group": group,
                    "n_same": n_same,
                    "n_rows": n_rows,
                    "share_same": n_same / n_rows,
                })
        print(task, "first all three", int(three_first.sum()), "retrain all three", int(three_second.sum()), flush=True)

    table = pd.DataFrame(rows)
    table.to_csv(OUT / "three_training_comparison.csv", index=False)
    pred_out.to_csv(OUT / "three_training_predictions.csv", index=False)
    (OUT / "three_training_note.json").write_text(json.dumps({
        "model_3200": "Fit on the 3,200 agreed human labels, then applied to all 5,292 comments.",
        "model_2092": "Fit only on the other 2,092 comments. Their labels are predictions from the 3,200 model, not human labels.",
        "model_5292": "Fit on all 5,292 comments. The 3,200 keep the agreed human label. The other 2,092 use a prediction.",
        "retrain": "The 2,092 labels are replaced by the first 5,292 model's predictions. Models B and C are fit again. Model A is not refit.",
        "not_a_test": "Equal predictions are not a macro-F1 score and are not ground truth.",
        "human_labels_on_2092": 0,
    }, indent=2), encoding="utf-8")
    view = table.loc[table["group"].eq("all_5292") & table["left"].eq("all_three"), ["task", "round", "n_same", "n_rows", "share_same"]]
    print(view.to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
