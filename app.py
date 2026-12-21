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
def run(sig_bytes: bytes, fs: float, tau: float, af_gate):
    pred = get_predictor()
    pred.tau = tau
    sig = np.frombuffer(sig_bytes, dtype=np.float64)
    a = analyze(sig, fs, pred, af_gate=af_gate)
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
    st.caption("Model: S2 (round 5, unchanged since 2026-12-18). Research prototype, closed after eight research rounds. "
               "The experimental round-8 signal-validity gate is not used here.")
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
                        help="Default chosen on development patients so that ≥ 90 % of abnormal beats "
                             "are flagged. Higher = safer but more beats to review.")
        st.caption("Beats predicted S, V, F or Q are always flagged.")
        gate = st.toggle("Withhold S calls inside irregular (AF-like) rhythm", value=False,
                         help="On development patients this cut false S alarms in atrial fibrillation "
                              "from 19 % to 6 % of beats, but also lost about 1 in 9 real S beats, because "
                              "very frequent ectopic beats look irregular too. Withheld beats stay flagged.")
    with st.spinner("Detecting and classifying beats…"):
        signal, beats, warns = run(np.ascontiguousarray(sig, dtype=np.float64).tobytes(), float(fs), tau,
                                   0.9 if gate else None)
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
    st.caption("AAMI classes: N normal (incl. bundle-branch block), S supraventricular ectopic (early beat from the atria), "
               "V ventricular ectopic, F fusion, Q unclassifiable. A beat is sent to review when its class is not N or the "
               "model's confidence is below the triage setting. Confidence is a model score, not a clinical certainty.")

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
    st.plotly_chart(plot(signal, beats, t0, span), width="stretch",
                    config={"displayModeBar": False, "scrollZoom": False})
    st.caption("Markers: class of each beat; ✕ and shaded band = needs review. Hover for confidence.")
    st.info("Known limitation: RhythmCheck cannot tell when an electrode has come off. It may name \"beats\" (often V) in "
            "what is left of the signal, and noise can also be named V. Where the trace is flat, noise-like or shows no "
            "heartbeats, do not rely on any class shown there. A warning above is not a guarantee that such beats were removed.")

    show = beats[["beat", "time_s", "rr_s", "class", "confidence", "needs_review", "reason"]].copy()
    show["confidence"] = (show.confidence * 100).round(0).astype(int).astype(str) + "%"
    show["time_s"] = show.time_s.round(2)
    show["rr_s"] = show.rr_s.round(3)
    only = st.toggle("Show only beats needing review", value=True)
    st.dataframe(show[show.needs_review] if only else show, hide_index=True, width="stretch", height=260)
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
            st.dataframe(tab, width="stretch")


def _row(name, m):
    f = lambda x: "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{100 * x:.1f}"
    return {"model": name, "S recall": f(m["S"]["se"]), "S precision": f(m["S"]["ppv"]),
            "V recall": f(m["V"]["se"]), "V precision": f(m["V"]["ppv"]),
            "macro-F1 (N,S,V)": f(m["macro_f1_NSV"]), "accuracy": f(m["accuracy"])}


