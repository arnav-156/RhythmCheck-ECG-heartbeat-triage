# Next Actions (priority order)
1. **Author:** push commits to GitHub, deploy on Streamlit Community Cloud, put URL in README,
   measure hosted cold start on a phone.
2. **S-dominant rhythms (F1):** add absolute (not record-relative) P-wave features (P presence,
   PR interval, P morphology vs. template) and add SVDB/INCART patients to *training*; evaluate
   with leave-database-out. Expected to address record 232.
3. **Rhythm context (F2):** sequence model over beat embeddings (BiLSTM/transformer over ±20
   beats) to separate AF from isolated APCs; compare against current ensemble on DS1-CV + svdb.
4. Per-class calibration (classwise ECE) and per-patient confidence analysis.
5. Impulse-artefact detection in the signal-quality index.
6. UI test for WFDB upload (streamlit.testing AppTest).
