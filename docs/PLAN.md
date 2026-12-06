# Smart Greenhouse Climate Digital Twin: 2-Day Build Plan (Simulation-First, Zero Purchases)

**Catalogue reference:** Project 1, Smart Greenhouse Climate Digital Twin (Beginner, Digital Twin two-way targeted)
**Constraint:** finished in exactly 2 days. All code is written by Claude Code agents. Nothing is bought.
**Plan version:** v2.0 (2026-12-06). It replaces `Smart_Greenhouse_Digital_Twin_Plan.md`. Its 7-day timeline is dropped.
**How to use this file:** commit it to the repo as `docs/PLAN.md`. Give a Claude Code agent one prompt: *"Read docs/PLAN.md sections 8 and 9, then implement task T0X exactly as specified. Do not ask questions; where the plan is silent, choose the simplest option and write it down in the task's NOTES.md entry."*

---

## 0. الملخص بالعربي (للفريق)

**الحكم على الخطة القديمة:** الفكرة العامة سليمة: الـ 5 layers، الـ topics، الـ gap analysis، وربطها بالـ rubric، وجلسات الفهم. لكن فيها مشاكل هندسية حقيقية:

1. موديل المروحة غلط فيزيائياً. `- c·u_fan` معناها إن المروحة بتبرّد بمعدل ثابت لحد ما توصل لأقل من حرارة الجو برّه، وده مستحيل. المروحة لازم تزوّد معدل التبادل مع الهوا الخارجي.
2. الشمس (اللي هي أكبر مصدر حرارة للصوبة) مش موجودة في الموديل، مع إنكم بتقيسوا الإضاءة. كمان `T_amb` بتتقاس مرة واحدة، وده غلط لأنها بتتغير طول اليوم.
3. التحكم التنبؤي بيعمل forecast بحالة الـ actuators الحالية. فالمروحة تشتغل، فالتنبؤ يقول "هتبرد"، فتطفي، فترجع تشتغل: oscillation.
4. الـ ESP32 والـ twin الاتنين بيبعتوا أوامر في وضع auto، فبيتخانقوا. ومفيش watchdog لو الـ twin وقع.
5. الـ RMSE لخطوة واحدة (5 ثواني) دايماً هيطلع صغير جداً ومش بيثبت حاجة. لازم نقيس RMSE على تنبؤ 30 دقيقة، وعلى داتا validation منفصلة.
6. الـ calibration والـ RMSE كانوا معتمدين على hardware حقيقي (يوم 3 و4)، وده مستحيل في يومين ومن غير شراء.

**هل محتاجين نشتري حاجة؟ لأ، صفر.** الـ hardware كله هيبقى simulation:
- **Python virtual greenhouse**: فيزياء الصوبة + sensors بـ noise واقعي + actuators، وبينشر على MQTT زي الجهاز الحقيقي بالظبط.
- **Wokwi**: firmware الـ ESP32 الحقيقي (C++) شغال على ESP32 متشبّه، ومتوصل بنفس الفيزياء عن طريق MQTT bridge.
- **Tinkercad مش مفيد هنا** لأنه ما فيهوش ESP32 ولا DHT22. الـ schematic هيتعمل من Wokwi + كود Python (schemdraw).

الحاجة الوحيدة اللي ممكن تجبركم تشتروا: لو الدكتور صمّم إن لازم يكون فيه prototype حقيقي. اسألوه النهارده. لو قال لازم، أقل حاجة هي ESP32 + DHT22 (تقريباً 500 جنيه)، وتفاصيلها في القسم 3.

**الصراحة في الـ report:** الـ RMSE على داتا simulated بيثبت إن الـ pipeline (calibration + model + prediction + control) شغال صح، وبيقيس الخطأ الناتج من إن الـ twin موديل أبسط من "الحقيقة". لكنه ما بيثبتش دقة على صوبة حقيقية. هنكتب ده بوضوح في الـ report، وهنحوّله لميزة: نقدر نقيس "parameter recovery"، وده مستحيل في الواقع (القسم 4).

**الـ Deliverable:** الملف ده. فيه architecture كاملة، وفيه 16 تاسك (T00 لـ T15) لـ Claude Code. كل تاسك فيه الملفات، والـ contracts، والخطوات، والـ acceptance، وأمر verify. وفيه جدول يومين بالتوازي (القسم 10).

---

## 1. Review of the Old Plan

### 1.1 What to keep

| Item | Why it is good |
|---|---|
| Five-layer architecture, catalogue topic convention | Matches catalogue sections 2.1 and 2.2 exactly |
| Gap analysis vs. catalogue | Correct method; most gaps are still valid |
| Rubric and report mapping (sections 11 to 13) | Complete and correct |
| "Claude writes, team understands" sessions + Q&A doc | Essential for the defence; kept in section 11 |
| What-if mode idea | Required by the rubric ("what-if scenario"); kept and formalised |
| ADC1-only pins, active-LOW relay warning | Correct hardware hygiene; kept in firmware spec |

### 1.2 Flaws and fixes

| # | Flaw in old plan (and catalogue template A.2) | Consequence | Fix in this plan |
|---|---|---|---|
| F1 | Fan modelled as constant cooling `−c·u_fan` | Model predicts the fan can cool the box below outdoor temperature forever; 30-min forecast diverges | Fan multiplies the outdoor exchange rate: `(T_out − T)(1 + c_f·u_fan)/τ` (section 6.2). Still a first-order lumped model |
| F2 | No solar/light term; `T_amb` "measured once" | The dominant heat input of any greenhouse is missing; forecast error grows all day | Add `g_L·lux` term; measure outdoor temperature every sample (second DHT22, free in simulation) |
| F3 | Forecast uses the **current** actuator state to decide | Fan ON → forecast drops → fan OFF → forecast rises → chattering limit cycle | Decide on the **do-nothing** forecast with hysteresis + minimum dwell time (section 6.5) |
| F4 | In `auto`, both ESP32 hysteresis and twin commands are accepted; twin publishes commands every 5 s | Two controllers fight; command flood on the broker | Explicit modes `manual` / `rule` / `twin`; single authority; commands only on change; ESP32 watchdog falls back to `rule` if twin is silent 30 s |
| F5 | RMSE undefined; template computes 1-step (5 s) error | 5-s error is trivially ≈ sensor noise, so "RMSE < 1 °C" proves nothing | Report three metrics: 1-step, **30-min-ahead forecast RMSE**, open-loop simulation RMSE, all on held-out data; plus RMSE-vs-horizon curve |
| F6 | "Keep 30 % aside" (random split implied) | Temporal leakage; optimistic RMSE | Split **by experiment/day**: train on E1 to E4, validate on E5 and E6 (different weather seed) |
| F7 | Fixed blend `0.7·pred + 0.3·meas` | Unjustified gain; examiners will ask why 0.7 | Scalar Kalman filter with R from DHT22 datasheet, Q tuned on training data |
| F8 | `dt` from wall-clock receive time; `ts = millis()` | Jitter enters the model; impossible to measure latency or align in InfluxDB | Epoch-ms `ts` from device (NTP in Wokwi, sim clock in Python); model uses payload `ts`; exact (ZOH) discretisation handles any `dt` |
| F9 | Pump ON until soil > 60 % | Sensor lag gives overwatering | Pulsed watering (10 s pulse, 120 s soak) + 30 s max-run safety on edge |
| F10 | No heater/fan interlock, no command ack, no online status | Wasted energy, unverifiable control, silent failures | Interlock on edge; `state.last_cmd` ack; LWT `status` topics |
| F11 | Twin traffic over public HiveMQ | Shared, unreliable, public | Local Mosquitto for everything; bridge only Wokwi traffic, per-topic one-way |
| F12 | Grow light on/off on GPIO 2 | GPIO 2 is a boot-strapping/onboard-LED pin; catalogue asks for MOSFET PWM | LEDC PWM on GPIO 32 (0 to 100 %) |
| F13 | Critical path depends on buying, wiring and calibrating hardware (days 3 and 4) | Impossible in 2 days with zero purchases | Python virtual plant (truth model ≠ twin model) generates realistic noisy data; Wokwi runs the real firmware |
| F14 | Built on a third-party repo (PhaNguyxn/SmartGreenhouse) | Refactoring someone else's structure costs more than writing fresh to our contracts; licence/attribution risk | Write firmware fresh to our contract (≈1 agent-hour). Cite the repo only as inspiration if anyone looked at it |
| F15 | InfluxDB version unspecified | `influxdb-client` targets InfluxDB 2.x; InfluxDB 3 uses a different client | Pin `influxdb:2.10.1` |

---

## 2. Requirements Traceability (Catalogue Project 1)

| Catalogue requirement | Where satisfied | Evidence produced |
|---|---|---|
| T, RH, soil, light every 5 s to MQTT, JSON | T02 virtual edge, T04 firmware | `telemetry` messages, rate test in T10 |
| First-order thermal model | T03 `twin/model.py` | Equation in report ch. 5 |
| Calibrate against measured data | T06 calibration | `params.json`, fit plots, parameter-recovery table |
| Fan, heater lamp, pump from rule logic **and** dashboard | T02/T04 edge logic, T07 twin controller, T09 Node-RED | Mode switch demo, `state` acks |
| Predicted vs measured, RMSE | T07 publishes, T08 Grafana, T11 figures | Chart + RMSE < 1 °C on validation (30-min horizon) |
| Live plots of 4 variables | T09 Node-RED, T08 Grafana | Screenshots |
| Automatic fan/pump actions | T07 + T11 | Experiment logs |
| What-if simulation | T07 `whatif`, T09 page | What-if chart |
| DT maturity: two-way | cmd path twin → edge | Latency + ack evidence |
| Report ch. 4 hardware (BOM, schematic, wiring, power budget) | T13 (virtual prototype) | Wokwi screenshot, schemdraw schematic, reference BOM |
| Dataset CSV | T06, T11, recorder | `data/**.csv` |

---

## 3. Tools and Purchases

### 3.1 Purchases: **none**

Every catalogue component is replaced at zero cost:

| Catalogue part | Replacement | Where |
|---|---|---|
| ESP32 DevKit V1 | Wokwi simulated ESP32 running our real firmware; Python virtual edge (same logic) for fast runs | T04, T02 |
| DHT22 | Wokwi DHT22 part; Python sensor model with datasheet noise | T04, T01 |
| Capacitive soil sensor v1.2 | Wokwi potentiometer (raw ADC); Python raw-ADC model | T04, T01 |
| BH1750 | Wokwi has **no BH1750** (verified on Wokwi supported-hardware list); Wokwi photoresistor converted to lux; Python BH1750 model (1-lux resolution) | T04, T01 |
| Fan, heater lamp, pump (relays) | Wokwi relay modules + LEDs; Python actuator models with physical effect | T04, T01 |
| LED grow strip (MOSFET PWM) | Wokwi LED with LEDC PWM; Python grow-light model | T04, T01 |
| Greenhouse box | Python 2-node thermal/humidity/soil physics (the "truth") | T01 |

### 3.2 Free software to install (one time, about 30 min)

| Tool | Version pinned / checked 2026-12-06 | Purpose |
|---|---|---|
| Claude Code | latest | Writes all code |
| Git | any | Repo, worktrees for parallel agents |
| Docker Desktop (+ WSL2 on Windows) | latest | Mosquitto, InfluxDB, Grafana, Node-RED |
| Python | 3.12 or 3.13 | Simulator, twin, calibration |
| VS Code + PlatformIO extension (or `pip install platformio==6.2.0`) | PlatformIO 6.2.0 | Compile ESP32 firmware locally |
| Wokwi account (free) at wokwi.com | n/a | Run the firmware in a browser |
| MQTT Explorer (optional) | any | Watch topics while debugging |

**Windows users:** run everything inside WSL2 (Ubuntu). `make` targets assume a POSIX shell.

### 3.3 The only conditional purchase

Nothing is technically unavoidable. The single risk is **course policy**: rubric row "Hardware Implementation 15 %: working prototype, schematic, BOM". A virtual prototype gives a schematic, BOM and a running circuit in Wokwi, but not a physical object or photos of one.