def _bench(r, title, note):
    st.subheader(title)
    st.caption(note)
    names = [("B0_all_normal", "B0 · always 'normal'"), ("B1r_lr_rr", "B1 · RR-interval logistic regression"),
             ("B2r_lr_rr_morph", "B2 · linear model, RR + morphology"), ("round1", "RhythmCheck round 1"),
             ("round2", "RhythmCheck round 2 (deployed until round 3)")]
    rows = [_row(n, r["models"][k]) for k, n in names]
    e = r["end_to_end"]
    rows.append({"model": "round 2, own beat detector", "S recall": f"{100*e['S_se']:.1f}",
                 "S precision": f"{100*e['S_ppv']:.1f}", "V recall": f"{100*e['V_se']:.1f}",
                 "V precision": f"{100*e['V_ppv']:.1f}", "macro-F1 (N,S,V)": f"{100*e['macro_f1_NSV']:.1f}",
                 "accuracy": "—"})
    st.table(pd.DataFrame(rows).set_index("model"))  # static table: renders inside hidden tabs
    m, t = r["models"]["round2"], r["triage_at_frozen_tau"]
    st.markdown(
        f"95 % CI (resampling records): S recall {100*m['ci95']['S_se'][0]:.0f}–{100*m['ci95']['S_se'][1]:.0f} %, "
        f"V recall {100*m['ci95']['V_se'][0]:.0f}–{100*m['ci95']['V_se'][1]:.0f} %. "
        f"**Review flag** (τ = {t['tau']}): catches **{t['capture_SVF']:.1%}** of abnormal beats "
        f"(S {t['capture_S']:.1%}, V {t['capture_V']:.1%}) and sends **{t['review_fraction']:.0%}** of beats to review. "
        f"Calibration error (ECE) {r['ece_before_temperature']:.3f} → {r['ece_after_temperature']:.3f} after temperature. "
        f"Beat detector: sensitivity {100*r['detector']['se']:.2f} %, positive predictivity {100*r['detector']['ppv']:.2f} %.")
    fig = ROOT / "results" / "figures"
    c1, c2 = st.columns(2)
    c1.image(str(fig / f"r2_{r['benchmark']}_confusion.png"), caption="Confusion matrix (rows = reference)")
    c2.image(str(fig / f"r2_{r['benchmark']}_reliability.png"), caption="Calibration")
    st.image(str(fig / f"r2_{r['benchmark']}_pr.png"), caption="Precision-recall for S and V beats")


def _bench_r3(r, title, note):
    st.subheader(title)
    st.caption(note)
    names = [("B0_all_normal", "B0 · always 'normal'"), ("B2r", "B2 · linear model, RR + morphology"),
             ("round1", "RhythmCheck round 1"), ("round2", "RhythmCheck round 2"),
             ("round3", "RhythmCheck round 3 (deployed until round 5)")]
    rows = []
    for k, n in names:
        row = _row(n, r["models"][k])
        row["calibration error"] = f"{r['models'][k]['decision_ece']:.3f}" if "decision_ece" in r["models"][k] else "—"
        rows.append(row)
    e = r["end_to_end_round3"]
    rows.append({"model": "round 3, own beat detector", "S recall": f"{100*e['S_se']:.1f}",
                 "S precision": f"{100*e['S_ppv']:.1f}", "V recall": f"{100*e['V_se']:.1f}",
                 "V precision": f"{100*e['V_ppv']:.1f}", "macro-F1 (N,S,V)": f"{100*e['macro_f1_NSV']:.1f}",
                 "accuracy": "—", "calibration error": "—"})
    st.table(pd.DataFrame(rows).set_index("model"))
    m = r["models"]["round3"]
    ci, t = m["ci95_subjects"], m["triage"]
    st.markdown(
        f"95 % CI (resampling subjects): S recall {100*ci['S_se'][0]:.0f}–{100*ci['S_se'][1]:.0f} %, "
        f"V recall {100*ci['V_se'][0]:.0f}–{100*ci['V_se'][1]:.0f} %. "
        f"**Review flag** (τ = {t['tau']}): catches **{t['capture_SVF']:.1%}** of abnormal beats "
        f"(S {t['capture_S']:.1%}, V {t['capture_V']:.1%}) and sends **{t['review_fraction']:.0%}** of beats to review. "
        f"Beat detector: sensitivity {100*r['detector']['se']:.2f} %, positive predictivity {100*r['detector']['ppv']:.2f} %.")
    fig = ROOT / "results" / "figures" / f"r3_{r['benchmark']}_reliability.png"
    if fig.exists():
        st.image(str(fig), caption="Calibration: shown confidence of the decided class vs accuracy", width=420)


