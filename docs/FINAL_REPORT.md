# Quantifying the Digital Policy Feedback Loop

## Question and data

The study asks how public Facebook comments on posts about Somalia's National Identification and Registration Authority can be described, classified, and placed next to inventoried institutional communications. The working corpus contains 5292 comments under 19 source posts. The annotation file is `Annotation Dataset/NIRA_Project_Final_Annotation.xlsx`: 3500 comments, which is 66.1% of the corpus. Every annotated key matches a raw comment, and every row has an annotation id.

`collection_date` is the time the comment file was collected. `publication_date_register` is the researcher-verified publication date of the source post. The two dates are not substitutes.

## Annotation

All 3,500 annotation keys match a raw comment. The link is `outputs/01_data_preparation/20261125_final/annotation_linked.csv`, built from `NIRA_Project_Final_Annotation.xlsx`. Text match on the joined rows: 3475 exact, 12 whitespace only, and 13 character differences. The annotated share of each post is between 65.3% and 66.3%.

The four supervised tasks are `policy_relevance`, `feedback_type`, `topic`, and `sentiment`. Actor was coded by the first annotator only. It is not a column in `NIRA_Project_Final_Annotation.xlsx`, no kappa is reported for it, and it is not a trained task. The first annotator's counts were uncertain 1,721, citizen 760, government 545, NIRA 411, and official 63. No class was merged.

| field | n_classes | largest_class | largest_n | smallest_class | smallest_n | largest_share_of_annotated |
| --- | --- | --- | --- | --- | --- | --- |
| feedback_type | 8 | complaint | 847 | information | 73 | 0.242 |
| policy_relevance | 3 | relevant | 2578 | uncertain | 242 | 0.737 |
| sentiment | 4 | negative | 1793 | uncertain | 120 | 0.512 |
| topic | 8 | other | 956 | documentation_requirements | 33 | 0.273 |

Shares use the 3,500 labeled comments as the denominator.

## Unsupervised topics

The cited topic files are in `outputs/04_topic_modeling/20261125_final`. The model is NMF k=4, copied from the earlier topic fit and not refit on the final labels. It compares LDA, NMF, LSA, and clustering models that use AfriBERTa and AfroXLMR. All of them were fit on the 5,292 comments. Manual topic labels were not a training target. The comparison removes 56 grammatical tokens listed in `config/somali_function_words.csv`. The selected model is the coverage-eligible candidate with the highest c_npmi. Coverage-eligible means a topic was assigned to at least 80 percent of the 5,292 comments. Somali-trained encoders were in that pool and were not selected, because their coherence was lower.

Selected model: NMF (k=4). Coherence c_npmi: 0.084. Diversity: 0.950. Coverage: 0.985. Unassigned comments: 81. The cited model is a bag-of-words model, not a Somali-trained encoder.

LDA k=6 was compared and was not selected. Its coherence in the saved comparison is 0.031. The cited model is NMF k=4.

| topic_id | n_comments | provisional_term_label |
| --- | --- | --- |
| 2 | 3824 | nira \| dadka \| somalia |
| 1 | 616 | lacag \| hadaba \| meel |
| 3 | 387 | allah \| masha \| guul |
| 0 | 384 | madaxweyne \| mudane \| guuleyso |

The labels above are the model's own top terms. They are not validated names of policy themes. Coherence does not confirm that a topic is a public-policy theme.

## Supervised classification

The workbook still has 3,500 rows. A row is excluded from classifier training when the two annotators disagree on any of the four tasks. That removes 300 rows. Each task compared five models on a stratified split of the remaining 3,200 agreed comments: 70 percent train, 10 percent validation, and 20 percent test, with seed 42. The split is 2,240 / 320 / 640. The selected model is the one with the highest validation macro-F1. The test split was scored after selection and was not used to choose the model. The 300 disagreements stay in the workbook. Kappa is still calculated on all 3,500 rows.

| task | selected_model | validation_macro_f1 | test_macro_f1 | test_weighted_f1 | test_accuracy |
| --- | --- | --- | --- | --- | --- |
| policy_relevance | logistic_regression | 0.678 | 0.666 | 0.821 | 0.822 |
| feedback_type | logistic_regression | 0.679 | 0.670 | 0.703 | 0.698 |
| topic | complement_nb | 0.596 | 0.547 | 0.667 | 0.680 |
| sentiment | logistic_regression | 0.589 | 0.663 | 0.792 | 0.789 |

