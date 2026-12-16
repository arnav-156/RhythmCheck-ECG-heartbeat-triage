"""RhythmCheck — ECG heartbeat triage research demo (Streamlit). NOT a diagnostic tool."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from rhythmcheck import data
from rhythmcheck.io import InputError, load_csv, load_wfdb
from rhythmcheck.metrics import match_peaks
from rhythmcheck.pipeline import Predictor, analyze

ROOT = Path(__file__).parent
COLORS = {"N": "#2b8a3e", "S": "#e67700", "V": "#c92a2a", "F": "#7048e8", "Q": "#495057"}
DISCLAIMER = ("**Research demo — not a medical device.** RhythmCheck has not been clinically "
              "validated and must not be used for diagnosis or treatment decisions. "
              "Every flagged beat needs review by a qualified clinician.")

st.set_page_config(page_title="RhythmCheck — ECG beat triage (research demo)", page_icon="🫀",
                   layout="centered")


@st.cache_resource
def get_predictor():
    return Predictor.load(ROOT / "models")


@st.cache_data
def demo_index():
    return json.loads((ROOT / "demo" / "index.json").read_text())


@st.cache_data(show_spinner=False)
def run(sig_bytes: bytes, fs: float, tau: float):
    pred = get_predictor()
    pred.tau = tau
    sig = np.frombuffer(sig_bytes, dtype=np.float64)
    a = analyze(sig, fs, pred)
    return a.signal, a.beats, a.warnings


def plot(signal, beats, t0, span):
    fs = data.FS
    a, b = int(t0 * fs), int(min(len(signal), (t0 + span) * fs))
    t = np.arange(a, b) / fs
    fig = go.Figure(go.Scattergl(x=t, y=signal[a:b], mode="lines", line=dict(color="#222", width=1),
                                 name="ECG", hoverinfo="skip"))
    vis = beats[(beats.time_s >= t0) & (beats.time_s < t0 + span)]
    for _, r in vis[vis.needs_review].iterrows():
        fig.add_vrect(x0=r.time_s - 0.25, x1=r.time_s + 0.45, line_width=0,
                      fillcolor=COLORS[r["class"]], opacity=0.15)
    for c in data.CLASSES:
        v = vis[vis["class"] == c]
        if len(v):
            fig.add_trace(go.Scatter(
                x=v.time_s, y=signal[v["sample"].to_numpy()], mode="markers+text", name=c,
                text=[c if c != "N" else "" for _ in range(len(v))], textposition="top center",
                marker=dict(color=COLORS[c], size=9 if c != "N" else 6,
                            symbol=["x" if lr else "circle" for lr in v.needs_review]),
                customdata=np.column_stack([v.beat, v.confidence * 100, v.reason]),
                hovertemplate="beat %{customdata[0]} · " + c + " · %{customdata[1]:.0f}% conf<br>%{customdata[2]}<extra></extra>"))
    fig.update_layout(height=320, margin=dict(l=10, r=10, t=10, b=10), xaxis_title="time (s)",
                      yaxis_title="filtered ECG", legend=dict(orientation="h", y=1.12),
                      dragmode="pan")
    return fig


def page_analyze():
    st.title("🫀 RhythmCheck")
    st.caption("Heartbeat triage for single-lead ECG: detects beats, classifies each into the five "
               "AAMI classes and flags beats that need a human look.")
    src = st.radio("Input", ["Demo record", "Upload CSV", "Upload WFDB"], horizontal=True)
    sig = fs = ref = None
    note = ""
    try:
        if src == "Demo record":
            idx = demo_index()
            labels = [f"Record {d['record']} — {d['description']}" for d in idx]
            k = st.selectbox("Demo (60 s excerpts of MIT-BIH test-set patients the model never saw)",
                             range(len(idx)), format_func=lambda i: labels[i])
            d = idx[k]
            sig, fs, _ = load_csv((ROOT / "demo" / d["file"]).read_bytes())
            r = json.loads((ROOT / "demo" / d["file"].replace(".csv", ".json")).read_text())
            ref = (np.array(r["samples"]), r["labels"], r["fs"])
        elif src == "Upload CSV":
            st.markdown("One ECG column (single lead, ideally lead II), optionally with a time "
                        "column first and a header row. 8 s to 30 min.")
            f = st.file_uploader("CSV / TXT file", type=["csv", "txt"])
            c1, c2 = st.columns(2)
            fs_in = c1.number_input("Sampling rate (Hz), 0 = infer from time column", 0.0, 2000.0, 0.0)
            col = c2.text_input("Column name (optional)", "")
            if f:
                sig, fs, colname = load_csv(f.getvalue(), fs=fs_in or None, column=col or None)
                note = f"Using column **{colname}** at **{fs:g} Hz**."
        else:
            st.markdown("Upload the `.hea` header **and** its `.dat` file (and optionally `.atr` "
                        "reference annotations). Lead MLII is used if present, else the first lead. "
                        "Records longer than 30 min are truncated.")
            files = st.file_uploader("WFDB files", accept_multiple_files=True)
            if files:
                sig, fs, lead, ann = load_wfdb({f.name: f.getvalue() for f in files})
                note = f"Using lead **{lead}** at **{fs:g} Hz**."
                if ann is not None:
                    keep = [i for i, s in enumerate(ann[1]) if s in data.AAMI]
                    ref = (ann[0][keep], [data.CLASSES[data.AAMI[ann[1][i]]] for i in keep], fs)
    except InputError as e:
        st.error(f"Input problem: {e}")
        return
    if sig is None:
        st.info("Pick a demo or upload a file to start.")
        return
    if note:
        st.caption(note)

    pred = get_predictor()
    with st.expander("Triage setting", expanded=False):
        tau = st.slider("Send a beat to review when model confidence is below", 0.20, 0.99,
                        float(pred.tau), 0.01,
                        help="Default chosen on training patients so that ≥ 90 % of abnormal beats "
                             "are flagged. Higher = safer but more beats to review.")
        st.caption("Beats predicted S, V, F or Q are always flagged.")
    with st.spinner("Detecting and classifying beats…"):
        signal, beats, warns = run(np.ascontiguousarray(sig, dtype=np.float64).tobytes(), float(fs), tau)
    for w in warns:
        st.warning(w)
    if beats.empty:
        return

    n_rev = int(beats.needs_review.sum())
    dur = len(signal) / data.FS
    c1, c2, c3 = st.columns(3)
    c1.metric("Beats detected", len(beats))
    c2.metric("Median heart rate", f"{60 / np.median(np.diff(beats.time_s)):.0f} bpm")
    c3.metric("Need human review", f"{n_rev} ({n_rev / len(beats):.0%})")
    counts = beats["class"].value_counts().reindex(data.CLASSES, fill_value=0)
    st.markdown(" · ".join(f"<span style='color:{COLORS[c]}'><b>{c}</b> {data.CLASS_NAMES[c]}: "
                           f"{counts[c]}</span>" for c in data.CLASSES), unsafe_allow_html=True)

    span = st.select_slider("Window (s)", [5, 10, 20, 30, 60], value=10 if dur > 10 else 5)
    flagged = beats[beats.needs_review]
    if len(flagged):
        jump = st.selectbox("Jump to flagged beat", ["—"] + [
            f"#{r.beat} at {r.time_s:.1f}s: {r['class']} ({r.confidence:.0%}, {r.reason})"
            for _, r in flagged.iterrows()])
        default = 0.0 if jump == "—" else max(0.0, float(jump.split(" at ")[1].split("s")[0]) - span / 2)
    else:
        default = 0.0
    t0 = st.slider("Start (s)", 0.0, max(0.0, dur - span), min(default, max(0.0, dur - span)), 0.5)
    st.plotly_chart(plot(signal, beats, t0, span), use_container_width=True,
                    config={"displayModeBar": False, "scrollZoom": False})
    st.caption("Markers: class of each beat; ✕ and shaded band = needs review. Hover for confidence.")

    show = beats[["beat", "time_s", "rr_s", "class", "confidence", "needs_review", "reason"]].copy()
    show["confidence"] = (show.confidence * 100).round(0).astype(int).astype(str) + "%"
    show["time_s"] = show.time_s.round(2)
    show["rr_s"] = show.rr_s.round(3)
    only = st.toggle("Show only beats needing review", value=True)
    st.dataframe(show[show.needs_review] if only else show, hide_index=True, use_container_width=True, height=260)
    st.download_button("Download beat table (CSV)", beats.to_csv(index=False), "rhythmcheck_beats.csv")

    if ref is not None:
        rs, rl, rfs = ref
        rs = (np.asarray(rs) * data.FS / rfs).astype(int)
        ri, di = match_peaks(rs, beats["sample"].to_numpy(), int(0.15 * data.FS))
        if len(rs):
            agree = np.mean([rl[i] == beats["class"].iloc[j] for i, j in zip(ri, di)]) if len(ri) else 0
            st.subheader("Compared with cardiologist reference annotations")
            st.markdown(f"Beats found: **{len(ri)}/{len(rs)}** · extra detections: "
                        f"**{len(beats) - len(di)}** · class agreement on found beats: **{agree:.0%}**")
            tab = pd.crosstab(pd.Series([rl[i] for i in ri], name="reference"),
                              pd.Series([beats['class'].iloc[j] for j in di], name="predicted"))
            st.dataframe(tab, use_container_width=True)


def page_results():
    st.title("How well does it work?")
    p = ROOT / "results" / "ds2_eval.json"
    if not p.exists():
        st.info("Run scripts/evaluate.py to generate results.")
        return
    r = json.loads(p.read_text())
    st.markdown(
        "**Protocol.** Inter-patient split (de Chazal et al. 2004): trained on 22 patients (DS1), "
        "tested once on 22 *different* patients (DS2). All model choices were made with "
        "patient-grouped cross-validation inside DS1 only. Paced records excluded. "
        "Overall accuracy is shown last on purpose: predicting *normal* for every beat already "
        "scores ~89 %.")
    rows = []
    for key, name in [("B0_all_normal", "B0 · always 'normal'"), ("B1_lr_rr", "B1 · RR-interval logistic regression"),
                      ("B2_lr_rr_morph", "B2 · linear model, RR + morphology"), ("model", "RhythmCheck model"),
                      ("model_end_to_end", "RhythmCheck, own beat detector")]:
        m = r[key]
        f = lambda x: "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.1f}"
        rows.append({"model": name, "S recall": f(m["S"]["se"]), "S precision": f(m["S"]["ppv"]),
                     "V recall": f(m["V"]["se"]), "V precision": f(m["V"]["ppv"]),
                     "F recall": f(m["F"]["se"]), "macro-F1 (N,S,V)": f(m["macro_f1_NSV"]),
                     "accuracy": f(m["accuracy"])})
    st.table(pd.DataFrame(rows).set_index("model"))  # static table: renders inside hidden tabs
    m = r["model"]
    st.caption(f"95 % CI by resampling patients: S recall {100*m['ci95']['S_se'][0]:.0f}–{100*m['ci95']['S_se'][1]:.0f} %, "
               f"V recall {100*m['ci95']['V_se'][0]:.0f}–{100*m['ci95']['V_se'][1]:.0f} %. "
               f"Test beats: {r['n_test_beats']} (N/S/V/F/Q = {r['test_class_counts']}).")
    fig = ROOT / "results" / "figures"
    c1, c2 = st.columns(2)
    c1.image(str(fig / "confusion_model.png"), caption="Confusion matrix (rows = reference)")
    c2.image(str(fig / "reliability.png"),
             caption=f"Calibration: ECE {m['ece_before_temperature']:.3f} → {m['ece']:.3f} after temperature scaling")
    t = r["triage"]
    st.image(str(fig / "triage_curve.png"))
    st.markdown(f"**Triage.** With the default threshold (τ = {t['tau']}), the review flag catches "
                f"**{t['capture_abnormal']:.1%}** of abnormal beats (S {t['capture_S']:.1%}, V {t['capture_V']:.1%}) "
                f"while sending **{t['review_fraction']:.0%}** of all beats to review. "
                f"Beat detector on DS2: sensitivity {100*r['detector_DS2']['se']:.2f} %, "
                f"positive predictivity {100*r['detector_DS2']['ppv']:.2f} %.")
    ext = ROOT / "results" / "external_svdb.json"
    if ext.exists():
        e = json.loads(ext.read_text())["model"]
        st.markdown(f"**External database** (MIT-BIH Supraventricular Arrhythmia DB, 78 other patients, "
                    f"no retuning): S recall {100*e['S_se']:.0f} % (precision {100*e['S_ppv']:.0f} %), "
                    f"V recall {100*e['V_se']:.0f} % (precision {100*e['V_ppv']:.0f} %).")
    st.image(str(fig / "noise.png"), caption="Robustness to real baseline wander and muscle artefact")
    md = ROOT / "results" / "RESULTS.md"
    if md.exists():
        with st.expander("Full results notes (imbalance handling, ablations, noise)"):
            st.markdown(md.read_text(encoding="utf-8"))


def page_card():
    st.markdown((ROOT / "MODEL_CARD.md").read_text(encoding="utf-8"))


st.error(DISCLAIMER, icon="⚠️")
tabs = st.tabs(["Analyze ECG", "Results", "Limitations / model card"])  # tabs: visible on phones
for tab, fn in zip(tabs, [page_analyze, page_results, page_card]):
    with tab:
        fn()
st.caption("Data: MIT-BIH Arrhythmia Database (Moody & Mark, PhysioNet, ODC-By). "
           "Code: github.com/arnav-156/RhythmCheck-ECG-heartbeat-triage")
