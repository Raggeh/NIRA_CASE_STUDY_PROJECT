# NIRA Digital Policy Feedback

Research project and dashboard for public feedback on Somalia’s National ID policy and NIRA services.

The dashboard is the Streamlit app `dashboard/streamlit_app.py`. From this folder:

```
python -m streamlit run dashboard/streamlit_app.py
```

Repository: https://github.com/Raggeh/NIRA_CASE_STUDY_PROJECT

The saved results are in this repository. The raw comment file and the annotation workbook are not included, because some comments contain phone numbers. The dashboard reads the saved result tables and does not refit the models.

The cited classifier results are in `outputs/05_model_development/20261202_agreement` and `outputs/06_results_predictions/20261202_agreement`. Training used the 3,200 comments where both annotators agreed. The 300 disagreements were excluded from training. Held-out test macro-F1 is 0.666 for policy relevance, 0.670 for feedback type, 0.547 for topic, and 0.663 for sentiment. Topic models and the event timeline stay in the `20261125_final` folders.