The TF-IDF classifiers use word tokens of at least two letters, and word bigrams. They do not use the function-word list, because that list was applied only to the topic models. The fifth model is logistic regression on the multilingual embeddings. Its score does not show that those embeddings understand Somali.

The performance result is the held-out test macro-F1 in the table above. The label written for each of the 5,292 comments is a prediction from the selected model after it was refit on the 3,200 agreed rows.

## Corpus predictions and comment comparison

The selected model for each task was refit on all 3,200 agreed comments and then applied to all 5,292 comments. The refit has seen the labels that a held-out test is meant to hide, so the agreement below is not the performance result. The performance result remains the test macro-F1 in the table above.

| task | selected_model | heldout_test_macro_f1 | refit_agreement_macro_f1 | refit_agreement_accuracy |
| --- | --- | --- | --- | --- |
| policy_relevance | logistic_regression | 0.666 | 0.938 | 0.964 |
| feedback_type | logistic_regression | 0.670 | 0.911 | 0.919 |
| topic | complement_nb | 0.547 | 0.929 | 0.937 |
| sentiment | logistic_regression | 0.663 | 0.928 | 0.937 |

A second comparison fits three models and is not a test. The first uses the 3,200 agreed human labels. The second uses only the other 2,092 comments, with the first model's predictions as labels. The third uses all 5,292 comments, with the agreed human labels plus those same predictions. On all 5,292 comments, the three predictions match on 4,810 policy rows, 4,333 feedback rows, 4,250 topic rows, and 4,533 sentiment rows. After one retrain of the second and third models, those counts are 4,787, 4,332, 4,239, and 4,519. The predictions do not become identical. This agreement is not macro-F1.

The comment sample contains 30 unique comments: 10 with an agreed label, 10 without an agreed training label, and 10 further comments. Overlap between the samples is 0. Every comment receives a prediction. The third sample is not a separate dataset. It is ten further comments drawn from the rows that were not already sampled. The unsupervised topic columns come from notebook 04 and use a different label space from the manual topic classes.

Predicted labels are model output. They were not manually corrected.

## Events and the feedback-loop claim

No inventoried communication is classed as a direct response to a source post or to a comment. Shared topic and nearby dates remain comparisons.

Posts classed as thematically related: 4. Posts classed as temporally associated: 1. Posts classed as unlinked or unresolved: 14. Posts classed as directly linked: 0. Comments inherit the publication date of their source post. Before 2025-11-03 there are 9 posts and 3,236 comments, of which 2,141 are labeled. POST_09 is the event day: 212 comments, of which 140 are labeled. After that day there are 9 posts and 1,844 comments, of which 1,219 are labeled. `collection_date` is not used. The split is saved in `outputs/07_events_timeline/20261125_final/event_period_summary.csv`.

POST_09 shares the registered date of the inventoried SONNA item RESP_001, 2025-11-03. POST_01 and POST_04 are topic comparisons with named inventory rows. The register already says those comparisons do not establish causality.

That named comparison is drawn in `outputs/07_events_timeline/20261125_final/figures/feedback_loop_sequence.png`. Reading left to right, the boxes are POST_01 on 27 October 2025, RESP_001 and POST_09 on 3 November 2025, POST_04 on 4 November 2025, and RESP_002 on 10 November 2025. The arrow from POST_01 to RESP_001 is thematic, and the SONNA page does not name POST_01. The arrow between RESP_001 and POST_09 is temporal because the dates match. The arrow from RESP_001 to POST_04 is the next day and is thematic. The arrow from POST_04 to RESP_002 is thematic, and the NIRA page names no corpus post. The dashed line is publication order. Directly linked posts in the figure are 0. POST_03 and POST_12 are also thematically related, but the register does not name RESP_001 or RESP_002 for them, so they are not drawn.

The dashboard split uses RESP_001 on 2025-11-03 as the event. A comment inherits the publication date of its source post. The labeled counts for that split are the 2,141, 140, and 1,219 above. `collection_date` is not used. Predicted label shares by period describe the model output in each period. They do not measure an effect of RESP_001.

