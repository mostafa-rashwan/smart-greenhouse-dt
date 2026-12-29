# Defence Q&A (45 questions)

Short answers the whole team should be able to give. Numbers from `report/tables/`.

## A. Concept and scope

1. **What makes this a digital twin and not just a dashboard?** Data flows both ways: telemetry updates the
   model's state every 5 s (Kalman filter), and the model's controller sends commands back to the actuators. A
   dashboard only displays data; an offline model has no live data.
2. **Why simulate instead of building hardware?** Two-day project, no budget, and simulation lets us know the
   true physics (parameter recovery) and compare controllers on identical weather. The firmware is real and
   runs in Wokwi; it supports real sensors with `SENSOR_SOURCE=SRC_HW`.
3. **Isn't the RMSE meaningless against your own simulator?** It would be if the twin equalled the simulator.
   The truth has two thermal nodes, heater lag, clouds and sensor noise; the twin has one node and never sees
   the truth parameters. The RMSE measures identification quality and structural model error, not agreement
   with a real greenhouse; we say so explicitly.
4. **What can't the simulation prove?** That a first-order model fits a real greenhouse, real sensor drift and
   Wi-Fi problems, real actuator power and safety.
5. **What are the five layers?** Physical (simulated plant), edge (ESP32), communication (MQTT), model/data
   (twin, calibration, InfluxDB), application (Grafana, Node-RED).

## B. Data flow and MQTT

6. **Walk us through one sample.** Plant steps every 1 s → edge samples every 5 s → `telemetry` → twin runs KF
   update + 30-min forecast + controller → `twin/predict` (and `cmd` if a decision changes) → edge applies,
   publishes `state` → recorder writes everything to InfluxDB → Grafana/Node-RED display.
7. **Topic structure?** `course/{TEAM_ID}/greenhouse/<telemetry|cmd|state|status|alarm|twin/predict|...>`. The
   team id isolates teams on the public broker.
8. **Why QoS 0 for telemetry but QoS 1 for commands?** A lost sample is replaced 5 s later and the filter
   tolerates gaps; a lost command would leave an actuator wrong.
9. **Why is `state` retained?** A dashboard or twin that connects later immediately gets the current actuator
   state without waiting for the next change.
10. **What is the LWT for?** The broker publishes `status: offline` if the edge or twin disconnects
    unexpectedly, so others know.
11. **Why JSON with a version field?** Human-readable, easy in Python, C++ (ArduinoJson) and Node-RED; `"v": 1`
    allows schema evolution. Schemas are checked in tests.
12. **What timestamp does the twin use?** The message `ts` in epoch ms, never its own clock, so it works the same
    in real time, time-lapse and batch, and gaps are handled exactly.
13. **What latency did you measure?** Telemetry → prediction 25.6 ms mean (p95 43.8); command → state 27.0 ms
    mean (p95 47.2), local broker. Far below the 5-s period.
14. **Why 5-s sampling?** The thermal time constant is about 5000 s; 5 s is three orders faster, enough for the
    filter and cheap in messages (17 280 per day).
15. **Command precedence?** Safety first; `mode` applied first; dashboard/CLI `set` → manual; twin `set` only in
    twin mode without fallback, else rejected with a reason; rules in rule mode.

## C. Model

16. **Write the twin equation.** `dT/dt = (1 + c_f·u_fan)/τ · (T_out − T) + k_h·u_heater + g_l·L + b`.
17. **Physical meaning of each parameter?** τ envelope time constant; c_f how much the fan multiplies air
    exchange; k_h heater heating rate; g_l heat per klux of light; b unmodelled bias.
18. **Why does the fan multiply the exchange term instead of subtracting heat?** The fan swaps inside air for
    outside air faster. Heat flow is proportional to (T_out − T) times the exchange rate. If it is hotter outside,
    the fan warms the greenhouse; an additive cooling term would get that wrong.
19. **What is zero-order hold / exact discretisation?** Inputs are constant between samples, so the ODE has a
    closed-form solution: `T(t+Δ) = T_eq + (T − T_eq)·exp(−aΔ)`. Exact for any Δ, no Euler error, handles gaps.
20. **Why first order?** It is the catalogue requirement, has five identifiable parameters, and is explainable.
    The cost is structural error in heater transients.
21. **Why is fitted τ (5061 s) so different from the truth's 900 s?** The truth's 900 s is the air-only envelope;
    the twin has no thermal-mass node, so it fits a longer effective time constant that includes the slow mass.
    Steady gains (heater 10.76 vs 10.8 °C) and fan effect (2.82 vs 3) are recovered well.
22. **How did you calibrate?** Four training experiments (free response, heater steps, fan steps, random
    switching); equation-error least squares for a start, then output-error fit by simulating the model with
    `scipy least_squares` (soft-L1, bounds, 5 starts). Standard errors from the Jacobian.
