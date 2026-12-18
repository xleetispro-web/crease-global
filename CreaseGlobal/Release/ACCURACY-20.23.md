# Crease Global v20.23 · Accuracy and automation review

**Keep the current champion and the existing optimized inference path.** The previously reported scores compare a development baseline with a phase selector. A separate paired test checked whether the inference optimization changes champion forecasts. No new model cleared the development screen or gained production weight.

## 1. What changed and why

The installed nine v42a artifacts yielded 64,129 identical evaluation positions from 147 games. Stored predictions were reconstructed from their original six numerical inputs, selector parameters and calibration coefficients. A second implementation independently recalculated Brier, log loss, 20-bin expected calibration error (ECE) and rank discrimination. Original scores matched to eight decimals. ECE below follows the original sample-weighted average across format and gender groups. Pooling bins before taking absolute errors gives different numbers and hides opposing group biases.

| Candidate | Brier | Log loss | Group ECE |
|---|---|---|---|
| Original engine selection | 0.03215175 | 0.14190770 | 0.00203388 |
| v42 phase selector | 0.03214538 | 0.14202486 | 0.00220790 |
| Regularized intercept | 0.03215023 | 0.14191682 | 0.00243827 |
| Intercept on phase selector | 0.03214379 | 0.14202147 | 0.00233818 |
| Log-loss blend | 0.03214634 | 0.14180850 | 0.00220408 |
| League or phase blend | 0.03214657 | 0.14181922 | 0.00218368 |
| Selected feature block | 0.03215554 | 0.14195442 | 0.00221249 |
| Restricted blend | 0.03215175 | 0.14190770 | 0.00203388 |

The selector changed 35,648 estimates. Among 15,239 downward revisions, the summed log loss increased by 7.8766. The 20,409 upward revisions reduced it by only 0.3635. The combined Brier improvement came largely from the death overs. Mid-innings and long-format phases worked against it. These are paired differences on identical positions. The phase and direction breakdowns overlap and must not be added together.

The original phase gate used 600 attempts as its local sample threshold. Many attempts can come from the same match. The men’s ODI selector used just four calibration games and the first-class selector used five. On the 6,603 upward ODI revisions, mean predicted risk rose from 3.05% to 3.49% against 2.76% observed. On 4,063 downward first-class revisions, it fell from 1.92% to 1.59% against 2.07% observed. This is consistent with unstable routing and overconfident changes. It does not identify a causal provider defect.

| Group | n | Changed | Δ Brier | Sum Δ loss | Δ ECE | ROC AUC |
|---|---|---|---|---|---|---|
| T20/female | 9465 | 0 | +0.00000000 | +0.0000 | +0.0000000 | 0.5790 → 0.5790 |
| First-class/male | 18562 | 7584 | +0.00001012 | +5.9730 | +0.0001288 | 0.5760 → 0.5360 |
| Hundred/female | 1157 | 0 | +0.00000000 | +0.0000 | +0.0000000 | 0.5667 → 0.5667 |
| Hundred/male | 1217 | 1217 | -0.00008073 | -0.5216 | +0.0008270 | 0.5600 → 0.5600 |
| List A/female | 7227 | 7227 | -0.00000936 | -1.7105 | -0.0010124 | 0.5680 → 0.5854 |
| List A/male | 4472 | 3736 | +0.00000609 | +0.3373 | +0.0005465 | 0.5865 → 0.5931 |
| ODI/female | 3090 | 0 | +0.00000000 | +0.0000 | +0.0000000 | 0.6359 → 0.6359 |
| T20/male | 9324 | 6269 | -0.00009985 | -4.1028 | -0.0004412 | 0.6014 → 0.6002 |
| ODI/male | 9615 | 9615 | +0.00004920 | +7.5376 | +0.0017420 | 0.6300 → 0.6061 |

## 2. Additional chronological comparison

The plans were sealed before scoring the additional 27,848 T20 positions from 120 later games. They fall strictly after the previous comparison within each cohort. These are later development dates outside the 42a comparison. Other research may have seen them. They do not constitute an independent production holdout or live accuracy. No part-3 labels entered this assessment.

| Candidate | Brier | Log loss | Group ECE |
|---|---|---|---|
| Original engine selection | 0.05384304 | 0.21734474 | 0.00346770 |
| v42 phase selector | 0.05386831 | 0.21772475 | 0.00311910 |
| Regularized intercept | 0.05384391 | 0.21736517 | 0.00363813 |
| Intercept on phase selector | 0.05387049 | 0.21774991 | 0.00396028 |
| Log-loss blend | 0.05384304 | 0.21734474 | 0.00346770 |
| League or phase blend | 0.05388147 | 0.21771302 | 0.00365723 |
| Selected feature block | 0.05384765 | 0.21723044 | 0.00284204 |
| Restricted blend | 0.05384304 | 0.21734474 | 0.00346770 |