On 2026-10-19 the five inventory pages were opened. All five titles match the inventory. RESP_001 is dated 3 November 2025 and says the Director General addressed social media images of night queues; it does not name a Facebook URL from this corpus. RESP_002 is dated 10 November 2025 and describes the Wadajir day-and-night center. RESP_003 is dated 22 September 2025 and describes the Heliwaa center. RESP_004 lists 30 July 2025, while the notice body says 29 July 2025, and the bank measure is stated to start on 1 September 2025. RESP_005 is dated 1 January 2026 and says the domestic-travel ID requirement was postponed to 1 March 2026. None of these pages names a source post in the corpus, so no post is classed as directly linked. The check is saved in `outputs/07_events_timeline/20261125_final/source_check.json`.

POST_17 and POST_18 captions were not returned by the automated page fetch. The researcher then supplied screenshots of the open posts. The POST_17 Reel caption reads: "Safaaradda Soomaaliya ee dalka Uganda oo bilowday inay bixiso Kaarka Aqoonsiga Qaranka ee NIRA." The POST_18 caption, dated March 19 on the screen, reads: "Ciid Mubarak! Hay'adda NIRA waxa ay shacabka Soomaaliyeed iyo guud ahaan ummadda Islaamka ugu hambalyaynaysaa Munaasabadda Barakaysan ee Ciidul-Fidriga." The graphic also reads CIID MUBAARAK. The reel audio was not transcribed. The screenshots are stored in `evidence/post_screenshots/`.

POST_10 has a confirmed publication date of 2025-10-18. The policy claim in that post remains reported post content.

## Figures

The current classifier scores and predicted label counts are the tables above, from `20261202_agreement`. Topic charts stay in `20261125_final`. The sequence figure is `outputs/07_events_timeline/20261125_final/figures/feedback_loop_sequence.png`. Predicted shares by period are in `outputs/07_events_timeline/20261202_agreement/predicted_label_shares_by_event_period.csv`.

| file | reads_as |
| --- | --- |
| topic_coherence.png | c_npmi for every topic-model candidate on 5,292 comments |
| selected_topic_sizes.png | Comment counts for the selected topic model |
| validation_macro_f1.png | Validation macro-F1 for five models on four tasks |
| heldout_and_refit_macro_f1.png | Held-out test macro-F1 beside refit agreement |
| label_share_comparison.png | Manual and predicted label shares, with denominators in the title |
| post_timeline_volume.png | Comment counts by post. Color is the linkage class, not a causal result |
| feedback_loop_sequence.png | Named comparison around RESP_001. Arrows are linkage class, not a cause. Saved in the events figures folder |

## Limits

- The annotated file has 3,500 rows joined to the raw corpus. Every row has an annotation id.
- The four supervised tasks were trained on the 3,200 rows where both annotators agreed. The 300 disagreements stay in the workbook and are not training labels. Seed 42. Selection used validation macro-F1 only.
- Comments are short, mostly Somali, and written in informal Latin script. A few comments use Arabic script. Coherence and embedding distance are statistical descriptions, not a language-understanding test.
- The largest classes are `relevant`, `complaint`, `other`, and `negative`. Macro-F1 gives equal weight to rare classes, including classes with few test rows.
- Twenty-five annotation strings differ from the raw comment. Training used the raw working-corpus text. One difference is a redacted phone number. Excerpts in the sample redact phone-like strings.
- The performance number is the held-out test macro-F1. The 5,292 predicted labels come from a model refit on the 3,200 agreed rows, so their agreement with those labels is not a second test score.
- A shared topic, a nearby date, or a large predicted class is not evidence that an institution responded to a comment.

## Files

- Data preparation and the 3,500-row link: `outputs/01_data_preparation/20261125_final/` from `NIRA_Project_Final_Annotation.xlsx`. The working copy of the 5,292 comments is in that same folder.
- Exploratory analysis: `outputs/02_eda/20261125_final/`
- Annotation audit: `outputs/03_annotation/20261125_final/`
- Topic models: `outputs/04_topic_modeling/20261125_final/`. The cited model is NMF k=4.
- Supervised comparison: `outputs/05_model_development/20261202_agreement/`
- Predictions: `outputs/06_results_predictions/20261202_agreement/`
- Disagreement rows excluded from training: `outputs/03_annotation/20261202_agreement/excluded_disagreement_ids.csv`
- Events, the page check, and the sequence figure: `outputs/07_events_timeline/20261125_final/`