23. **Why output error and not just regression on ΔT/Δt?** Finite differences amplify sensor noise; output error
    fits what we actually use: multi-step simulation.
24. **How do you know the fitter didn't cheat?** It never imports the truth parameters (a test checks the import
    graph) and validation uses different weather seeds.

## D. Kalman filter

25. **Explain the Kalman filter in one sentence.** Predict with the model, then correct toward the measurement in
    proportion to how much you trust each: `K = P/(P + R)`.
26. **What are q and R?** R = 0.09 °C² is the sensor noise variance (σ 0.3 °C); q = 1e-3 °C²/s is how fast model
    uncertainty grows, chosen by maximum likelihood of the one-step innovations on E1 to E4.
27. **What happens with a missing reading?** Predict only; if the gap exceeds 60 s, reset P = 1 so the next
    measurement is trusted strongly.
28. **What is the downside of a small q?** The filter trusts the model; when the plant changes (fan failure, W3)
    the estimate follows slowly. We saw it: with q = 1e-6 the estimate was further from the true temperature than
    the raw sensor (0.39 vs 0.25 °C on E5). With q = 1e-3 it is about 0.21 °C.
29. **What is the innovation used for?** z − x⁻ gives the 1-step error (0.169 °C on E5) and is the natural fault
    signal.

## E. Forecast and RMSE

30. **How is the 30-min RMSE defined?** Each forecast is stored with target time issue + 30 min; when the
    measurement for that time arrives the pair enters a rolling window of 360 pairs; RMSE over that window. It is
    the error a user of the live twin sees.
31. **Results?** Live 30-min RMSE 0.792 °C on E5 (target < 1.0 met) and 1.003 °C on E6 (just missed). On ten more unseen
    days: 0.73 °C in rule mode and 1.02 °C in twin mode; assuming no change gives 1.07 and 1.12 °C.
32. **Why did E6 miss?** Night heater pulses: the truth's lamp warm-up and thermal mass make the air overshoot
    faster than one node can; with no switch the error is 0.499 °C, with a switch 2.439 °C.
33. **What is a policy-aware forecast?** The forecast simulates the controller that is really active (edge rules,
    the twin's own controller, or held actuators in manual), instead of assuming actuators stay as they are.
    Holding them would give 1.144 °C on E5 instead of 0.792.
34. **What assumptions about the weather over the horizon?** Outdoor temperature continues its 15-min trend
    (clipped ±2 °C/h); light stays at its 5-min mean.

## F. Control and safety

35. **How does the predictive controller decide?** It forecasts 30 min ahead with everything off; fan on if that
    forecast > 29 °C or now > 30 °C, off when forecast < 27 and now < 28.5; heater similar (17 / 16, 19.5 / 18);
    120-s dwell; heater never with fan; every command has a reason.
36. **Results vs rules?** Degree-minutes outside 18 to 30 °C: rules 931, twin 91; fan+heater switches 62 → 46;
    heater on 1.18 → 3.64 h.
37. **Why does the twin use more heater energy?** It keeps the night inside the band instead of letting it sag to
    about 16 °C; comfort costs energy. MPC with an energy term is future work.
38. **What safety runs on the edge?** Heater off ≥ 35 °C, fan forced ≥ 38 °C, heater off after 3 null readings,
    fan/heater interlock, pump max 30 s then 60 s lock-out. Safety wins over every mode.
39. **What is the watchdog?** In twin mode, if no prediction for 30 s, the edge sets fallback, raises
    TWIN_OFFLINE and uses its own rules; the next prediction clears it. Tested end to end.
40. **Why keep rules on the edge at all?** The network or twin can fail; the greenhouse must stay safe without
    them. The twin advises, the edge decides last.

## G. Hardware and implementation

41. **Why ADC1 pins for analog sensors?** ADC2 cannot be used while Wi-Fi is active on the ESP32.
42. **Why a logic-level MOSFET for the grow light?** PWM dimming needs fast switching, which a relay cannot do;
    IRLZ44N turns on from a 3.3 V gate. Pull-down keeps it off during boot.
43. **Why flyback diodes?** A motor's inductance produces a voltage spike when switched off; the diode clamps it
    to protect the relay contacts.
44. **Power supply?** Worst case 3.87 A at 12 V (46.5 W) → 12 V / 5 A adapter; 5 V rail 0.49 A → buck ≥ 2 A.
45. **How do you keep the firmware and Python edge identical?** One written spec (`edge_logic.md`) with an
    executable scenario table. The table is replayed automatically against the Python edge; the firmware is a
    line-by-line port, checked by compiling, by a script that compares pins and thresholds in `config.h` with the
    Wokwi diagram and the spec, and by the live Wokwi run (T12).