The phase selector worsened both Brier and log loss on this panel. A loss-weighted or feature-selected alternative sometimes improved one metric but did not reliably improve all three. The restricted blend retained the original engine. Each day-cluster interval below is centered on the phase selector minus the baseline. Approximate normal intervals adjust for four tests. Cross-date dependence and the modest number of clusters limit precision.

| Panel | Metric | Dates | Difference | Adjusted interval |
|---|---|---|---|---|
| late | brier | 27 | +0.00002527 | [-0.00010123, +0.00015177] |
| late | loss | 27 | +0.00038001 | [-0.00048599, +0.00124601] |
| same | brier | 49 | -0.00000637 | [-0.00003995, +0.00002720] |
| same | loss | 49 | +0.00011716 | [-0.00016219, +0.00039650] |

An independent eligibility screen requires sufficient separate days, improvements in both paired loss and Brier upper bounds, and no deterioration in calibration. No diagnostic arm passed the development screen. Fresh eligible data and separate independent evaluation remain prerequisites for promotion.

### League and phase performance

Rows below use the largest supported development groups. The JSON provides the remaining eligible slices. Groups with fewer than 100 positions in a cohort were withheld. League and phase rows overlap.

| Slice | n | Anchor | Phase selector | Context blend | Phase Δ loss |
|---|---|---|---|---|---|
| phase/middle | 26394 | 0.0331730 | 0.0331832 | 0.0331723 | +0.0002100 |
| league/County Championship | 18562 | 0.0176555 | 0.0176656 | 0.0176438 | +0.0003218 |
| phase/powerplay | 12420 | 0.0317371 | 0.0317358 | 0.0317370 | -0.0000299 |
| phase/set | 10978 | 0.0160368 | 0.0160368 | 0.0160213 | +0.0000000 |
| league/ECB Women's One-Day Cup | 7227 | 0.0278424 | 0.0278331 | 0.0278202 | -0.0002367 |
| phase/death | 6753 | 0.0687686 | 0.0686432 | 0.0687547 | -0.0005376 |
| league/ICC Men's Cricket World Cup League 2 | 4466 | 0.0264312 | 0.0264542 | 0.0264312 | +0.0005655 |
| phase/new | 4357 | 0.0164683 | 0.0164798 | 0.0164673 | +0.0002548 |
| phase/long | 3227 | 0.0247651 | 0.0248076 | 0.0247519 | +0.0015069 |
| league/Women's T20 Quadrangular Series (in Namibia) | 2805 | 0.0382806 | 0.0382806 | 0.0382806 | +0.0000000 |
| league/One-Day Cup (Australia) | 2691 | 0.0273854 | 0.0273904 | 0.0273375 | +0.0000708 |
| league/Lanka Premier League | 2183 | 0.0516364 | 0.0516108 | 0.0515705 | -0.0004078 |
| league/West Indies tour of India | 1748 | 0.0170530 | 0.0171868 | 0.0170530 | +0.0015430 |
| league/ECA Men's European Cup | 1673 | 0.0564821 | 0.0563947 | 0.0564441 | -0.0003478 |
| league/Sri Lanka tour of England | 1620 | 0.0306687 | 0.0307247 | 0.0306687 | +0.0014299 |

## 3. Six numerical engines and feature contributions

Each arm applied a previously fitted, shrunk log-odds correction to the same unmodified engine output. Smaller Brier is better. Solo and joint rows show differences in millionths of a Brier point. Joint arms include the fitted interaction. This is a feature-block sensitivity analysis. It supplies no live worker reward and does not establish that a worker caused an improvement.

| Engine | Brier | Log loss | ECE |
|---|---|---|---|
| Gradient Boosting | 0.03213741 | 0.14176380 | 0.00196415 |
| Bayesian | 0.03222800 | 0.14269060 | 0.00241042 |
| Sequential | 0.03221406 | 0.14259407 | 0.00239940 |
| State Bootstrap | 0.03219549 | 0.14226919 | 0.00225030 |
| Context Intelligence | 0.03229313 | 0.14351312 | 0.00169999 |
| Sixth Sense AI | 0.03220480 | 0.14250177 | 0.00229345 |