def page_results():
    st.title("How well does it work?")
    res = ROOT / "results"
    if not (res / "final_r2_incart.json").exists():
        st.info("Run scripts/final_eval_r2.py to generate results.")
        return
    st.markdown(
        "**Protocol.** Every model choice was made with patient-grouped cross-validation on 100 "
        "*development* patients (MIT-BIH DS1 + the MIT-BIH Supraventricular Arrhythmia DB). "
        "The frozen model was then tested once on patients it never saw. Overall accuracy is shown "
        "last on purpose: calling every beat *normal* already scores 87–89 %.")
    st.info("The research programme is closed (eight rounds plus a final audit). No external test showed reliable "
            "general-purpose N/S/V classification on unseen patients: V recall is good on several sets but with wide "
            "patient intervals and many false V calls in noise; S calls inside atrial fibrillation remain a major error. "
            "Summary: research/FINAL_PROJECT_CLOSURE_REPORT.md.")
    if (res / "r8" / "final_l8.json").exists():
        r8 = json.loads((res / "r8" / "final_l8.json").read_text())
        v, c = r8["V"], r8["C"]
        cell = lambda d, k=100, u=" %": f"{k*d['S2']['est']:.1f}{u} ({k*d['S2']['lo']:.1f}–{k*d['S2']['hi']:.1f})"
        st.header("Round 8: the deployed model on new people, with its own beat detector")
        st.markdown("Round 8 tried to recognise signal without a readable ECG. No candidate passed the rule fixed beforehand, so "
                    "the model is unchanged and **still names beats after an electrode comes off**. It was then run **once** on two "
                    "new sets. Intervals: 95 %.")
        st.table(pd.DataFrame([
            {"Long-Term ST DB, 69 people, 138 h": "V recall", "value": cell(v["V_recall"])},
            {"Long-Term ST DB, 69 people, 138 h": "S recall", "value": cell(v["S_recall"])},
            {"Long-Term ST DB, 69 people, 138 h": "V precision", "value": cell(v["V_precision_labelled"])},
            {"Long-Term ST DB, 69 people, 138 h": "V calls not on a labelled V beat, per recorded hour", "value": cell(v["V_not_on_V_label_per_recorded_h"], 1, "")},
            {"Long-Term ST DB, 69 people, 138 h": "beats sent to review", "value": cell(v["flagged"])}]).set_index("Long-Term ST DB, 69 people, 138 h"))
        st.warning(f"Short hand-held recordings (CinC 2017): **{c['N']['V_shown']['S2']['est']:.0f} V calls per hour** in {c['N']['recordings']:,} "
                   f"recordings labelled normal, {c['noisy']['V_shown']['S2']['est']:,.0f} in noisy ones. Their timing and size fit touch and motion artefact.")
        st.caption("Full report: experiments/INDEPENDENT_TEST_REPORT_R8.md.")
    if (res / "r7" / "final_l7.json").exists():
        r7 = json.loads((res / "r7" / "final_l7.json").read_text())
        ci = lambda d, k=100, u=" %": f"{k*d['est']:.1f}{u} ({k*d['lo']:.1f}–{k*d['hi']:.1f})"
        st.header("Round 7: three more new sets, run once; all three targets missed")
        st.table(pd.DataFrame([
            {"measure": "CPSC 2020, V recall (8 patients with V; target: lower bound ≥ 80 %)",
             "value": ci(r7["L7-V"]["summary"]["all"]["V_recall"])},
            {"measure": "CPSC 2020, V calls not on a labelled V beat, per recorded hour",
             "value": ci(r7["L7-V"]["summary"]["false_V_per_recorded_h"], 1, "")},
            {"measure": "IRIDIA-AF, AF beats called S (target: upper bound ≤ 20 %)", "value": ci(r7["L7-AF"]["summary"]["AF_all"])},
            {"measure": "IRIDIA-AF, AF beats called S within 10 beats of an AF boundary (target ≤ 25 %)",
             "value": ci(r7["L7-AF"]["summary"]["AF_near10"])},
            {"measure": "nsrdb (18 healthy people), V calls per hour of labelled time",
             "value": ci(r7["L7-N"]["summary"]["all"]["false_V_per_h"], 1, "")},
            {"measure": "nsrdb, V calls not on a labelled V beat, per recorded hour (incl. electrode-off time)",
             "value": ci(r7["L7-N"]["summary"]["false_V_per_recorded_h"], 1, "")}]).set_index("measure"))
        st.caption("Intervals: 95 %, patients resampled. Full report: experiments/INDEPENDENT_TEST_REPORT_R7.md.")
    if (res / "r6" / "final_l6.json").exists():
        r6 = json.loads((res / "r6" / "final_l6.json").read_text())
        st.header("Round 6: first beat-level test of the deployed model on a new population")
        st.markdown(
            "No round-6 candidate passed the frozen selection rule, so the deployed model is still round 5's. "
            "Two benchmarks were reserved before any round-6 experiment, passed a label-free validity check, "
            "and were run **once**.")
        names = [("deployed", "RhythmCheck round 5 (deployed)"), ("round3", "RhythmCheck round 3"),
                 ("round2", "RhythmCheck round 2"), ("B2r", "B2 · linear model, RR + morphology"),
                 ("B0_all_normal", "B0 · always 'normal'")]
        ic = r6["icentia"]
        st.subheader(f"Icentia11k: {ic['records']} ambulatory patch segments of ~70 min, {ic['subjects']} subjects")
        pct = lambda v: "—" if v != v else f"{100*v:.1f}"  # NaN-safe
        rows = []
        for k, n in names:
            m = ic["models"][k]
            rows.append({"model": n, "S recall outside AF": pct(m["outside_AF"]["S_se"]),
                         "S precision outside AF": pct(m["outside_AF"]["S_ppv"]),
                         "V recall": pct(m["all"]["V_se"]), "V precision": pct(m["all"]["V_ppv"]),
                         "macro-F1 (N,S,V)": pct(m["all"]["macro_f1_NSV"]),
                         "AF beats called S": pct(ic["af"]["models"][k]["af_false_S"]) if k in ic["af"]["models"] else "—"})
        st.table(pd.DataFrame(rows).set_index("model"))
        d, e = ic["models"]["deployed"], ic["end_to_end_deployed"]
        ci = d["ci95_subjects"]
        st.markdown(
            f"95 % CI (resampling subjects): S recall outside AF {100*d['ci95_subjects_outside_AF']['S_se'][0]:.0f}–"
            f"{100*d['ci95_subjects_outside_AF']['S_se'][1]:.0f} %, V recall {100*ci['V_se'][0]:.0f}–{100*ci['V_se'][1]:.0f} %. "
            f"Targets: S ≥ 75.9 %, V ≥ 77.7 % (met at the point estimate; the CI lower bounds fall below). "
            f"**Review flag** catches **{d['triage']['capture_SVF']:.1%}** of abnormal beats and sends "
            f"**{d['triage']['review_fraction']:.0%}** of beats to review. Calibration error {d['decision_ece']:.3f}.")
        st.warning(
            f"With its own beat detector on these long recordings the app raises **{e['false_V_per_hour']:.0f} false V "
            f"calls per hour** (true V: about 21 per hour), mostly from noise and unclassifiable stretches. "
            f"AF beats falsely called S: **{100*ic['af']['models']['deployed']['af_false_S']:.1f} %** (target ≤ 20 %, missed).")
        cp = r6["cpsc"]["af"]["models"]
        st.subheader(f"CPSC 2021: {r6['cpsc']['records']} records, {r6['cpsc']['subjects']} subjects (AF target only)")
        st.table(pd.DataFrame([{"model": n, "AF beats falsely called S": pct(cp[k]["af_false_S"]),
                                "non-AF beats called S": pct(cp[k]["nonaf_S_call_rate"])}
                               for k, n in names if k in cp]).set_index("model"))
        st.caption("Target: at most 20 % of AF beats called S. Missed. AF-conducted beats count as N (AAMI). "
                   "Full report: experiments/INDEPENDENT_TEST_REPORT_R6.md.")
    if (res / "final_r5_l5.json").exists():
        r5 = json.loads((res / "final_r5_l5.json").read_text())["L5AF_shdb"]
        st.header("Round 5 (deployed model)")
        st.markdown(
            "Round 5 adds two P-wave/atrial blocks to the round-3 model (cross-validation gain on development "
            "patients only). Its beat-level benchmark (MGH/MF) failed a pre-declared data-validity check and was "
            "**not run**, so there is no new external S/V result. The rhythm-level benchmark below was run once.")
        names = [("deployed", "RhythmCheck round 5 (deployed)"), ("round3", "RhythmCheck round 3"),
                 ("round2", "RhythmCheck round 2"), ("B2r", "B2 · linear model, RR + morphology")]
        st.subheader(f"SHDB-AF: {r5['records']} Holter records of about 24 h, {r5['subjects']} subjects")
        st.table(pd.DataFrame([{"model": n, "AF beats falsely called S": f"{100*r5['models'][k]['af_false_S']:.1f} %",
                                "AF beats called V": f"{100*r5['models'][k]['af_V_call_rate']:.1f} %",
                                "non-AF beats called S": f"{100*r5['models'][k]['nonaf_S_call_rate']:.1f} %"}
                               for k, n in names]).set_index("model"))
        st.caption("Target: at most 20 % of AF beats called S. Missed. AF-conducted beats count as N (AAMI). "
                   "No confidence intervals: they were pre-declared but not computed (disclosed).")
    st.header("Round 3 (deployed until round 5)")
    st.markdown(
        "Two new benchmarks were reserved before any round-3 experiment and run once after the model was "
        "frozen. INCART and DS2 below were already used up by round 2, so the round-3 model was **not** "
        "re-scored on them.")
    if (res / "final_r3_edb.json").exists():
        _bench_r3(json.loads((res / "final_r3_edb.json").read_text()),
                  "European ST-T database: 90 records, 79 subjects",
                  "Cardiologist beat labels, 250 Hz. No record has the MLII lead the model was trained on "
                  "(V5, MLIII, V4, V2, V1, V3, D3), so this tests new patients and new leads together. "
                  "S beats are only 0.14 % of beats, so S precision is low for every model.")
    if (res / "final_r3_ltafdb.json").exists():
        _bench_r3(json.loads((res / "final_r3_ltafdb.json").read_text()),
                  "Long-Term AF database: 84 records of about 24 h",
                  "Atrial fibrillation in 83 of 84 records; semi-automatic labels (higher label noise), 128 Hz.")
    st.header("Round 2 benchmarks (round-2 model)")
    _bench(json.loads((res / "final_r2_incart.json").read_text()),
           "Fresh benchmark: INCART, 75 records (32 patients)",
           "Reserved before round-2 development and evaluated exactly once. Different hospital, "
           "lead II, 257 Hz.")
    d = json.loads((res / "final_r2_ds2.json").read_text())
    _bench(d, "Standard benchmark: MIT-BIH DS2, 22 patients",
           "The brief's inter-patient test set. It was looked at in round 1 too, so it is a "
           "previously inspected holdout. It was not used for any round-2 decision.")
    st.markdown(
        f"**Where it fails.** S recall on DS2 is low because one patient (record 232) holds 75 % of "
        f"DS2's S beats and the model finds only {100*d['highS_S_se']:.0f} % of them. On the other 21 "
        f"patients, S recall is {100*d['notS_highS_S_se']:.0f} %. Most false S alarms come from atrial "
        f"fibrillation records ({100*d['af_S_false_rate']:.0f} % of non-S beats inside AF are called S).")
    if (res / "figures" / "noise.png").exists():
        st.image(str(res / "figures" / "noise.png"), caption="Robustness to real baseline wander and muscle artefact (DS2, first 10 min per record)")
    md = res / "RESULTS.md"
    if md.exists():
        with st.expander("Full results notes (development experiments, imbalance, ablations, round 1)"):
            st.markdown(md.read_text(encoding="utf-8"))


def page_card():
    st.markdown((ROOT / "MODEL_CARD.md").read_text(encoding="utf-8"))


st.error(DISCLAIMER, icon="⚠️")
tabs = st.tabs(["Analyze ECG", "Results", "Limitations / model card"])  # tabs: visible on phones
for tab, fn in zip(tabs, [page_analyze, page_results, page_card]):
    with tab:
        fn()
st.caption("Data: MIT-BIH Arrhythmia, MIT-BIH Supraventricular Arrhythmia, MIT-BIH AF and St Petersburg "
           "INCART databases (PhysioNet). "
           "Code: github.com/arnav-156/RhythmCheck-ECG-heartbeat-triage")
