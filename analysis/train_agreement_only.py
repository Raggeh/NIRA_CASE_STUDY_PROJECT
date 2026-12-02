"""Train on comments where both annotators agreed, then apply that model to all 5,292.

Rows with any task disagreement stay in the original workbook. They are not
training labels. Kappa is not recomputed. The 5,292 fit uses the agreed human
label on agreed rows and the agreement-model prediction on every other row.
That full-corpus fit is not a held-out test.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

from load_final_annotation import TASKS, read_workbook, load_final_annotation
from supervised import CLASSICAL_MODEL_NAMES, EMBEDDING_MODEL_NAME
from update_labeled_3500 import EMB, RAW, ROOT, SEED, WORKING, fit_task, record_key, score_labels, stored_key

RUN = "20261202_agreement"


def main():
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
    if len(raw) != 5292 or raw["record_key"].nunique() != 5292:
        raise SystemExit("Raw file is not 5,292 unique comments.")
    ann["record_key"] = ann["join_key"].map(raw.drop_duplicates("join_key").set_index("join_key")["record_key"])
    flags = book[["annotation_id"]].copy()
    flags["agreed_all_four"] = ~row_disagreement.to_numpy()
    for task in TASKS:
        flags[f"disagree_{task}"] = ~agree[f"agree_{task}"].to_numpy()
    ann = ann.merge(flags, on="annotation_id", how="left")
    if ann["agreed_all_four"].isna().any():
        raise SystemExit("An annotation id has no agreement flag.")

    agreed = ann.loc[ann["agreed_all_four"]].reset_index(drop=True)
    excluded = ann.loc[~ann["agreed_all_four"]].reset_index(drop=True)
    print("annotated", len(ann), "agreed", len(agreed), "excluded", len(excluded), flush=True)
    for task in TASKS:
        print("disagree_cells", task, int(ann[f"disagree_{task}"].sum()), flush=True)
        counts = agreed[task].astype(str).value_counts()
        print(task, counts.to_dict(), flush=True)
        if int(counts.min()) < 8:
            raise SystemExit(f"{task} class {counts.index[-1]} has {int(counts.min())} agreed rows, too few to stratify")

    text = working.set_index("record_key")["comment_whitespace_normalized"].astype(str)
    post_id = working.set_index("record_key")["post_id"].astype(str)
    embeddings = np.load(EMB)
    if len(embeddings) != len(working):
        raise SystemExit("Embedding rows do not match the working corpus.")
    emb_by_key = {key: embeddings[i] for i, key in enumerate(working["record_key"].astype(str))}
    agreed["model_text"] = agreed["record_key"].map(text)
    if agreed["model_text"].isna().any():
        raise SystemExit("An agreed row has no working text.")

    corpus = raw.copy()
    corpus["model_text"] = corpus["record_key"].map(text)
    corpus["post_id"] = corpus["record_key"].map(post_id)
    agreed_keys = set(agreed["record_key"])
    corpus["training_label"] = corpus["record_key"].isin(agreed_keys)
    if corpus["model_text"].isna().any():
        raise SystemExit("A corpus row has no working text.")

    sup = ROOT / "outputs/05_model_development" / RUN
    pred = ROOT / "outputs/06_results_predictions" / RUN
    ann_out = ROOT / "outputs/03_annotation" / RUN
    for folder in (sup, pred, ann_out):
        folder.mkdir(parents=True, exist_ok=True)

    excluded_out = excluded[["annotation_id"] + [f"disagree_{task}" for task in TASKS]].copy()
    excluded_out.to_csv(ann_out / "excluded_disagreement_ids.csv", index=False)

    validation_rows = []
    test_rows = []
    split_rows = []
    reports = {}
    selected = {}
    winners = {}
    for task in TASKS:
        y = agreed[task].astype(str)
        labels = sorted(y.unique())
        index = np.arange(len(agreed))
        trainval_index, test_index = train_test_split(index, test_size=0.20, random_state=SEED, stratify=y)
        train_index, val_index = train_test_split(
            trainval_index, test_size=0.125, random_state=SEED, stratify=y.iloc[trainval_index]
        )
        for part_name, part_index in (("train", train_index), ("validation", val_index), ("test", test_index)):
            present = set(y.iloc[part_index])
            if present != set(labels):
                raise SystemExit(f"{task} {part_name} is missing a class")
            split_rows.append({"task": task, "split": part_name, "n_rows": int(len(part_index))})
        x_train = agreed.loc[train_index, "model_text"]
        x_val = agreed.loc[val_index, "model_text"]
        y_train = y.iloc[train_index]
        y_val = y.iloc[val_index]
        emb_train = np.vstack([emb_by_key[key] for key in agreed.loc[train_index, "record_key"]])
        emb_val = np.vstack([emb_by_key[key] for key in agreed.loc[val_index, "record_key"]])
        task_scores = []
        for model_name in CLASSICAL_MODEL_NAMES + [EMBEDDING_MODEL_NAME]:
            pred_val = fit_task(model_name, x_train, y_train, x_val, emb_train, emb_val)
            scored = score_labels(y_val, pred_val, labels)
            task_scores.append({"task": task, "model": model_name, **scored})
            print(task, model_name, round(scored["macro_f1"], 4), flush=True)
        score_frame = pd.DataFrame(task_scores).sort_values(
            ["macro_f1", "weighted_f1", "model"], ascending=[False, False, True]
        ).reset_index(drop=True)
        validation_rows.extend(score_frame.to_dict("records"))
        winner_name = score_frame.loc[0, "model"]
        winners[task] = winner_name
        x_test = agreed.loc[test_index, "model_text"]
        emb_test = np.vstack([emb_by_key[key] for key in agreed.loc[test_index, "record_key"]])
        y_test_pred = fit_task(winner_name, x_train, y_train, x_test, emb_train, emb_test)
        held_out = score_labels(y.iloc[test_index], y_test_pred, labels)
        test_rows.append({
            "task": task,
            "selected_model": winner_name,
            "validation_macro_f1": float(score_frame.loc[0, "macro_f1"]),
            "validation_weighted_f1": float(score_frame.loc[0, "weighted_f1"]),
            "test_macro_f1": held_out["macro_f1"],
            "test_weighted_f1": held_out["weighted_f1"],
            "test_accuracy": held_out["accuracy"],
            "test_used_for_selection": False,
            "training_rows": int(len(agreed)),
            "excluded_disagreement_rows": int(len(excluded)),
        })
        matrix = confusion_matrix(y.iloc[test_index], y_test_pred, labels=labels)
        pd.DataFrame(matrix, index=labels, columns=labels).to_csv(sup / f"test_confusion_{task}.csv")
        reports[task] = classification_report(
            y.iloc[test_index], y_test_pred, labels=labels, output_dict=True, zero_division=0
        )
        selected[task] = {
            "model": winner_name,
            "validation_macro_f1": float(score_frame.loc[0, "macro_f1"]),
            "test_macro_f1": held_out["macro_f1"],
            "n_classes": len(labels),
            "classes": labels,
        }
        print("SELECTED", task, winner_name, round(held_out["macro_f1"], 4), flush=True)

    pd.DataFrame(validation_rows).to_csv(sup / "validation_scores.csv", index=False)
    pd.DataFrame(test_rows).to_csv(sup / "heldout_test_scores.csv", index=False)
    pd.DataFrame(split_rows).to_csv(sup / "split_sizes.csv", index=False)
    (sup / "heldout_classification_reports.json").write_text(json.dumps(reports), encoding="utf-8")
    (sup / "selected_models.json").write_text(json.dumps({
        "seed": SEED,
        "split": "stratified 70 percent train, 10 percent validation, 20 percent test",
        "selection_metric": "validation macro-F1",
        "test_used_for_selection": False,
        "annotation_rows": 3500,
        "training_rows": int(len(agreed)),
        "excluded_disagreement_rows": int(len(excluded)),
        "exclusion_rule": "A comment is excluded when the two annotators disagree on any of the four tasks.",
        "labeled_rows": int(len(agreed)),
        "model_text": "comment_whitespace_normalized from the raw working corpus",
        "embedding_model": "paraphrase-multilingual-MiniLM-L12-v2",
        "language_limitation": "Embedding scores do not establish that the multilingual model understands Somali.",
        "tasks": selected,
    }, indent=2), encoding="utf-8")

    refit_rows = []
    distribution = []
    pred_frame = corpus[["record_key", "post_id", "training_label"]].copy()
    source_row = working.set_index("record_key")["source_row"].astype(str)
    pred_frame.insert(0, "source_row", pred_frame["record_key"].map(source_row))
    full_frame = pred_frame.copy()
    emb_corpus = np.vstack([emb_by_key[key] for key in corpus["record_key"]])
    emb_agreed = np.vstack([emb_by_key[key] for key in agreed["record_key"]])
    for task in TASKS:
        labels = sorted(agreed[task].astype(str).unique())
        winner_name = winners[task]
        y_all = agreed[task].astype(str)
        pred_on_agreed = fit_task(winner_name, agreed["model_text"], y_all, agreed["model_text"], emb_agreed, emb_agreed)
        pred_corpus = fit_task(winner_name, agreed["model_text"], y_all, corpus["model_text"], emb_agreed, emb_corpus)
        agreement = score_labels(y_all, pred_on_agreed, labels)
        test_row = next(row for row in test_rows if row["task"] == task)
        refit_rows.append({
            "task": task,
            "selected_model": winner_name,
            "heldout_test_macro_f1": test_row["test_macro_f1"],
            "refit_agreement_macro_f1": agreement["macro_f1"],
            "refit_agreement_accuracy": agreement["accuracy"],
            "training_rows": int(len(agreed)),
            "note": "Refit on the agreed rows only, then applied to all 5,292 comments. The refit figure is not a held-out test.",
        })
        pred_frame[f"pred_{task}"] = pred_corpus
        for scope, series, denom in (
            ("manual_agreed", y_all, len(y_all)),
            ("refit_prediction_on_agreed", pd.Series(pred_on_agreed), len(y_all)),
            ("refit_prediction_on_all_comments", pd.Series(pred_corpus), len(pred_corpus)),
        ):
            counts = pd.Series(series).astype(str).value_counts()
            for label, count in counts.items():
                distribution.append({
                    "task": task,
                    "scope": scope,
                    "label": label,
                    "n": int(count),
                    "denominator": int(denom),
                    "share": float(count) / float(denom),
                })
        print("REFIT", task, round(agreement["macro_f1"], 4), flush=True)

        outside = ~corpus["training_label"].to_numpy()
        full_y = pd.Series(pred_corpus, index=corpus["record_key"].to_numpy())
        full_y.loc[agreed["record_key"].to_numpy()] = y_all.to_numpy()
        full_y = full_y.loc[corpus["record_key"].to_numpy()].reset_index(drop=True)
        if full_y.astype(str).str.strip().eq("").any() or full_y.isna().any():
            raise SystemExit(f"{task} full-corpus label is empty")
        full_pred = fit_task(winner_name, corpus["model_text"], full_y, corpus["model_text"], emb_corpus, emb_corpus)
        full_frame[f"pred_{task}"] = full_pred
        full_frame[f"train_source_{task}"] = np.where(outside, "model_prediction", "agreed_human_label")
        print("FULL5292", task, int(outside.sum()), flush=True)

    pd.DataFrame(refit_rows).to_csv(pred / "refit_agreement.csv", index=False)
    pred_frame.to_csv(pred / "corpus_predictions.csv", index=False)
    full_frame.to_csv(pred / "full_corpus_fit_predictions.csv", index=False)
    pd.DataFrame(distribution).to_csv(pred / "label_distribution_comparison.csv", index=False)
    (pred / "training_design.json").write_text(json.dumps({
        "annotation_file": "Annotation Dataset/NIRA_Project_Final_Annotation.xlsx",
        "annotation_file_unchanged": True,
        "annotation_rows": 3500,
        "agreed_training_rows": int(len(agreed)),
        "excluded_disagreement_rows": int(len(excluded)),
        "corpus_rows": 5292,
        "rows_with_a_prediction": 5292,
        "human_training_labels": "agreed rows only",
        "full_corpus_fit": "All 5,292 rows are in this second fit. Agreed rows keep the human label. Every other row uses the prediction from the agreed-row refit. This fit is not a held-out test.",
        "kappa_unchanged": "Cohen kappa stays the figure computed on all 3,500 rows. Agreed-only training does not make kappa 1.0.",
    }, indent=2), encoding="utf-8")
    print("wrote", RUN, flush=True)
    print(pd.DataFrame(test_rows)[["task", "selected_model", "validation_macro_f1", "test_macro_f1"]].to_string(index=False), flush=True)


if __name__ == "__main__":
    main()