| Worker or joint block | Moved rows | Boost | Bayes | Sequential | Bootstrap | Context | Sixth |
|---|---|---|---|---|---|---|---|
| 1 Career | 62719 | -0.49 | +9.56 | +1.31 | -0.25 | -0.78 | -0.91 |
| 2 Recent form | 62720 | -4.31 | -4.53 | -4.39 | -3.56 | -3.68 | -3.40 |
| 5 Matchups | 23254 | -0.04 | +0.64 | +0.05 | -0.03 | +0.26 | -0.10 |
| 6 Venue | 50078 | -0.35 | -0.24 | -0.22 | -0.29 | -0.19 | -0.31 |
| 11 Pressure | 9286 | +10.21 | +6.54 | +5.82 | +8.85 | +4.88 | +7.92 |
| 13 Partnership | 61632 | +6.37 | +8.62 | +8.60 | +6.16 | +9.04 | +6.63 |
| 14 League and season | 61040 | -0.75 | -0.10 | -0.03 | -0.42 | +0.03 | -0.09 |
| 16 Player behaviour | 62187 | +6.14 | +4.11 | +4.76 | +4.74 | +3.19 | +3.80 |
| 1+2  | 62728 | -2.71 | +7.13 | -2.29 | -2.29 | -3.23 | -2.60 |
| 2+5  | 62720 | -4.26 | -3.80 | -4.24 | -3.50 | -3.34 | -3.41 |
| 6+14  | 62426 | -1.75 | -0.94 | -0.70 | -1.35 | -0.48 | -0.94 |
| 11+13  | 62340 | +22.28 | +18.72 | +17.83 | +20.04 | +16.97 | +19.04 |

Workers 17 and 18 organize error review and candidate research. Their process effects are compared through the calibration and selection experiments. No standalone numerical credit was assigned to them or to unavailable technical, pitch, weather, dew, commentary, lineup or external-evidence inputs. The JSON also provides joint-minus-solo contrasts and log-loss deltas for each measurable block.

## 4. Next ball, match and scoring windows

The independent checkpoint archive supplies paired records at available checkpoints. Counts refer to forecasts, which may repeat within a match. Probability rows use scalar Brier for chase and the sum over categories for next-ball and winner outputs. Score errors are MAE in runs. The calibration study required 100 earlier forecasts per cohort and horizon. The residual median used 100 zero residuals for shrinkage. Missing or zero adjustments keep the original estimate.

| Horizon | Metric | n | Eligible for fit | Original | Adjusted |
|---|---|---|---|---|---|
| 10 | MAE | 795 | 215 | 13.7281879 | 13.7281879 |
| 12 | MAE | 536 | 0 | 15.8368298 | 15.8368298 |
| 15 | MAE | 386 | 0 | 19.4642391 | 19.4642391 |
| 2 | MAE | 1034 | 605 | 4.5220284 | 4.5220284 |
| 3 | MAE | 1024 | 598 | 5.7842681 | 5.7842681 |
| 5 | MAE | 998 | 578 | 8.2903426 | 8.2903426 |
| 6 | MAE | 829 | 463 | 9.0867615 | 9.0867615 |
| ball | Brier | 1047 | 613 | 0.6248241 | 0.6251264 |
| chase | Brier | 411 | 0 | 0.1500443 | 0.1500443 |
| innings | MAE | 784 | 528 | 24.3942003 | 24.3942003 |
| match | Brier | 512 | 0 | 0.4371587 | 0.4371587 |
| next | MAE | 1045 | 612 | 3.0290173 | 3.0290173 |
| current | MAE | 647 | 307 | 2.8223994 | 2.8223994 |

No match-winner fit met the sample threshold. A separate fixed sensitivity check raised every winner probability to power 0.95 and renormalized. It lowered Brier from 0.437159 to 0.436450 on 512 forecasts but worsened log loss from 0.633059 to 0.634291. On 465 later T20 forecasts both metrics worsened. No approval followed. No named Test-session target was present. Rolling overs are not evidence for Test sessions.

## 5. Production inference equivalence

Both implementations had matching installed and staged SHA-256 pins. In 32 comparisons using both innings from eight earlier development games and prospective rule gates, every probability, interval, selected method and captured simulation trace matched. The sample included 20 ensemble and 12 boosting selections. Alternate execution order and 1,000 draws per state were retained. The existing fast implementation was quicker in 28 pairs. Median changed from 268.20 to 223.55 ms and p95 from 585.42 to 446.25 ms. The low-priority process shared the machine with other work. These are local computation times. The original 117-position benchmark used different dates and machine load. Neither measures live event-to-screen latency.

## 6. Automation and remaining evidence

Read-only journal inspection found nine evaluated artifacts, including two local starts and seven verified imports. The live reward table contained zero receipts at inspection. In an isolated fixture, the scheduler planned an experiment, calibrated candidates, evaluated six engines and joint arms, wrote a sealed artifact and skipped unchanged and rewrapped samples. Tests covered independent-source guards, reward calculations, cooldowns, promotion, demotion and resource limits with synthetic evidence. No live promotion, demotion or cross-worker credit was observed.

The laptop job now reuses the same features for additional research on eligible new signatures. It preserves the previous snapshot and checks matching anchor scores. Worker-specific effects, joint contrasts, horizon diagnostics and calibration alternatives remain research-only. Advisor cards use evidence of missing observations, independent clocks, worsening calibration, memory pressure or delayed issue. They authorize no purchase or deployment.

Evidence files in this folder include results.json, plan.json, audit.json and paired.json. The JSON contains exact sample counts, SHA-256 pins, full supported slices, before and after values and the two separate evaluation panels.