- **Day 1, first hour, human action:** ask the instructor: *"May the physical layer be simulated (Wokwi ESP32 + physics-based virtual greenhouse), with a reference BOM and schematic?"*
- If the answer is **yes**, buy nothing.
- If the answer is **no**, the minimum purchase is **ESP32 DevKit V1 + one DHT22 + jumper wires** (about 500 EGP using the old plan's price list; prices not re-verified). This adds real temperature data. Use an existing desk lamp switched by hand as the heater (no mains wiring), log heater on/off manually, and run the same T06 calibration on the real CSV. The firmware already supports `SENSOR_SOURCE=HW`. Everything else stays simulated.

### 3.4 Why not Tinkercad

Tinkercad Circuits has no ESP32, no DHT22 and no network, so it cannot run this firmware or MQTT. Use it only if the instructor explicitly wants a Tinkercad drawing; otherwise the schematic comes from T13 (`schemdraw` script) plus the Wokwi diagram.

---

## 4. What a Simulated Plant Can and Cannot Prove (write this in the report)

**It can prove:**
1. The complete digital-twin pipeline works end to end: acquisition at 5 s, MQTT/JSON, model update, prediction, two-way control, storage, dashboards, what-if.
2. The calibration method works: least-squares identification recovers parameters from noisy data. In simulation the true physics is known, so we report **parameter recovery** and **structural model error**, which is impossible with a real greenhouse.
3. Controller benefit: predictive vs rule-based control compared on **identical weather** (same random seed), which a physical experiment cannot repeat.
4. Robustness: sensor dropouts, noise, twin crash (watchdog fallback), message loss.

**It cannot prove:**
1. That the first-order model fits a *real* greenhouse. The RMSE is measured against a synthetic "truth".
2. Real sensor behaviour (DHT22 drift, soil-sensor corrosion, Wi-Fi dropouts) beyond what we modelled.
3. Real actuator power and safety.

**How we keep the RMSE honest (mandatory rules):**
- The truth plant (`plant/truth_params.yaml`) is a **2-node** model (air + thermal mass) with heater warm-up lag, humidity and soil dynamics, cloud noise and sensor noise. The twin is a **1-node** model. The mismatch is deliberate, so the RMSE is not zero by construction.
- Truth parameters are **frozen** after T01 merges. The twin, calibration and controller code must never import them (enforced by a test). Only `tests/` and the parameter-recovery table may read them.
- RMSE is reported on held-out experiments with a different weather seed.
- Sensor noise comes from datasheet values (DHT22 ±0.5 °C accuracy, 0.1 °C resolution; BH1750 1-lux resolution), plus bias, quantisation, dropouts (0.2 %) and timestamp jitter.

**Suggested report paragraph (Ch. 5 and Ch. 7, Limitations):**
> "Because no physical prototype was built, the physical layer was replaced by a higher-order virtual greenhouse whose parameters are hidden from the twin. The twin's first-order model was calibrated blind on noisy synthetic sensor data and validated on separate experiments with different weather. The reported RMSE therefore quantifies identification quality and structural model error, not agreement with a real greenhouse. Validating on physical hardware is listed as future work; the firmware already supports real sensors (`SENSOR_SOURCE=HW`)."

---

## 5. Architecture

### 5.1 Five layers

| Layer | Implementation (simulation-first) |
|---|---|
| 1. Physical | `ghdt.plant`: 2-node thermal + humidity + soil physics, weather (diurnal sun + clouds + outdoor temperature), sensor models (DHT22 ×2, capacitive soil raw ADC, BH1750), actuator models (fan, heater lamp with warm-up, pump, PWM grow light) |
| 2. Edge / Device | Two interchangeable implementations of **one spec** (`contracts/edge_logic.md`): (a) `ghdt.edge` Python virtual ESP32, (b) `firmware/` C++ ESP32 firmware running in Wokwi. 5-s sampling, filtering, modes, local safety, watchdog |
| 3. Communication | MQTT 3.1.1 on local Mosquitto 2.0.23; JSON payloads with schema version; LWT status; optional per-topic bridge to `broker.hivemq.com` for Wokwi |
| 4. Data & Model | `ghdt.twin`: first-order model + Kalman filter + 30-min forecast + RMSE + predictive controller + what-if; `ghdt.calib`: least-squares identification; `ghdt.recorder`: InfluxDB 2.10 + CSV |
| 5. Application | Node-RED 4.1 + `@flowfuse/node-red-dashboard` 1.38.0 (live control, what-if); Grafana 12.4 (measured vs predicted, RMSE, history) |

### 5.2 Run modes

| Mode | Physical layer | Edge | Clock | Use |
|---|---|---|---|---|
| **A. Python live** (default demo) | `ghdt.plant` | `ghdt.edge` (in the same process) | Sim clock, `--speed 1` (real time) or `--speed 10` (time-lapse) | Dashboards, video |
| **B. Wokwi SIL** | `ghdt.plant --edge external` publishes `sim/env` | Real firmware in Wokwi reads `sim/env` (`SENSOR_SOURCE=PLANT`) | Wall clock, speed 1 | Proves the real firmware closes the loop |
| **C. Wokwi standalone** | Wokwi sliders (DHT22, pot, LDR) | Real firmware (`SENSOR_SOURCE=HW`) | Wall clock | Functional test of wiring and firmware |
| **D. Batch (offline)** | `ghdt.plant` | `ghdt.edge` | Virtual, as fast as CPU | Calibration datasets, experiments, figures; no MQTT |

The twin always uses message `ts`, never its own clock, so it works identically at any speed.

### 5.3 Data flow

```mermaid
flowchart LR
  subgraph L1[Physical - simulated]
    PL[ghdt.plant<br/>2-node physics + weather]
    SEN[Sensor models<br/>DHT22 x2, soil ADC, BH1750]
    PL --> SEN
  end
  subgraph L2[Edge]
    EDGE[ghdt.edge virtual ESP32<br/>or Wokwi firmware]
  end
  SEN --> EDGE
  EDGE -- actuators --> PL
  EDGE -- telemetry / state / alarm / status --> BR[(Mosquitto)]
  BR -- cmd --> EDGE
  BR --> TWIN[ghdt.twin<br/>KF + model + forecast + controller]
  TWIN -- twin/predict, cmd, alarm --> BR
  BR --> REC[ghdt.recorder] --> DB[(InfluxDB 2.10)] --> GRAF[Grafana]
  BR <--> NR[Node-RED Dashboard 2]
  BR <-. bridge, Wokwi only .-> HMQ[(broker.hivemq.com)] <-.-> WOK[Wokwi ESP32]
```

### 5.4 MQTT contract

Prefix `P = course/{TEAM_ID}/greenhouse` (catalogue section 2.2). `TEAM_ID` comes from `.env`; use something unique such as `gh-x7k2q` because the bridge touches a public broker.

| Topic | Publisher → Subscriber | QoS | Retained | Rate |
|---|---|---|---|---|
| `P/telemetry` | edge → twin, recorder, Node-RED | 0 | no | every 5 s (sim time) |
| `P/cmd` | twin, Node-RED → edge | 1 | no | on change only |
| `P/state` | edge → all | 1 | **yes** | on change + every 60 s |
| `P/status` | edge (LWT) → all | 1 | yes | connect / LWT |
| `P/alarm` | edge, twin → all | 1 | no | on event (rate-limited 1/min per code) |
| `P/twin/predict` | twin → all (edge uses it as heartbeat) | 0 | no | once per telemetry |
| `P/twin/status` | twin (LWT) → all | 1 | yes | connect / LWT |
| `P/twin/whatif/req` | Node-RED → twin | 1 | no | on demand |
| `P/twin/whatif/res` | twin → Node-RED | 1 | no | on demand |
| `P/sim/env` | plant → Wokwi firmware (mode B only) | 0 | no | every 5 s |
| `P/sim/truth` | plant → recorder only | 0 | no | every 5 s |

`status`, `twin/status`, `twin/whatif/*` and `sim/*` extend the catalogue convention; justify them in report ch. 3. **The twin must never subscribe to `sim/truth`** (enforced by a test).

### 5.5 JSON payloads (schema v1)

All payloads carry `"v": 1` and `ts` = epoch **milliseconds** (int). JSON Schemas live in `contracts/schemas/*.schema.json`; examples in `contracts/examples/`. `null` means "sensor read failed".

**telemetry**
```json
{"v":1,"dev":"gh-edge-01","src":"pysim","seq":1234,"ts":1765015200000,
 "temp":27.4,"hum":61.2,"soil":42.3,"soil_raw":2238,"lux":5400,
 "t_out":24.1,"h_out":55.0,
 "act":{"fan":0,"heater":0,"pump":0,"grow":40},
 "mode":"twin","fallback":false}
```
`src` ∈ {`pysim`,`wokwi`,`hw`}. `soil` is % of calibrated range (raw 3000 = 0 %, raw 1200 = 100 %). `grow` is PWM duty 0 to 100. `mode` ∈ {`manual`,`rule`,`twin`}.

**cmd**
```json
{"v":1,"id":"dash-8f3a2c","src":"dashboard","ts":1765015203000,
 "mode":"manual","set":{"fan":1,"grow":60}}
```
At least one of `mode`, `set`. `src` ∈ {`twin`,`dashboard`,`cli`}. `id` unique string ≤ 32 chars.

**state** (retained)
```json
{"v":1,"dev":"gh-edge-01","ts":1765015203100,
 "act":{"fan":1,"heater":0,"pump":0,"grow":60},
 "mode":"manual","fallback":false,
 "last_cmd":{"id":"dash-8f3a2c","accepted":true,"reason":null},
 "safety":[]}
```
`safety` lists active overrides: `HEATER_CUTOFF`, `FAN_FORCED`, `PUMP_LOCKOUT`, `SENSOR_FAIL_SAFE`, `INTERLOCK`.

**status / twin/status** (retained, LWT)
```json
{"v":1,"ts":1765015200000,"online":true,"dev":"gh-edge-01","fw":"1.0.0"}
```

**twin/predict**
```json
{"v":1,"ts":1765015200000,"seq":1234,
 "t_meas":27.4,"t_est":27.5,"t_pred_1step":27.48,
 "h_s":1800,"t_pred_h":30.4,"t_pred_h_off":30.4,"t_pred_h_for_now":27.1,
 "rmse_1step":0.21,"rmse_h":0.74,"n_h":120,
 "traj":[[1765015200000,27.5],[1765015260000,27.6]],
 "params":{"tau":812.0,"c_f":2.9,"k_h":0.0115,"g_l":0.00016,"b":0.0002},
 "decision":{"fan":1,"reason":"T_off(+30m)=30.4 > 29.0"}}
```
- `t_pred_h`: forecast at `ts + h_s` with current actuators. `t_pred_h_off`: same with all actuators off (the decision variable).
- `t_pred_h_for_now`: the forecast issued `h_s` ago **for this instant** (null until available). This is the value plotted against `t_meas` in the "predicted vs measured" chart, and the source of `rmse_h`.
- `traj`: 31 points, one per minute, current-actuator forecast.
- `decision`: null when no command was sent this step.

**alarm**
```json
{"v":1,"ts":1765015200000,"src":"edge","code":"OVERHEAT","severity":"crit","value":35.2,"msg":"T >= 35.0, heater cut off"}
```
Codes: `OVERHEAT` (T ≥ 35), `UNDERTEMP` (T ≤ 12), `SOIL_DRY` (soil < 20), `SENSOR_FAIL` (3 consecutive nulls), `TWIN_OFFLINE` (edge watchdog), `FORECAST_OVERHEAT` (twin: `t_pred_h_off` > 32), `FORECAST_FROST` (twin: `t_pred_h_off` < 10), `DEVICE_OFFLINE` (twin: no telemetry 30 s).

**twin/whatif/req** and **res**
```json
{"v":1,"id":"wi-01","h_s":1800,"act":{"fan":1,"heater":0,"grow":0},"t_out":null,"lux":null}
{"v":1,"id":"wi-01","ts":1765015200000,"h_s":1800,
 "traj":[[1765015200000,27.5]],"baseline_traj":[[1765015200000,27.5]],
 "t_end":25.9,"baseline_t_end":30.4}
```
`t_out`/`lux` null mean "use the twin's own exogenous assumption".

**sim/env** (mode B: raw values the firmware treats as its sensor readings)
```json
{"v":1,"ts":1765015200000,"temp":27.4,"hum":61.2,"soil_raw":2238,"lux":5400,"t_out":24.1,"h_out":55.0}
```

**sim/truth** (evaluation only)
```json
{"v":1,"ts":1765015200000,"T_a":27.31,"T_m":26.02,"rh":60.4,"soil":42.9,"S":410.5,"T_out":23.9,"heater_h":0.0}
```

### 5.6 Command precedence (identical in Python edge and firmware)

1. **Safety** always wins (section 6.6).
2. `cmd.mode` is applied first, if present.
3. `cmd.set` from `src=dashboard|cli` without `mode` switches mode to `manual`, then applies.
4. `cmd.set` from `src=twin` is applied **only** when `mode == "twin"` and `fallback == false`; otherwise rejected with reason `"not in twin mode"` or `"fallback active"`.
5. In `rule` mode, the edge's own hysteresis rules drive fan/heater/pump each sample.
6. In `twin` mode, if no `twin/predict` arrives for 30 s (sim time), `fallback = true` and rule logic drives; alarm `TWIN_OFFLINE`. It clears automatically on the next `twin/predict`.
7. Every command produces a `state` publish with `last_cmd`.

### 5.7 InfluxDB schema (org `course`, bucket `greenhouse`)

| Measurement | Tags | Fields | Writer |
|---|---|---|---|
| `telemetry` | `dev`, `src`, `mode` | `temp,hum,soil,soil_raw,lux,t_out,h_out,fan,heater,pump,grow,fallback` | recorder |
| `twin` | `team` | `t_meas,t_est,t_pred_1step,t_pred_h,t_pred_h_off,t_pred_h_for_now,rmse_1step,rmse_h` | recorder |
| `command` | `src` | `id`, `payload` (string) | recorder |
| `state` | `mode` | `fan,heater,pump,grow,fallback,accepted` | recorder |
| `alarm` | `code`, `severity`, `src` | `value`, `msg` | recorder |
| `truth` | n/a | `T_a,T_m,rh,soil,S,T_out` | recorder |

Point time = message `ts` (ms precision). Null fields are skipped.

### 5.8 Repository layout

```
greenhouse-dt/
├── README.md
├── CLAUDE.md                       # copy of section 8 (agent rules)
├── docs/PLAN.md                    # this file
├── docs/NOTES.md                   # each task appends decisions here
├── pyproject.toml                  # package "ghdt", src layout, console scripts
├── Makefile
├── .env.example
├── docker-compose.yml
├── docker/python.Dockerfile
├── docker/nodered.Dockerfile
├── contracts/
│   ├── topics.md
│   ├── edge_logic.md               # the single spec both edges implement
│   ├── influx.md
│   ├── schemas/{telemetry,cmd,state,status,alarm,predict,whatif_req,whatif_res,sim_env,sim_truth}.schema.json
│   └── examples/*.json             # one valid example per schema
├── src/ghdt/
│   ├── common/{settings.py,topics.py,schemas.py,interfaces.py,mqttio.py,clock.py,ids.py}
│   ├── plant/{truth_params.yaml,params.py,weather.py,physics.py,sensors.py,plant.py}
│   ├── edge/{logic.py,node.py}
│   ├── twin/{model.py,kf.py,forecast.py,metrics.py,controller.py,whatif.py,engine.py,service.py,params.json}
│   ├── calib/{experiments.py,fit.py,evaluate.py,plots.py,cli.py}
│   ├── recorder/{influx.py,csvlog.py,service.py}
│   └── experiments/{scenarios.py,closed_loop.py,kpis.py,latency.py,cli.py}
├── firmware/
│   ├── platformio.ini
│   ├── wokwi.toml
│   ├── diagram.json
│   ├── libraries.txt
│   ├── src/{sketch.ino,config.h,sensors.*,actuators.*,logic.*,net.*,display.*}   # flat: pastes into wokwi.com
│   └── tools/{pack_wokwi.py,check_diagram.py}
├── nodered/{build_flows.py,flows.json,settings.js}
├── grafana/
│   ├── provisioning/datasources/influxdb.yaml
│   ├── provisioning/dashboards/provider.yaml
│   └── dashboards/greenhouse.json
├── mosquitto/{mosquitto.conf,conf.d/.gitkeep,bridge.conf.template}
├── report/{figures/,tables/,schematic/schematic.py,diagrams/*.mmd,chapters/*.md,slides_outline.md,qa.md,video_script.md}
├── data/{calib/,validation/,experiments/,runs/}
└── tests/{unit/,contract/,integration/}
```

### 5.9 Pinned dependencies (checked 2026-12-06)

| Component | Pin |
|---|---|
| Python libs | `paho-mqtt==2.2.0` (use `mqtt.CallbackAPIVersion.VERSION2`), `numpy>=2.2`, `scipy>=1.15`, `pandas>=2.2`, `matplotlib>=3.9`, `jsonschema>=4.23`, `pyyaml>=6`, `influxdb-client==1.50.0`, `schemdraw>=0.23`, dev: `pytest>=8`, `ruff` |
| Mosquitto | `eclipse-mosquitto:2.0.23` |
| InfluxDB | `influxdb:2.10.1` (2.x API; **not** 3.x) |
| Grafana | `grafana/grafana:12.4.16` |
| Node-RED | `nodered/node-red:4.1.18-22` + `@flowfuse/node-red-dashboard@1.38.0` (Dashboard 2; the classic `node-red-dashboard` is deprecated). If the 4.1 image fails, `nodered/node-red:5.0.10` is the fallback |
| Firmware | PlatformIO `espressif32` platform, Arduino framework, `knolleary/PubSubClient@^2.8`, `bblanchon/ArduinoJson@^7`, `adafruit/DHT sensor library@^1.4`, `adafruit/Adafruit SSD1306@^2.5`, `adafruit/Adafruit GFX Library` |

---

## 6. Models and Algorithms

### 6.1 Truth plant (`ghdt.plant`, hidden from the twin)

Integrated with RK4 at 1 s internal step. Box ≈ 60 × 40 × 40 cm.

**Weather** (seeded, `weather.py`):
- Outdoor temperature `T_out(t) = 20 + 5·sin(2π(h − 9)/24) + OU(σ=0.3 °C, θ=1/1800 s)`, `h` = hour of day.
- Clear-sky irradiance `S_clear(t) = 650·max(0, sin(π(h − 6)/14))` W/m² for 06:00 to 20:00, else 0.
- Cloud factor `κ(t) ∈ [0.3, 1]`: OU around 0.85 (σ=0.1, θ=1/1200 s), clipped. `S = κ·S_clear`.
- Outdoor humidity `RH_out = 60 − 15·sin(2π(h − 9)/24)` %, clipped 30 to 90.

**States:** `T_a` air °C, `T_m` thermal mass °C, `η` heater lamp output 0 to 1, `W` absolute humidity g/m³, `θ` soil moisture %, `θ_s` sensed soil (lagged).

```
dT_a/dt = (T_out − T_a)(1 + κ_f·u_fan)/τ_env + (T_m − T_a)/τ_am + k_h·η + g_s·S + g_g·u_grow/100
dT_m/dt = (T_a − T_m)/τ_ma + g_ms·S
dη/dt   = (u_heater − η)/τ_h
dW/dt   = (W_out − W)(1 + κ_f·u_fan)/τ_env + e_s·(θ/100)·(1 + S/600)         ; W ≤ W_sat(T_a)
dθ/dt   = q_p·u_pump − e_t·(1 + S/600)·max(0.2, 1 + (T_a − 20)/20) − d_r·max(0, θ − 70)
dθ_s/dt = (θ − θ_s)/τ_soil
```
`W_sat(T) = 216.7·e_s(T)/(T + 273.15)`, `e_s(T) = 6.112·exp(17.62·T/(243.12 + T))` hPa (Magnus). `RH = 100·W/W_sat(T_a)`.

**Truth parameters** (`truth_params.yaml`, frozen after T01):

| Param | Value | Meaning |
|---|---|---|
| `tau_env` | 900 s | envelope + infiltration time constant |
| `kappa_f` | 3.0 | fan multiplies exchange ×4 |
| `tau_am` | 600 s | air → mass coupling |
| `tau_ma` | 2400 s | mass → air coupling |
| `k_h` | 0.012 °C/s | heater gain (≈ +10.8 °C steady with fan off) |
| `tau_h` | 60 s | lamp warm-up |
| `g_s` | 1.5e-5 °C/s per W/m² | solar gain (≈ +8 °C at 600 W/m²) |
| `g_ms` | 5e-6 | solar into mass |
| `g_g` | 0.002 °C/s at 100 % | grow-light heat |
| `e_s` | 0.0025 g/m³/s | evaporation |
| `q_p` | 0.5 %/s | pump (10 s pulse ≈ +5 %) |
| `e_t` | 0.0006 %/s | evapotranspiration (≈ 2 %/h) |
| `d_r` | 0.002 1/s | drainage above 70 % |
| `tau_soil` | 30 s | soil sensor lag |
| `soil_dry_multiplier` | 1.0 | scenario knob (demo uses 10 so the pump acts within minutes) |

Initial state: `T_a = T_m = T_out(t0) + 2`, `η = 0`, `θ = 50`, `RH = 65`.

**Sensor models** (`sensors.py`, seeded `numpy.random.Generator`):

| Sensor | Model |
|---|---|
| DHT22 indoor T | `T_a + bias(+0.2) + N(0, 0.15)`, round to 0.1; P(null) = 0.002 |
| DHT22 indoor RH | `RH + bias(−1.0) + N(0, 1.0)`, clip 0 to 100, round 0.1; null together with T |
| DHT22 outdoor | same model, own bias (−0.1, +0.5), own nulls |
| Soil raw ADC | `round(3000 − 18·θ_s + N(0, 12))`, clip 0 to 4095 |
| BH1750 lux | `96·S + 8000·u_grow/100` × (1 + N(0, 0.01)), round to 1, clip 0 to 65535 |
| Timestamp | sample time + jitter U(−50, +50) ms |

**Actuator effects:** fan via `κ_f`, heater via `η`, pump via `q_p`, grow via `g_g` and lux. Pump is physically limited to 0/1.

### 6.2 Twin model (first-order lumped capacitance, the catalogue requirement)

```
dT/dt = a(u_fan)·(T_out − T) + k_h·u_heater + g_l·L + b
a(u_fan) = (1 + c_f·u_fan)/τ          L = lux/1000 (klux)
```
Parameters `θ = {τ, c_f, k_h, g_l, b}`. Inputs held constant over a step (zero-order hold). **Exact discretisation** (valid for any Δ, handles irregular sampling):
```
T_eq = T_out + (k_h·u_heater + g_l·L + b)/a
T(t+Δ) = T_eq + (T(t) − T_eq)·exp(−a·Δ)
```
Report the physical reading: `τ` time constant, `c_f` fan ventilation multiplier, `k_h` heater heating rate, `g_l` solar/light gain per klux, `b` unmodelled bias. Defaults before calibration: `τ=600, c_f=2, k_h=0.01, g_l=1e-4, b=0`.

### 6.3 Data assimilation (scalar Kalman filter, `kf.py`)

- Predict: `x⁻ = step(x, Δ)`, `φ = exp(−a·Δ)`, `P⁻ = φ²P + q·Δ`.
- Update: `K = P⁻/(P⁻ + R)`, `x = x⁻ + K(z − x⁻)`, `P = (1 − K)P⁻`.
- `R = 0.3²` (DHT22 ±0.5 °C treated as 2σ ≈ 0.5 with 0.15 noise); `q` tuned on training data in T06 (start 1e-4 °C²/s).
- If `z` is null: predict only. If `Δ > 60 s` (gap): reset `P = 1`.
- Innovation `z − x⁻` feeds `rmse_1step`.

### 6.4 Forecast and metrics (`forecast.py`, `metrics.py`)

- Horizon `h_s = 1800`, 60-s step, 31 points.
- Exogenous assumptions over the horizon: `T_out` = last value + linear trend of the last 15 min (slope clipped ±2 °C/h); `L` = persistence of the 5-min mean. Allowed improvement if `rmse_h` misses the target: clear-sky shape scaling of `L` (sun path depends only on clock time, which is legitimate knowledge).
- **Matured-forecast ledger:** every forecast `(issue_ts, target_ts = issue_ts + h_s, value)` is stored; when telemetry arrives within ±5 s of a `target_ts`, the pair `(predicted, measured)` is added to the `rmse_h` window and `t_pred_h_for_now` is published.
- Rolling windows: last 720 samples (1 h) for `rmse_1step`; last 360 matured pairs for `rmse_h`. Both bounded deques (fixes the unbounded list in template A.2).

### 6.5 Predictive controller (`controller.py`, twin mode)

Decision variable `F = t_pred_h_off` (forecast with everything off), plus `T = t_est`.

| Actuator | Turn ON when | Turn OFF when | Extra |
|---|---|---|---|
| Fan | `F > 29.0` **or** `T > 30.0` | `F < 27.0` **and** `T < 28.5` | min dwell 120 s |
| Heater | `F < 17.0` **or** `T < 16.0` | `F > 19.5` **and** `T > 18.0` | min dwell 120 s; never ON while fan ON (fan wins, heater OFF) |
| Pump | `soil < 35` and ≥ 120 s since last pulse | pulse ends after 10 s | keeps pulsing while `soil < 45` once triggered (latched band) |
| Grow | 06:00 to 20:00 and `lux < 5000` → 80 % | `lux > 9000` or outside photoperiod → 0 | min dwell 300 s |

Commands are published **only when the desired state differs from the last `state.act`** and the dwell timer allows. Each command carries `decision.reason`. Thresholds live in `twin/params.json` under `controller`, not in code.

### 6.6 Edge logic (`contracts/edge_logic.md`, implemented by T02 and T04 identically)

- Sample every 5 s; build telemetry; `seq` increments.
- **Rule mode** (baseline, reactive, measured T only): fan ON > 30 / OFF < 27; heater ON < 16 / OFF > 19; pump ON < 35 / OFF > 60 (continuous, deliberately naive baseline); grow schedule as above.
- **Safety** (every sample, all modes):
  - `T ≥ 35` → heater OFF, `HEATER_CUTOFF`, alarm `OVERHEAT`.
  - `T ≥ 38` → fan forced ON, `FAN_FORCED`.
  - Pump ON > 30 s continuous → pump OFF and locked 60 s, `PUMP_LOCKOUT`.
  - Heater and fan both requested ON → heater OFF, `INTERLOCK`.
  - 3 consecutive null T reads → heater OFF, `SENSOR_FAIL_SAFE`, alarm `SENSOR_FAIL`.
- **Watchdog:** in twin mode, no `twin/predict` for 30 s → `fallback=true`, alarm `TWIN_OFFLINE`.
- `state` published on any actuator/mode/fallback change, after every command, and every 60 s.

### 6.7 Calibration (`ghdt.calib`)

**Datasets** (batch mode D, sensor noise on, each a different seed):

| ID | Scenario | Duration | Split |
|---|---|---|---|
| E1 | Free response, all actuators off, start 00:00 | 24 h | train |
| E2 | Heater steps 20 min ON / 20 min OFF × 6, night (20:00 start) | 4 h | train |
| E3 | Fan steps 20 min ON / 20 min OFF × 6, midday (10:00 start) | 4 h | train |
| E4 | PRBS on fan and heater (dwell U(5, 20) min, never both ON), grow random | 12 h | train |
| E5 | Rule-mode closed loop, new weather seed | 24 h | **validation** |
| E6 | Twin-mode closed loop with calibrated params, new seed | 24 h | **validation (final)** |

**Fitting** (`fit.py`):
1. Equation-error linear least squares on `ΔT/Δt` regressors gives the initial guess.
2. Output-error fit: simulate the twin model over each training experiment with measured inputs (`T_out`, `lux`, actuators from telemetry) and minimise residuals with `scipy.optimize.least_squares` (`loss="soft_l1"`, bounds `τ∈[60, 7200]`, `c_f∈[0, 20]`, `k_h∈[0, 0.1]`, `g_l∈[0, 0.01]`, `b∈[−0.01, 0.01]`), multi-start (5 starts).
3. Parameter standard errors from `J`: `cov = s²(JᵀJ)⁻¹`.
4. Tune KF `q` on E4 by minimising `rmse_h`.
5. Write `src/ghdt/twin/params.json` (`params`, `kf`, `controller`, `fit_info` with date and dataset hashes).

**Metrics reported** (`evaluate.py`), on E5 and E6: `rmse_1step`, open-loop simulation RMSE, `rmse_h` at 30 min, RMSE-vs-horizon curve (5, 10, 15, 30, 45, 60 min), bias, max error. Plus **parameter recovery** (`tests/` only): effective truth time constant vs fitted `τ`, heater steady-state gain vs `k_h·τ`, etc.

**Target:** `rmse_h(30 min) < 1.0 °C` on E5 and E6. If missed, allowed remedies in order: clear-sky lux shaping (6.4), KF `q` retune, trend window change. **Not allowed:** editing truth params, noise levels or seeds after freezing.

### 6.8 Experiments (T11)

Same weather seed, 48 h each, batch mode: (X1) no control, (X2) rule mode, (X3) twin mode. KPIs: degree-minutes outside [18, 30] °C, max/min T, number of actuator switches, heater ON-hours, fan ON-hours, pump water (%·pulses), soil time below 35 %. What-if scenarios: (W1) fan forced ON 30 min at 13:00, (W2) heater ON 30 min at 03:00, (W3) fan failure at noon (fan commanded but ineffective in plant): twin forecast error rises and `FORECAST_OVERHEAT` alarm fires. Latency: (L1) telemetry `ts` → twin receive (local broker), (L2) cmd publish → `state.last_cmd` round trip, mode A local and mode B via bridge/HiveMQ.

---

## 7. Infrastructure

### 7.1 docker-compose services

| Service | Image | Ports | Notes |
|---|---|---|---|
| `mosquitto` | `eclipse-mosquitto:2.0.23` | 1883, 9001 (ws) | `allow_anonymous true` (local lab only; state the limitation in the report); `include_dir /mosquitto/config/conf.d` |
| `influxdb` | `influxdb:2.10.1` | 8086 | `DOCKER_INFLUXDB_INIT_MODE=setup`, org `course`, bucket `greenhouse`, admin token from `.env` |
| `grafana` | `grafana/grafana:12.4.16` | 3000 | Provisioned InfluxDB (Flux) datasource + dashboard; anonymous viewer enabled |
| `nodered` | built from `docker/nodered.Dockerfile` (FROM `nodered/node-red:4.1.18-22`, `npm install @flowfuse/node-red-dashboard@1.38.0`) | 1880 | `flows.json` mounted; dashboard at `/dashboard` |
| `sim` (profile `app`) | `docker/python.Dockerfile` | n/a | `ghdt-sim --speed ${SIM_SPEED}` |
| `twin` (profile `app`) | same | n/a | `ghdt-twin` |
| `recorder` (profile `app`) | same | n/a | `ghdt-recorder` |

Python services can also run on the host (`make sim`, `make twin`, `make recorder`) for faster iteration.

### 7.2 Wokwi bridge (mode B, `make bridge-on`)

Wokwi's free Public Gateway only reaches the internet; the Private Gateway (to reach localhost) is for paying users only (verified in Wokwi docs). So the firmware connects to `broker.hivemq.com:1883` and the local Mosquitto bridges **only** the team topics, one direction per topic (no loops):

```
connection hivemq
address broker.hivemq.com:1883
clientid ghdt-bridge-${TEAM_ID}
cleansession true
try_private false
bridge_protocol_version mqttv311
topic telemetry in 0 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic state in 1 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic status in 1 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic alarm in 1 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic cmd out 1 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic sim/env out 0 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
topic twin/predict out 0 course/${TEAM_ID}/greenhouse/ course/${TEAM_ID}/greenhouse/
```
`make bridge-on` renders the template into `mosquitto/conf.d/bridge.conf` and restarts Mosquitto; `make bridge-off` deletes it. In mode B the Python edge must not run (`ghdt-sim --edge external`).

### 7.3 Makefile targets (contract for all tasks)

`setup` (venv + `pip install -e .[dev]`), `lint`, `test` (unit + contract), `test-int` (integration, needs `up`), `up` / `down` (core containers), `app-up` (profile app), `sim` / `sim-fast` (`--speed 10`), `sim-external`, `twin`, `recorder`, `calibrate`, `experiments`, `flows` (regenerate Node-RED flows), `fw-build`, `fw-pack`, `bridge-on` / `bridge-off`, `figures`, `demo` (up + app-up + open URLs).

### 7.4 Test strategy

| Level | What | Where | Runs in |
|---|---|---|---|
| Unit | physics sanity, sensor stats, KF, ZOH vs Euler, controller hysteresis/dwell/interlock, edge precedence + safety, fitting on noise-free data | `tests/unit` | `make test` (< 60 s, no network) |
| Contract | every example validates against its schema; every payload produced by plant/edge/twin validates; Python edge vs `contracts/edge_logic.md` scenario table; firmware `config.h` thresholds equal `contracts` values | `tests/contract` | `make test` |
| Integrity | twin/calib/controller never import `ghdt.plant` or read `truth_params.yaml`; twin never subscribes to `sim/truth` | `tests/contract/test_isolation.py` | `make test` |
| Integration | containers up; `sim --speed 20` 120 s; telemetry rate = 5 s sim time ±10 %; every telemetry gets a predict; dashboard command round trip < 1 s; recorder rows in InfluxDB | `tests/integration` | `make test-int` |
| Firmware | compiles; diagram pins match `config.h`; optional `wokwi-cli` smoke test if `WOKWI_CLI_TOKEN` is set | `firmware/tools` | `make fw-build` |

---

## 8. Rules for Every Claude Code Agent (copy into `CLAUDE.md`)

1. Read `docs/PLAN.md` sections 5 to 9 and your task section before writing code. Do not ask clarifying questions. Where the plan is silent, choose the simplest option that keeps all contracts, and append a short entry to `docs/NOTES.md` under your task ID.
2. **Only create or edit the files your task owns** (listed in the task). If a contract file must change, do not change it; write `CONTRACT-CHANGE REQUEST` in `docs/NOTES.md` and work around it.
3. Python 3.12+, type hints, docstrings on public functions, `ruff check` clean. Every module has a short header comment explaining *what it does and why* in plain English; the team must defend this code.
4. No network access in unit tests. Seeds are fixed. Tests finish in under 60 s total.
5. Never import `ghdt.plant` or read `truth_params.yaml` from `ghdt.twin`, `ghdt.calib` (except dataset generation in `calib/experiments.py`, which drives the plant but must not pass truth params to the fitter) or `ghdt.experiments` KPI code that evaluates the twin.
6. Use `paho-mqtt` 2.x with `CallbackAPIVersion.VERSION2`. Use message `ts` for all model time.
7. Work on a branch `task/TXX-short-name` (use `git worktree` when running agents in parallel). Commit when the verify command passes. Do not push unless the team asks.
8. Finish by running your task's **Verify** command, pasting its output summary into `docs/NOTES.md`, and listing any open issue.

---
## 9. Task Catalogue for Claude Code

Each task is self-contained. **Prompt to start any task:**
> Read `CLAUDE.md` and `docs/PLAN.md` (sections 5 to 9). Implement task **TXX** exactly as specified. Do not ask questions. Finish by running its Verify command and appending results to `docs/NOTES.md`.

Dependency summary (details in section 10):

```mermaid
flowchart LR
  T00 --> T01 & T02 & T03 & T04 & T05
  T01 --> T06
  T03 --> T06 & T07
  T01 & T02 --> T02r[T02 runtime done]
  T05 --> T08 & T09
  T07 --> T09
  T02r & T06 & T07 & T08 & T09 --> T10
  T06 & T07 & T02r --> T11
  T04 & T10 --> T12
  T04 & T11 --> T13
  T11 & T13 --> T14
  T10 & T11 & T12 & T13 --> T15
```

---

### T00: Repo bootstrap and contracts  *(blocker for everything, ~60 min, 1 agent)*

**Goal:** create the skeleton, all contracts and shared code so that five agents can then work in parallel without touching each other's files.

**Owns:** `README.md` (stub), `CLAUDE.md`, `docs/PLAN.md` (copy of this file), `docs/NOTES.md`, `pyproject.toml`, `Makefile`, `.env.example`, `.gitignore`, `contracts/**`, `src/ghdt/__init__.py`, `src/ghdt/common/**`, empty `__init__.py` in every subpackage of 5.8, `tests/contract/test_schemas.py`, `tests/contract/test_isolation.py`, `tests/conftest.py`.

**Inputs:** this plan (sections 5.4 to 5.9, 6.6, 7.3, 8).

**Steps:**
1. `git init`; create the layout of 5.8 with empty packages. Copy this plan to `docs/PLAN.md`; copy section 8 to `CLAUDE.md`.
2. `pyproject.toml`: package `ghdt` (src layout), deps from 5.9, extras `dev`. Console scripts: `ghdt-sim=ghdt.edge.node:main`, `ghdt-twin=ghdt.twin.service:main`, `ghdt-recorder=ghdt.recorder.service:main`, `ghdt-calibrate=ghdt.calib.cli:main`, `ghdt-experiments=ghdt.experiments.cli:main`. Point each at a stub `main()` that prints "not implemented" and exits 0, so the scripts install.
3. `.env.example`: `TEAM_ID=gh-change-me`, `MQTT_HOST=localhost`, `MQTT_PORT=1883`, `INFLUX_URL=http://localhost:8086`, `INFLUX_ORG=course`, `INFLUX_BUCKET=greenhouse`, `INFLUX_TOKEN=dev-token-change-me`, `INFLUX_ADMIN_USER=admin`, `INFLUX_ADMIN_PASSWORD=adminadmin`, `SIM_SPEED=1`, `SIM_SEED=42`, `SIM_START=2026-06-15T06:00:00Z`, `HORIZON_S=1800`.
4. `common/settings.py`: frozen dataclass `Settings` loaded from env (with `.env` support via a tiny parser, no extra dependency) and defaults above.
5. `common/topics.py`: `Topics(team_id)` with attributes for every topic in 5.4 (`telemetry`, `cmd`, `state`, `status`, `alarm`, `predict`, `twin_status`, `whatif_req`, `whatif_res`, `sim_env`, `sim_truth`).
6. `contracts/schemas/*.schema.json`: JSON Schema 2020-12 for every payload in 5.5 (required keys, types, enums, ranges: `temp` −40..80 or null, `hum` 0..100 or null, `soil` 0..100, `soil_raw` 0..4095, `lux` 0..65535, `grow` 0..100, binary actuators 0/1). `additionalProperties: false` on telemetry, cmd, state; `true` elsewhere. `contracts/examples/<name>.json`: the examples from 5.5.
7. `common/schemas.py`: `validate(name: str, payload: dict) -> None` (raises `ValueError` with path) using `jsonschema`, schemas loaded once from `contracts/schemas`.
8. `common/interfaces.py`: the in-process contracts (these let T01, T02, T03, T07 work in parallel):
   ```python
   @dataclass class Actuators: fan:int=0; heater:int=0; pump:int=0; grow:int=0
   @dataclass class SensorReadings:  # raw, as an ESP32 would read them
       ts:int; temp:float|None; hum:float|None; soil_raw:int; lux:int; t_out:float|None; h_out:float|None
   class PlantProtocol(Protocol):
       def step(self, dt_s: float, act: Actuators) -> None: ...
       def read_sensors(self) -> SensorReadings: ...
       def truth(self) -> dict: ...          # sim/truth payload without v
       @property
       def now_ms(self) -> int: ...
   class EdgeProtocol(Protocol):
       def on_sample(self, r: SensorReadings) -> tuple[dict, list[dict]]: ...   # (telemetry, alarms)
       def on_command(self, now_ms: int, cmd: dict) -> dict: ...                # returns state payload
       def on_twin_heartbeat(self, ts_ms: int) -> None: ...
       def pop_state_if_due(self, now_ms: int) -> dict | None: ...
       @property
       def actuators(self) -> Actuators: ...
   class TwinProtocol(Protocol):
       def on_telemetry(self, tel: dict) -> tuple[dict, list[dict], list[dict]]: ...  # (predict, cmds, alarms)
       def on_state(self, state: dict) -> None: ...
       def whatif(self, req: dict) -> dict: ...
   ```
9. `common/clock.py`: `SimClock(start_ms, speed)`: `now_ms()`, `advance(dt_s)`, `sleep_until_next(dt_s)` (deadline-based wall sleep `dt_s/speed`; speed `0` means no sleep, for batch).
10. `common/mqttio.py`: `connect(settings, client_id, lwt_topic=None, lwt_payload=None) -> mqtt.Client` (paho 2.x, VERSION2 callbacks, auto-reconnect, `loop_start`), `publish_json(client, topic, payload, qos=0, retain=False, validate_as=None)`.
11. `common/ids.py`: `new_id(prefix) -> str` (prefix + 6 hex).
12. `contracts/topics.md` (table 5.4 + precedence 5.6), `contracts/edge_logic.md` (6.6 plus a **scenario table** of at least 12 rows: given mode/state/reading/command → expected actuators, `safety`, accepted/reason; T02 and T04 must both satisfy it), `contracts/influx.md` (5.7).
13. `Makefile` with every target of 7.3; targets owned by later tasks call the console scripts or `echo "TODO: TXX"`.
14. Tests: `test_schemas.py` validates every example against its schema and checks that an invalid copy (missing `v`) fails. `test_isolation.py` greps `src/ghdt/{twin,calib/fit.py,calib/evaluate.py}` for `ghdt.plant`, `truth_params` and `sim_truth`/`sim/truth` subscriptions and fails if found.

**Contracts produced:** everything in `contracts/` and `src/ghdt/common/`. Later tasks treat these as read-only.

**Acceptance:** `make setup && make test` passes; `pip install -e .` exposes all 5 console scripts; `contracts/edge_logic.md` has ≥ 12 scenario rows.

**Verify:** `make setup && make test && ghdt-twin && ghdt-sim`

---

### T01: Virtual greenhouse physics, weather and sensors  *(Day 1, ~2 h, parallel with T02 to T05)*

**Goal:** implement the truth plant of 6.1 as a deterministic, seeded library.

**Owns:** `src/ghdt/plant/**`, `tests/unit/test_plant_*.py`.

**Inputs/contracts:** `Actuators`, `SensorReadings`, `PlantProtocol` from `common/interfaces.py`; section 6.1.

**Steps:**
1. `truth_params.yaml` with every value of the 6.1 parameter table plus sensor-model constants and initial state. `params.py` loads it into a frozen dataclass.
2. `weather.py`: `Weather(seed, start_ms)` with `at(t_ms) -> (T_out, RH_out, S)`; OU processes advanced incrementally (store state; require monotonic time).
3. `physics.py`: pure function `derivatives(x, u, w, p)` and `rk4_step(x, u, w, p, dt)`; state vector `[T_a, T_m, η, W, θ, θ_s]`; enforce `W ≤ W_sat(T_a)` and `0 ≤ θ ≤ 100` after each step.
4. `sensors.py`: `SensorModel(seed, p)` producing `SensorReadings` per 6.1 (noise, bias, rounding, nulls, jitter, raw soil ADC, BH1750 lux).
5. `plant.py`: `Plant(seed, start_ms, params=None, overrides: dict|None=None)` implementing `PlantProtocol`. `step(dt_s, act)` integrates in 1-s sub-steps. `overrides` supports scenario knobs: `soil_dry_multiplier`, `fan_effective` (bool, for what-if W3), `weather_seed`, `weather_frozen` (dict `{T_out, S, RH_out}` held constant, for tests).
6. Tests: (a) all off with weather frozen at night, `T_a` decays toward `T_out` and never crosses it by > 0.1 °C; (b) heater ON 6 h at night with weather frozen (constant T_out, S = 0) gives a rise of 9.5 to 11.5 °C; (c) fan ON lowers steady-state excess by ≥ 3×; (d) noon `S` ≈ 550 to 650 × κ; (e) DHT22 noise std ≈ 0.15 ± 0.03 over 10 000 samples, resolution 0.1; (f) pump 10 s raises `θ` by 4.5 to 5.5; (g) same seed → identical 1-h trajectory; (h) 24 h simulated in < 3 s CPU.

**Acceptance:** all tests pass; `python -c "from ghdt.plant.plant import Plant"` works; a plot script is **not** required here.

**Verify:** `pytest tests/unit -k plant -q`

---

### T02: Virtual ESP32 edge logic and simulator runtime  *(Day 1, ~2.5 h, parallel; runtime part needs T01 merged)*

**Goal:** Python implementation of `contracts/edge_logic.md`, plus the `ghdt-sim` process that runs plant + edge over MQTT (modes A and B).

**Owns:** `src/ghdt/edge/**`, `tests/unit/test_edge_*.py`, `tests/contract/test_edge_scenarios.py`.

**Inputs/contracts:** `EdgeProtocol`, `PlantProtocol`, topics, schemas, 5.6, 6.6, `contracts/edge_logic.md`.

**Steps:**
1. `logic.py`: `EdgeLogic(dev="gh-edge-01", src="pysim")` implementing `EdgeProtocol` exactly per 5.6 and 6.6: telemetry building (soil % from raw with clamp), rule hysteresis, safety (cutoff, forced fan, pump max-run + lockout, interlock, sensor-fail safe), watchdog using **sim time** (`now_ms − last_twin_ts > 30 000`), alarm rate-limiting (1/min per code), command precedence, `state` payload with `last_cmd` and `safety`, periodic state every 60 s.
2. `tests/contract/test_edge_scenarios.py`: parse the scenario table in `contracts/edge_logic.md` (markdown table) and assert every row. Plus unit tests for each safety rule and for precedence.
3. `node.py` (`main` for `ghdt-sim`): CLI `--speed`, `--seed`, `--start`, `--edge {python,external}`, `--duration-s` (0 = forever), `--scenario` (`default`, `dry_soil` = `soil_dry_multiplier 10`).
   - Loop at 1-s sim steps using `SimClock`: `plant.step(1, act)`; every 5 s: `edge.on_sample(plant.read_sensors())`, publish telemetry (validated), alarms, `sim/truth`.
   - `--edge python`: subscribe `cmd` and `twin/predict`; queue incoming messages and process them on the sim thread (thread-safe queue); publish `state` (retained) and `status` LWT.
   - `--edge external`: no edge; publish `sim/env` every 5 s; subscribe `state` and use its `act` as plant inputs.
   - Graceful Ctrl-C: publish `status` offline.
4. Validate every outgoing payload with `common.schemas.validate` when `GHDT_VALIDATE=1` (default on).

**Acceptance:** scenario table and unit tests pass; with Mosquitto running, `ghdt-sim --speed 20 --duration-s 60` publishes ~240 telemetry messages that validate; a dashboard command `{"set":{"fan":1}}` turns the fan on in the next `state` and switches mode to `manual`.

**Verify:** `pytest tests/unit -k edge -q && pytest tests/contract -q` and (with `make up`) `timeout 70 ghdt-sim --speed 20 --duration-s 60 & sleep 5; mosquitto_sub -h localhost -t 'course/+/greenhouse/telemetry' -C 5 -v`

---

### T03: Twin core: model, Kalman filter, forecast, metrics  *(Day 1, ~2 h, parallel)*

**Goal:** pure, testable twin mathematics (no MQTT).

**Owns:** `src/ghdt/twin/{model.py,kf.py,forecast.py,metrics.py,params.json}`, `tests/unit/test_twin_*.py`.

**Inputs/contracts:** sections 6.2 to 6.4; payload `twin/predict` fields.

**Steps:**
1. `model.py`: `@dataclass ModelParams(tau, c_f, k_h, g_l, b)`; `step_zoh(T, dt, u_fan, u_heater, t_out, lux, p) -> float`; `simulate(T0, ts_ms[], inputs[], p) -> ndarray` (used by calibration).
2. `kf.py`: `ScalarKF(p, q, r)` with `predict(dt, inputs)`, `update(z)`, gap reset, innovation output.
3. `forecast.py`: `ExogenousEstimator` (T_out trend over 15 min clipped ±2 °C/h; lux 5-min mean persistence; optional clear-sky shaping flag); `forecast(T0, start_ms, act, est, p, h_s=1800, step_s=60) -> list[[ts, T]]`.
4. `metrics.py`: `RollingRMSE(maxlen)`; `MaturedForecastLedger(h_s, tol_ms=5000)` with `add(issue_ts, value)`, `match(ts, measured) -> float|None` (returns the matured prediction and records the error), `rmse()`, `count`.
5. `params.json` default: params of 6.2, `kf: {q: 1e-4, r: 0.09}`, `controller` thresholds from 6.5, `horizon_s: 1800`.
6. Tests: ZOH equals fine-step Euler (dt = 0.01 s) within 1e-3 °C; fan never drives T below `T_out` (property test, 1 000 random cases); steady state equals `T_eq`; KF on synthetic data from the same model + noise σ 0.15 gives RMSE(est, truth) < 0.15; ledger matches forecasts within tolerance and ignores others; forecast length 31.

**Acceptance:** tests pass; no import of `ghdt.plant` (isolation test green).

**Verify:** `pytest tests/unit -k twin -q && pytest tests/contract/test_isolation.py -q`

---

### T04: ESP32 firmware and Wokwi circuit  *(Day 1, ~3 h, parallel)*

**Goal:** real C++ firmware implementing `contracts/edge_logic.md`, runnable in Wokwi (modes B and C) and compilable with PlatformIO.

**Owns:** `firmware/**`.

**Inputs/contracts:** 5.4 to 5.6, 6.6, `contracts/edge_logic.md`, `contracts/schemas/*`.

**Pin map:**

| Function | GPIO | Wokwi part |
|---|---|---|
| DHT22 indoor | 4 | `wokwi-dht22` |
| DHT22 outdoor | 13 | `wokwi-dht22` |
| Soil (raw ADC1) | 34 | `wokwi-potentiometer` |
| Light (ADC1) | 35 | `wokwi-photoresistor-sensor` (AO) |
| Fan relay | 26 | `wokwi-relay-module` + blue LED |
| Pump relay | 27 | `wokwi-relay-module` + cyan LED |
| Heater relay | 25 | `wokwi-relay-module` + red LED |
| Grow PWM (LEDC) | 32 | `wokwi-led` (white) + 220 Ω |
| OLED SDA/SCL | 21/22 | `board-ssd1306` |

**Steps:**
1. Flat `firmware/src/` (Wokwi web editor needs a flat sketch): `sketch.ino` (setup/loop only), `config.h` (TEAM_ID, broker `broker.hivemq.com`, SSID `Wokwi-GUEST`, pins, thresholds copied from 6.6, `SENSOR_SOURCE` = `SRC_HW` or `SRC_PLANT`, `RELAY_ACTIVE_LOW` = 0, `FW_VERSION`), `sensors.{h,cpp}` (HW: DHT22 ×2, `analogRead`, photoresistor to lux with the Wokwi formula `lux = pow(RL10*1e3*pow(10,GAMMA)/R, 1/GAMMA)`, GAMMA 0.7, RL10 50; PLANT: last `sim/env` values), `actuators.{h,cpp}` (relays + LEDC PWM with `#if ESP_ARDUINO_VERSION_MAJOR >= 3` branches for `ledcAttach` vs `ledcSetup/ledcAttachPin`), `logic.{h,cpp}` (exact port of 6.6 and 5.6), `net.{h,cpp}` (Wi-Fi, NTP `configTime(0,0,"pool.ntp.org")` → epoch ms, PubSubClient with **`setBufferSize(1024)`** (default 256 B is too small for our JSON), LWT on `status`, subscribe `cmd`, `twin/predict`, `sim/env`), `display.{h,cpp}` (OLED: T, RH, soil, lux, actuator flags, mode).
2. ArduinoJson v7 (`JsonDocument`, not `StaticJsonDocument`). Telemetry with `src:"wokwi"`.
3. Non-blocking loop: `millis()` scheduler; reconnect without `delay()` loops longer than 100 ms.
4. `platformio.ini`: env `esp32dev`, `framework = arduino`, `lib_deps` from 5.9, `src_dir = src`, `build_flags = -DTEAM_ID=\"gh-change-me\"` (overridable).
5. `diagram.json` for `wokwi-esp32-devkit-v1` with the pin map; `wokwi.toml` pointing to `.pio/build/esp32dev/firmware.bin` and `firmware.elf`; `libraries.txt` for the web editor.
6. `tools/pack_wokwi.py`: copies `src/*`, `diagram.json`, `libraries.txt` into `firmware/wokwi_bundle/` for upload to wokwi.com. `tools/check_diagram.py`: parses `config.h` pin defines and `diagram.json` connections and fails on mismatch; also checks thresholds in `config.h` equal those in `contracts/edge_logic.md`.
7. `firmware/README.md`: how to run in wokwi.com (create ESP32 project, paste bundle files), set `SENSOR_SOURCE`, expected serial output (`WiFi OK`, `NTP OK`, `MQTT connected`, one line per telemetry).

**Acceptance:** `pio run` succeeds; `check_diagram.py` passes; manual Wokwi run (human, 5 min) shows telemetry on `course/<team>/greenhouse/telemetry` in MQTT Explorer connected to `broker.hivemq.com`; moving the DHT22 slider above 30 °C turns the fan LED on in `rule` mode.

**Verify:** `cd firmware && pio run && python tools/check_diagram.py && python tools/pack_wokwi.py` (optional: `wokwi-cli . --timeout 20000 --expect-text "MQTT connected"` if `WOKWI_CLI_TOKEN` is set)

---

### T05: Infrastructure: Docker Compose, Mosquitto, InfluxDB, Grafana provisioning, Node-RED image  *(Day 1, ~1.5 h, parallel)*

**Goal:** `make up` brings the whole platform up healthy in one command.

**Owns:** `docker-compose.yml`, `docker/**`, `mosquitto/**`, `grafana/provisioning/**`, `nodered/settings.js`, `Makefile` targets `up`, `down`, `app-up`, `bridge-on`, `bridge-off` (edit only those recipe lines), `tests/integration/test_infra.py`.

**Inputs/contracts:** 7.1, 7.2, `.env.example`.

**Steps:**
1. `docker-compose.yml` per 7.1, `env_file: .env`, named volumes, healthchecks (`mosquitto_sub -t '$SYS/#' -C 1 -W 3`; `influx ping`; Grafana `/api/health`; Node-RED `curl -f http://localhost:1880/`), `depends_on: condition: service_healthy`. Profile `app` for `sim`, `twin`, `recorder` using `docker/python.Dockerfile` (`python:3.12-slim`, `pip install .`), env `MQTT_HOST=mosquitto`, `INFLUX_URL=http://influxdb:8086`.
2. `mosquitto/mosquitto.conf`: `listener 1883`, `listener 9001` + `protocol websockets`, `allow_anonymous true`, `persistence true`, `include_dir /mosquitto/config/conf.d`, log to stdout. `bridge.conf.template` = 7.2 with `${TEAM_ID}`; `bridge-on` renders it with `envsubst` (or a Python one-liner) into `conf.d/bridge.conf` and runs `docker compose restart mosquitto`.
3. `grafana/provisioning/datasources/influxdb.yaml`: type `influxdb`, `jsonData.version: Flux`, `organization: course`, `defaultBucket: greenhouse`, `secureJsonData.token: $INFLUX_TOKEN`, `uid: influx-gh`. `provisioning/dashboards/provider.yaml` loads `/var/lib/grafana/dashboards` (mount `grafana/dashboards`). Anonymous viewer on (`GF_AUTH_ANONYMOUS_ENABLED=true`).
4. `docker/nodered.Dockerfile`: `FROM nodered/node-red:4.1.18-22`, `RUN npm install --no-audit --no-fund @flowfuse/node-red-dashboard@1.38.0`. Mount `nodered/flows.json` to `/data/flows.json`, `nodered/settings.js` (no admin auth, `flowFile: 'flows.json'`, env `TEAM_ID` exposed so flows use `${TEAM_ID}` in topics via env-var substitution).
5. Placeholder `nodered/flows.json` = `[]` and `grafana/dashboards/greenhouse.json` minimal valid dashboard, if those files do not exist yet (T08/T09 overwrite them).
6. `tests/integration/test_infra.py`: (skip unless `GHDT_INT=1`) asserts MQTT pub/sub round trip, InfluxDB `/health` pass, bucket exists, Grafana datasource `influx-gh` health OK via `/api/datasources/uid/influx-gh/health`, Node-RED `/dashboard` returns 200 once flows exist.

**Acceptance:** `make up` → all four containers healthy within 90 s on a laptop; `make down` cleans; `make bridge-on` then `mosquitto_sub -h broker.hivemq.com -t 'course/<team>/greenhouse/cmd'` receives a locally published cmd.

**Verify:** `make up && GHDT_INT=1 pytest tests/integration/test_infra.py -q && docker compose ps`

---

### T06: Calibration pipeline and validation  *(Day 1 afternoon, ~2.5 h; needs T01 and T03)*

**Goal:** generate realistic noisy datasets, identify the twin parameters, validate, and write `params.json` + figures. This is the "Modelling and Twin Fidelity (20 %)" evidence.

**Owns:** `src/ghdt/calib/**`, `data/calib/**`, `data/validation/**`, `report/figures/calib_*.png`, `report/tables/calib_*.csv|md`, `src/ghdt/twin/params.json` (writes `params`, `kf`, `fit_info` keys only; keeps `controller`), `tests/unit/test_calib_*.py`, `tests/unit/test_param_recovery.py`.

**Inputs/contracts:** 6.7, `Plant`, `EdgeLogic` (for E5 rule-mode closed loop), `twin.model`, `twin.kf`, `twin.metrics`.

**Steps:**
1. `experiments.py`: build E1 to E5 in batch mode (speed 0). Drive the plant with scripted actuator schedules (E1 to E4) or with `EdgeLogic` in `rule` mode (E5). Record **only what the edge would publish** (telemetry dicts) to `data/calib/E{n}.csv` (one row per telemetry, flattened `act_*` columns) and truth separately to `data/calib/E{n}_truth.csv`. Seeds: E1 101, E2 102, E3 103, E4 104, E5 205, E6 306.
2. `fit.py`: loads training CSVs only (never `*_truth.csv`), drops rows with null temp, runs equation-error LS then multi-start output-error `least_squares` per 6.7, returns params + standard errors + residual stats. Tunes KF `q` over a log grid (1e-6 to 1e-2) minimising `rmse_h` on E4.
3. `evaluate.py`: runs the full twin pipeline (KF + matured-forecast ledger at 30 min) offline over E5 (and E6 once T07 exists: E6 uses `ghdt.twin.engine` in twin mode; if T07 is not merged yet, skip E6 and log it). Outputs metrics table `report/tables/calib_metrics.md` and CSV.
4. `plots.py`: `calib_fit_E2.png`, `calib_fit_E3.png` (measured vs simulated), `calib_validation_E5.png` (measured, KF estimate, matured 30-min forecast), `calib_rmse_vs_horizon.png`, `calib_residual_hist.png`. Matplotlib, 150 dpi, labelled axes with units.
5. `cli.py` (`ghdt-calibrate`): subcommands `generate`, `fit`, `evaluate`, `all`.
6. `tests/unit/test_calib_fit.py`: generate data from the **twin model itself** with known params + noise → fit recovers each param within 10 %. `tests/unit/test_param_recovery.py`: compares fitted `τ`, `k_h·τ` (heater steady gain) with values derived from truth params (the only allowed truth read), writes `report/tables/param_recovery.md`; it asserts only that the file is produced (recovery is reported, not forced).

**Acceptance:** `ghdt-calibrate all` runs in < 3 min; `params.json` updated; `rmse_h(30 min)` on E5 < 1.0 °C (if not, apply the allowed remedies in 6.7 and document in `NOTES.md`); all figures exist.

**Verify:** `ghdt-calibrate all && pytest tests/unit -k "calib or recovery" -q && cat report/tables/calib_metrics.md`

---

### T07: Twin engine, predictive controller, what-if and MQTT service  *(Day 1 afternoon, ~2.5 h; needs T03)*

**Goal:** the running digital twin: consumes telemetry, publishes predictions and commands, answers what-if, and detects device loss.

**Owns:** `src/ghdt/twin/{controller.py,whatif.py,engine.py,service.py}`, `tests/unit/test_controller.py`, `tests/unit/test_engine.py`.

**Inputs/contracts:** `TwinProtocol`, 5.4 to 5.6, 6.3 to 6.5, `params.json`, T03 modules.

**Steps:**
1. `controller.py`: `PredictiveController(cfg)` with `decide(now_ms, t_est, f_off, soil, lux, hour, current_act) -> (desired: dict, reasons: dict)` implementing 6.5 exactly (hysteresis, dwell timers in sim time, interlock, pump pulse + soak + latch band, grow schedule).
2. `engine.py`: `TwinEngine(params_path)` implementing `TwinProtocol`: dedupe by `seq`, ignore out-of-order `ts`; on telemetry: KF predict/update with payload `ts` deltas; exogenous estimator update; forecasts `t_pred_h` (current act) and `t_pred_h_off` (all off) + `traj`; ledger add/match; RMSEs; if telemetry `mode == "twin"` and not `fallback`, run controller and emit cmd (`src:"twin"`, `id` from `new_id("tw")`) **only when desired ≠ last known `state.act`** and not already pending (pending cleared by `on_state` with matching `last_cmd.id`, or after 15 s); forecast alarms `FORECAST_OVERHEAT` / `FORECAST_FROST` rate-limited 10 min; returns validated payloads.
3. `whatif.py`: `run_whatif(engine_snapshot, req) -> res`: baseline (current act) and scenario trajectories from the current KF state; never mutates engine state.
4. `service.py` (`ghdt-twin`): connect with LWT on `twin/status`; subscribe `telemetry`, `state`, `whatif/req`; publish results; watchdog thread: no telemetry for 30 s wall time → alarm `DEVICE_OFFLINE` (once). Logs one line per telemetry: `T=.. est=.. +30m=.. off+30m=.. rmse1=.. rmse30=.. cmd=..`. Flags `--params`, `--log-level`.
5. Tests: controller hysteresis (no chattering when F oscillates between 27.5 and 28.5), dwell respected, interlock, pump pulse pattern over 10 min with soil 30 %; engine end-to-end on a synthetic telemetry stream from the twin model: no cmd in `manual`/`rule`, cmds only on change in `twin`, all payloads validate, what-if does not change `t_est`.

**Acceptance:** tests pass; with T02 running at speed 10, the twin keeps the plant within [17, 30] °C over a simulated day with fewer than 40 fan/heater switches; `rmse_h` appears after 30 simulated minutes.

**Verify:** `pytest tests/unit -k "controller or engine" -q` then (with `make up`) `ghdt-sim --speed 10 --duration-s 3600 & ghdt-twin --log-level INFO` (watch for cmd lines and `rmse30`)

---

### T08: Recorder (MQTT → InfluxDB + CSV) and Grafana dashboard  *(Day 1 afternoon, ~2 h; needs T05)*

**Goal:** persistent history and the analysis dashboard with the key "measured vs predicted" chart.

**Owns:** `src/ghdt/recorder/**`, `grafana/dashboards/greenhouse.json`, `tests/unit/test_recorder.py`, `tests/integration/test_recorder_int.py`.

**Inputs/contracts:** 5.4, 5.5, 5.7, Grafana datasource uid `influx-gh`.

**Steps:**
1. `influx.py`: map each topic payload to `influxdb_client.Point` per 5.7 (time = `ts`, `WritePrecision.MS`), batching write API (flush 1 s), skip nulls.
2. `csvlog.py`: one CSV per topic per run under `data/runs/<run_start>/` (flattened columns).
3. `service.py` (`ghdt-recorder`): subscribes `P/#`, routes by topic suffix, never crashes on a bad payload (log + count), `--no-influx` flag for CSV only.
4. `greenhouse.json` (schemaVersion current for Grafana 12, datasource uid `influx-gh`, Flux queries, template var `team`, refresh 5 s, default range last 1 h). Panels: (1) **Temperature: measured vs twin** (`t_meas`, `t_est`, `t_pred_h_for_now` as dashed), (2) RMSE stat + time series (`rmse_1step`, `rmse_h`, threshold line 1.0), (3) Humidity, (4) Soil, (5) Light (lux), (6) Outdoor T, (7) actuator **state timeline** (fan, heater, pump, grow > 0), (8) mode/fallback state timeline, (9) alarms table, (10) forecast `t_pred_h` vs `t_pred_h_off`.
5. Unit test: payload → Point line protocol for every example in `contracts/examples`. Integration test (`GHDT_INT=1`): publish 20 telemetry + predict, query Flux, rows present; Grafana `/api/dashboards/uid/greenhouse-dt` returns 200.

**Acceptance:** with sim + twin + recorder running for 2 min at speed 1, every Grafana panel shows data at `http://localhost:3000/d/greenhouse-dt`.

**Verify:** `pytest tests/unit/test_recorder.py -q && GHDT_INT=1 pytest tests/integration/test_recorder_int.py -q`

---

### T09: Node-RED Dashboard 2 (live monitoring, control, what-if)  *(Day 1 evening, ~2.5 h; needs T05; what-if page needs T07 contract only)*

**Goal:** the operator dashboard: live gauges/charts of the 4 variables, manual control, mode switch, twin view, what-if, alarms.

**Owns:** `nodered/build_flows.py`, `nodered/flows.json` (generated), `tests/unit/test_flows.py`, `tests/integration/test_nodered_int.py`.

**Inputs/contracts:** 5.4 to 5.6; `@flowfuse/node-red-dashboard` 1.38 node types (`ui-base`, `ui-theme`, `ui-page`, `ui-group`, `ui-gauge`, `ui-chart`, `ui-switch`, `ui-dropdown`, `ui-slider`, `ui-text`, `ui-button`, `ui-table`, `ui-notification`). Check the exact property names against the Dashboard 2 docs (dashboard.flowfuse.com) before writing the generator.

**Steps:**
1. Write `build_flows.py` that **generates** `flows.json` deterministically (stable ids from hashes) so flows are reviewable and testable. MQTT broker config node: host `mosquitto` (overridable `--host localhost` for non-Docker), port 1883. Topics use `course/${TEAM_ID}/greenhouse/...` (Node-RED env substitution).
2. Pages:
   - **Live:** 4 gauges (T 0 to 50 °C, RH, soil, lux) + 4 line charts (last 30 min); outdoor T text; actuator LEDs/text from `state`; `status` online indicator.
   - **Control:** mode dropdown (`manual`/`rule`/`twin`) → `cmd {mode}`; switches fan/heater/pump → `cmd {set}` with `src:"dashboard"`, `id` generated in a function node; grow slider 0 to 100; switches reflect `state` (feedback without re-sending: use `passthru` false and set from state); last command ack text (`accepted`/`reason`).
   - **Twin:** chart measured vs predicted (`t_meas`, `t_est`, `t_pred_h_for_now`), forecast trajectory chart (`traj`, replaced on each message), texts: T+30, T+30 (do nothing), RMSE 1-step, RMSE 30-min, last decision reason.
   - **What-if:** fan/heater switches + grow slider + horizon dropdown (15/30/60 min) + Run button → `twin/whatif/req`; chart with `traj` vs `baseline_traj`; result text `t_end` vs `baseline_t_end`.
   - **Alarms:** notification toast for `crit`; table of last 50 alarms.
3. `make flows` runs the generator; T05's compose mounts the result.
4. `test_flows.py`: JSON valid; every `mqtt out` topic is one of the contract topics; every `ui-*` node references an existing group/page; all cmd-building function nodes produce payloads that validate (extract function code into small JS-free templates or test the produced example messages stored alongside).
5. `test_nodered_int.py` (`GHDT_INT=1`): `GET /flows` returns our node count; `GET /dashboard` 200; publish a fake telemetry and use `mosquitto_sub` to confirm no cmd echo; simulate a switch by POSTing to an `http in` test hook **only if** it is trivial, otherwise verify by manual checklist in `firmware/README.md`-style `nodered/README.md`.

**Acceptance:** `http://localhost:1880/dashboard` shows all five pages populated while sim + twin run; toggling the fan switch changes the plant (fan LED in state, T curve bends) within one 5-s sample; mode change to `twin` starts twin commands; what-if returns a chart in < 1 s.

**Verify:** `python nodered/build_flows.py && pytest tests/unit/test_flows.py -q && docker compose restart nodered && GHDT_INT=1 pytest tests/integration/test_nodered_int.py -q`

---

### T10: End-to-end integration, hardening and demo scripts  *(Day 2 morning, ~2 h; needs T02, T06, T07, T08, T09)*

**Goal:** prove the whole loop works together, measure latency, fix integration bugs, and make the demo one command.

**Owns:** `tests/integration/test_e2e.py`, `scripts/demo.sh`, `scripts/smoke.sh`, `src/ghdt/experiments/latency.py`, Makefile targets `demo`, `test-int`. May fix bugs in any module **only** with a minimal patch and a `NOTES.md` entry naming the file and reason.

**Steps:**
1. `test_e2e.py` (`GHDT_INT=1`): start `ghdt-sim --speed 20`, `ghdt-twin`, `ghdt-recorder` as subprocesses against the compose broker; over 120 s wall assert: telemetry interval = 5 s ± 0.5 s in **sim time**; ≥ 95 % of telemetry get a `twin/predict` with the same `seq`; set mode `twin` → at least one twin cmd and matching `state.last_cmd.accepted`; dashboard-style cmd → mode `manual` and twin cmds rejected with reason; kill twin → `TWIN_OFFLINE` alarm and `fallback:true` within 30 s sim; restart twin → fallback clears; InfluxDB has rows in `telemetry`, `twin`, `state`.
2. `latency.py`: L1 (telemetry `ts` → twin receive, wall) and L2 (cmd publish → `state` with that id) for N = 100 at speed 1; outputs `report/tables/latency.md` (mean, p50, p95, max). Run L2 also in mode B later (T12).
3. `scripts/demo.sh`: `make up`, `make app-up` (or host processes), print the URLs (Node-RED dashboard, Grafana dashboard), and tail the twin log. `scripts/smoke.sh`: 60-s quick check for the day of the defence.

**Acceptance:** `make test-int` green twice in a row; latency table produced (expect L1 < 50 ms, L2 < 200 ms locally).

**Verify:** `make up && make test-int && python -m ghdt.experiments.latency --n 100 && cat report/tables/latency.md`

---

### T11: Experiments, what-if scenarios and result figures  *(Day 2 morning, ~2.5 h; needs T06, T07, T02; parallel with T10)*

**Goal:** the quantitative results chapter: control comparison, what-if, final validation E6.

**Owns:** `src/ghdt/experiments/{scenarios.py,closed_loop.py,kpis.py,cli.py}`, `data/experiments/**`, `report/figures/exp_*.png`, `report/tables/exp_*.md`, `tests/unit/test_experiments.py`.

**Inputs/contracts:** 6.8; in-process `Plant`, `EdgeLogic`, `TwinEngine` (no MQTT, batch mode D, message dicts passed directly; twin cmds go to `edge.on_command`, edge state to `engine.on_state`, predict ts to `edge.on_twin_heartbeat`).

**Steps:**
1. `closed_loop.py`: `run(mode, seed, hours, overrides, whatif_at=None) -> DataFrame` wiring the three objects exactly like the MQTT path, including the 5-s sampling.
2. `kpis.py`: KPIs of 6.8.
3. `cli.py` (`ghdt-experiments`): `control` (X1 to X3, seed 777, 48 h), `whatif` (W1 to W3), `e6` (final validation, seed 306, calls `ghdt.calib.evaluate` with twin mode) and `all`.
4. Figures: `exp_control_temps.png` (3 stacked panels, comfort band shaded, actuators as step plots), `exp_kpis.png` (bar chart), `exp_whatif_W1.png`, `W2`, `W3` (forecast vs what actually happened), `exp_soil_pump.png` (rule continuous pumping vs twin pulsed). Tables `exp_kpis.md`, `exp_whatif.md`.
5. Unit test: 2-h run of each mode completes, KPIs finite, X1 (no control) has more degree-minutes out of band than X3.

**Acceptance:** `ghdt-experiments all` < 5 min; twin mode reduces degree-minutes out of band vs rule mode, or the result is reported honestly with an explanation in `NOTES.md`; W3 triggers `FORECAST_OVERHEAT` or shows rising `rmse_h`.

**Verify:** `ghdt-experiments all && pytest tests/unit/test_experiments.py -q && ls report/figures/exp_*`

---

### T12: Wokwi software-in-the-loop run (mode B) and firmware parity  *(Day 2 morning, ~1.5 h agent + 20 min human; needs T04, T05, T10)*

**Goal:** show the **real firmware** closing the loop with the virtual greenhouse through MQTT, and prove it behaves like the Python edge.

**Owns:** `firmware/SIL.md`, `scripts/wokwi_sil.sh`, `tests/integration/test_wokwi_sil.py`, `report/tables/latency_wokwi.md`, `report/figures/wokwi_*.png` (screenshots added by the team).

**Steps:**
1. `scripts/wokwi_sil.sh`: checks `.env TEAM_ID` is not the default, `make bridge-on`, starts `ghdt-sim --edge external --speed 1`, `ghdt-twin`, `ghdt-recorder`, prints instructions: build bundle with `SENSOR_SOURCE=SRC_PLANT`, open wokwi.com, paste, start.
2. `test_wokwi_sil.py` (`GHDT_INT=1 GHDT_WOKWI=1`, run while the human has Wokwi running): asserts telemetry with `src:"wokwi"` arrives at 5 s ± 1 s; `temp` tracks `sim/truth.T_a` within 1 °C; sending `{"set":{"fan":1}}` → `state.act.fan == 1` and plant `T_a` slope changes within 60 s; L2 latency via HiveMQ → `latency_wokwi.md`.
3. `firmware/SIL.md`: step-by-step for the team with expected screenshots (Wokwi circuit with fan LED on, Node-RED Twin page, Grafana panel), and the parity statement: which `edge_logic.md` scenarios were checked live.

**Acceptance:** test passes once with Wokwi running; screenshots saved to `report/figures/wokwi_*.png`.

**Verify:** `bash scripts/wokwi_sil.sh` then `GHDT_INT=1 GHDT_WOKWI=1 pytest tests/integration/test_wokwi_sil.py -q`

---

### T13: Report engineering assets (virtual hardware chapter, diagrams)  *(Day 2 morning, ~1.5 h; needs T04; parallel)*

**Goal:** everything report chapters 3, 4 and 6 need, generated from code so it matches the implementation.

**Owns:** `report/schematic/**`, `report/diagrams/**`, `report/tables/{bom,wiring,power_budget,topics}.md`, `report/figures/{schematic,architecture,dataflow,firmware_flowchart,sequence_cmd}.png|svg`.

**Steps:**
1. `report/schematic/schematic.py` (schemdraw): ESP32 block with labelled pins, DHT22 ×2 with 10 kΩ pull-ups, soil sensor, BH1750-equivalent LDR divider, 3 relay channels with flyback-protected loads, MOSFET (IRLZ44N logic-level) PWM grow strip, OLED, 5 V/12 V rails → `schematic.svg/png`.
2. `report/tables/wiring.md` generated from `firmware/src/config.h` + `diagram.json` (reuse `check_diagram.py` parser).
3. `report/tables/bom.md`: **reference BOM** (catalogue parts, qty, approximate EGP price from the old plan, clearly labelled "reference cost for a physical build; not purchased; virtual equivalents used") with a column "Simulated by".
4. `report/tables/power_budget.md`: per component current/voltage (datasheet typical values, cite source in a column) → total at 5 V and 12 V, recommended supply.
5. Mermaid sources (`architecture.mmd`, `dataflow.mmd`, `firmware_flowchart.mmd`, `sequence_cmd.mmd`) rendered with `npx -y @mermaid-js/mermaid-cli` (if Node is unavailable, keep `.mmd` and note it).
6. `report/tables/topics.md` from `contracts/topics.md`.

**Acceptance:** all files exist and render; wiring table equals firmware pins.

**Verify:** `python report/schematic/schematic.py && ls report/figures report/tables`

---

### T14: Report draft, slides outline, demo-video script, defence Q&A  *(Day 2 afternoon, ~2 h; needs T11, T13, ideally T10/T12)*

**Goal:** first full draft following catalogue section 2, using **only real numbers from `report/tables`** and real figures.

**Owns:** `report/chapters/*.md`, `report/slides_outline.md`, `report/video_script.md`, `report/qa.md`, `report/references_candidates.md`.

**Steps:**
1. Chapters `00_abstract.md` to `08_conclusion.md` + `appendices.md` per catalogue section 2 page targets. Ch. 4 = virtual prototype (Wokwi + schematic + reference BOM + power budget) with the honesty statement of section 4. Ch. 5 = equations 6.1 vs 6.2 (explain the deliberate mismatch), calibration, KF, matured-forecast RMSE definition. Ch. 7 = calibration metrics, control KPIs, what-if, latency, limitations.
2. Every number is pulled from `report/tables/*.md` (cite the file in an HTML comment next to the number). Missing tables → write `[[TODO: run TXX]]`, never invent numbers.
3. `references_candidates.md`: ≥ 15 candidate sources (2019+) on agricultural digital twins, greenhouse climate models, IoT sensing, with DOI/URL. Mark every entry **UNVERIFIED**; the team opens and verifies each before citing (catalogue requires ≥ 10, IEEE style).
4. `slides_outline.md` (12 slides with speaker notes), `video_script.md` (4 min, shot list: Wokwi circuit, Node-RED, Grafana measured vs predicted, twin taking over, what-if, fallback when twin killed), `qa.md` (≥ 40 examiner questions with answers covering data flow, topics, model equation, why fan multiplies exchange, KF, RMSE definition, why simulation, safety, watchdog).
5. AI-use declaration paragraph for the methodology chapter (check course policy).

**Acceptance:** every chapter exists; no number without a table source; references all marked UNVERIFIED.

**Verify:** `grep -c "UNVERIFIED" report/references_candidates.md && grep -rn "TODO" report/chapters | wc -l`

---

### T15: README, final polish and release check  *(Day 2 late afternoon, ~1 h; last)*

**Goal:** a repo an examiner can clone and run.

**Owns:** `README.md`, `docs/RUNBOOK.md`, Makefile target `release-check`.

**Steps:**
1. `README.md`: what it is, architecture image, quick start (5 commands), modes A to D, results summary (RMSE, KPIs, latency from tables), repo map, credits (catalogue templates A.1 to A.3, libraries), AI-use statement.
2. `docs/RUNBOOK.md`: defence-day checklist, troubleshooting (ports busy, Docker not running, HiveMQ unreachable → run mode A only, Node-RED dashboard blank → `make flows`).
3. `release-check`: `make lint test`, `make up`, `make test-int`, `ghdt-calibrate evaluate`, `ghdt-experiments control --hours 2`, `cd firmware && pio run`.

**Acceptance:** fresh clone + `.env` + `make release-check` passes.

**Verify:** `make release-check`

---

## 10. Two-Day Schedule

Assumes 3 to 4 Claude Code agents in parallel (separate git worktrees: `git worktree add ../gh-T01 -b task/T01-plant`), and one human "integrator" who merges branches and runs verify commands. Times are a guide; gates are what matter.

### Day 1: build every component

| Time | Agent 1 | Agent 2 | Agent 3 | Agent 4 | Humans |
|---|---|---|---|---|---|
| 09:00 to 10:00 | **T00** | n/a | n/a | n/a | Install tools (3.2); **ask instructor** (3.3); create Wokwi account; choose `TEAM_ID` |
| 10:00 to 12:30 | **T01** plant | **T02** edge logic (unit + scenarios) | **T03** twin core | **T04** firmware | Merge T00; review contracts together (30 min understanding session) |
| 12:30 to 14:00 | T02 runtime (after T01 merge) | **T05** infra | T03 finish | T04 finish | Run T04 in Wokwi standalone (mode C) |
| 14:00 to 16:30 | **T06** calibration | **T07** twin service | **T08** recorder + Grafana | **T09** Node-RED | Understanding sessions: plant vs twin model, KF |
| 16:30 to 18:00 | T06 finish | T07 finish | T08 finish | T09 continue | Merge all; run `make up && make sim & make twin` |

**Gate G1 (end of Day 1):** `make test` green; mode A live loop visible in Node-RED and Grafana; `params.json` calibrated; E5 `rmse_h(30 min)` reported.

### Day 2: integrate, prove, document

| Time | Agent 1 | Agent 2 | Agent 3 | Agent 4 | Humans |
|---|---|---|---|---|---|
| 09:00 to 11:00 | **T10** e2e + latency | **T11** experiments | **T13** report assets | T09 finish / bug fixes | Mode B: run **T12** with Wokwi (needs 20 min of human browser time) |
| 11:00 to 13:00 | T12 test + latency via HiveMQ | T11 finish (E6, what-if) | T13 finish | n/a | Take screenshots; understanding sessions: controller, what-if |
| 13:00 to 15:30 | **T14** report draft | n/a | n/a | n/a | Verify references; record demo video (mode A at `--speed 10` for time-lapse + mode B clip) |
| 15:30 to 17:00 | **T15** README / release check | n/a | n/a | n/a | Review report numbers vs tables; slides |
| 17:00 to 18:00 | n/a | n/a | n/a | n/a | Mock defence with `report/qa.md` |

**Gate G2 (end of Day 2):** `make release-check` green; all deliverables of section 12 exist.

### Parallelism map

| Task | Depends on | Can run in parallel with |
|---|---|---|
| T00 | n/a | none |
| T01 | T00 | T02 (logic part), T03, T04, T05 |
| T02 | T00 (logic); T01 (runtime) | T01, T03, T04, T05 |
| T03 | T00 | T01, T02, T04, T05 |
| T04 | T00 | T01, T02, T03, T05 |
| T05 | T00 | T01 to T04 |
| T06 | T01, T03 | T07, T08, T09 |
| T07 | T03 | T06, T08, T09 |
| T08 | T05 | T06, T07, T09 |
| T09 | T05 (+ T07 contract only) | T06, T07, T08 |
| T10 | T02, T06, T07, T08, T09 | T11, T13 |
| T11 | T02, T06, T07 | T10, T13 |
| T12 | T04, T05, T10 | T11, T13 |
| T13 | T04 | T10, T11, T12 |
| T14 | T11, T13 | T15 (partially) |
| T15 | T10 to T14 | none |

**If you fall behind (cut list, in order):** drop T12 automated test (keep a manual Wokwi screenshot), drop Grafana panels 8 to 10, drop what-if W3, drop Node-RED Alarms page (keep toast). Never cut T06, T07 or the measured-vs-predicted chart: they carry 35 % of the rubric.

---

## 11. Understanding Sessions (mandatory, short)

After each merge, one team member asks Claude: *"Explain module X line by line in simple Arabic, then give me 5 examiner questions with answers."* Everyone must be able to explain without notes:
1. The data flow and each MQTT topic/payload.
2. Why the truth plant differs from the twin model, and what that means for RMSE.
3. The twin equation; why the fan multiplies the exchange rate; what `τ`, `c_f`, `k_h`, `g_l`, `b` mean.
4. Least-squares calibration, train/validation split by experiment, the matured 30-min forecast RMSE.
5. The Kalman filter in one sentence: "a weighted average of model and sensor where the weight comes from their uncertainties".
6. Why the controller uses the do-nothing forecast, hysteresis and dwell time.
7. Modes, precedence, safety, watchdog fallback.

---

## 12. Deliverables Checklist (catalogue) and Where Each Comes From

| Deliverable | Source |
|---|---|
| Final report (PDF/DOCX) | T14 draft, team edits, export |
| Git repository (firmware, twin, dashboards, compose) | T00 to T15 |
| Demo video 3 to 5 min "physical and twin side by side" | Wokwi circuit (left) + Node-RED/Grafana (right), script from T14 |
| Slides 10 to 12 | T14 outline |
| Dataset CSV | `data/calib`, `data/validation`, `data/experiments`, `data/runs` |

---

## 13. Sources Checked for This Plan (2026-12-06)

- Catalogue: *Digital Twin Engineering: Catalogue of 40 Course Projects*, Project 1, sections 1.2, 2, 2.1, 2.2, Appendices A and B.
- Wokwi ESP32 Wi-Fi guide (Public vs Private Gateway; Private Gateway for paying users only): https://docs.wokwi.com/guides/esp32-wifi
- Wokwi supported hardware (DHT22, photoresistor, relay module, potentiometer, SSD1306 present; no BH1750, no fan part): https://docs.wokwi.com/getting-started/supported-hardware
- Wokwi CLI (token from the Wokwi CI dashboard; optional here): https://github.com/wokwi/wokwi-cli
- `@flowfuse/node-red-dashboard` 1.38.0 (npm, checked 2026-12-06): https://flows.nodered.org/node/@flowfuse/node-red-dashboard
- PyPI versions checked 2026-12-06: paho-mqtt 2.2.0, influxdb-client 1.50.0, numpy 2.5.x, scipy 1.18.x, pandas 3.1.x, platformio 6.2.0, schemdraw 0.23.
- Docker Hub tags checked 2026-12-06: eclipse-mosquitto 2.0.23, influxdb 2.10.1, grafana 12.4.16, nodered/node-red 4.1.18 / 5.0.10.
