# Round 7: software verification and reproducibility

S2 stays deployed, so this checks that round 7 did not change it and that it can still be rebuilt. Outputs:
`results/r7/verify_r7.json`, `results/r7/verify_refit.json`. All on Windows 11, Python 3.13.5.

## 1. Reproducibility
| Check | How | Result |
|---|---|---|
| Fresh clone, new environment | `git clone -b round7`, new venv from `requirements.txt` (numpy 2.5.5, scipy 1.18.1, lightgbm 4.7.0, streamlit 1.68.0, no torch) | all test files pass; 3 tests skipped (torch, or local result files absent from a clone) |
| Same predictions, clean venv against dev environment | `verify_r6 dump` and `compare`, six demo recordings | classes and review flags identical; probabilities within 6.5e-8 |
| Refit of S2, dev environment (lightgbm 4.6.0) | `verify_refit_r7` | model file **byte-identical** to the deployed one |
| Refit of S2, clean venv (lightgbm 4.7.0) | same | predictions identical (largest difference 0.0). The file hash differs because 4.7 writes one more configuration line (`gpu_device_id_list`) |
| Round-7 code against `main` (44236f3) | `verify_r6 dump` in a clone of `main`, same environment | **bit-identical** output on all demos |
| Deployed files against the round-5 release (165489f) | SHA-256 | identical, 4 of 4 |
| Round-3 archive | SHA-256 | identical, 4 of 4 |
| Baseline re-run | CORE cross-validation | score 0.7687, as in rounds 5 and 6 |

The CNN was not retrained. It is the round-2 weight file; a retrained CNN is not bit-identical across torch versions
(known since round 3).

## 2. Software checks
| Requirement | Evidence | Result |
|---|---|---|
| 30-min recording ≤ 10 s | `verify_r7.json`, machine under load | 1.95 s |
| 24-h recording, peak memory ≤ 2 GB | same | **1.84 GB**, 99 s. The margin is thin |
| Determinism | two runs compared | identical |
| Missing samples | `test_missing_data_beats_flagged_not_confident_normal`, `test_fill_nan_short_gap…` | interpolated, warned, every touching beat flagged |
| Above 5 % missing | `test_too_much_missing_data_is_rejected` | rejected |
| Infinite values | `test_infinite_values_are_missing_data_not_a_crash` | treated as missing |
| Flat line, lead-off | `verify_r7.json` `flat`, `test_flat_dropout_raises_warning` | no beats, warning |
| Impulse noise | `spikes`, `test_impulse_spikes_raise_warning` | warning |
| DC offset and drift | `offset`, `test_large_dc_offset_and_drift…` | same calls |
| Missing metadata | `test_single_column_needs_fs`, `test_bad_inputs_raise_readable_errors` | readable error |
| Short recording | `short_3s`, `test_shortest_allowed_segment_works` | no crash |
| Unexpected sampling rate | `test_unexpected_sampling_rates` | works |
| Corrupted section | `test_corrupted_saturated_section_is_flagged` | flagged |
| Extreme noise | `test_noise_only_input_gives_warning…`, `test_heavy_noise_raises_warning` | warning |
| Serving parity | `test_serving_rhythm_features_equal_training_recomputation`, `test_ctxrr_serving…`, `test_deployed_round5_model…` | equal |
| Backward compatibility | `test_old_predictor_configs_load_without_blocks`, round-3 to round-6 test files | pass |

## 3. New regression tests (`tests/test_round7.py`, 8)
Not-measurable rates are never zero; excluded labels counted but not judged; bootstrap paired and by patient; distance
to an AF boundary; event features independent of chunking; one-sided context does not mix rhythms; one resampling unit
per patient across strata; **harness confidence equals the deployed predictor** (the D7 defect of this round).

## 4. Serving code
The only change to a serving file is a new function, `features.side_features`. S2 does not call it. The app, model files
and thresholds are unchanged.

## 5. Limits
- One operating system and one Python version were used.
- Timing was measured while other programs were running, so it is an upper estimate.
- 24-h memory leaves about 0.16 GB below the limit. Any new per-beat array needs a measurement first.
