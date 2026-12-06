# 2 Literature Review

> All sources below come from `report/references_candidates.md` and are **UNVERIFIED** until a team member
> opens each one and checks the claim attributed to it. Remove or replace any that do not hold.

## 2.1 Digital twins: definitions

Tao et al. [14] survey digital twins in industry and describe the twin as a virtual model, linked to its
physical counterpart by data, that supports simulation, monitoring and decision making across the life cycle.
Jones et al. [16] review the term systematically and separate a *digital model* (no automatic data exchange),
a *digital shadow* (one-way, physical to virtual) and a *digital twin* (two-way). Fuller et al. [15] list the
enabling technologies (IoT, data analytics, modelling) and the open challenges: data quality, latency,
standardisation and model validation. This project is a twin in the strict sense of [16]: telemetry updates the
model state and the model's controller commands the actuators.

## 2.2 Digital twins in agriculture

Verdouw et al. [2] propose a typology of agricultural twins (imaginary, monitoring, predictive, prescriptive,
autonomous, recollection) and an IoT-based reference architecture, applied to five use cases including
greenhouse horticulture. Pylianidis et al. [1] combine a literature review with a survey of cases and find that
agricultural adoption lags behind industry; they propose an application-based roadmap. More recent reviews
[4], [5], [6] cover crop, soil, livestock and forestry twins and repeat the same gaps: few closed-loop
deployments, little quantitative validation, and models that are rarely calibrated against data.

## 2.3 Greenhouse digital twins and climate models

Ariesen-Verschuur et al. [3] review digital twins in greenhouse horticulture; they report only eight articles
that explicitly address greenhouse twins and over one hundred that apply the concept implicitly, mostly for
climate control, energy management and lighting. Howard et al. [7] and [8] describe greenhouse DT frameworks
and architectures; [9] models the temperature inside a greenhouse tunnel as a DT component; [20] presents a
predictive greenhouse twin for controlled-environment agriculture. On the modelling side, GreenLight [10] is an
open-source, physics-based greenhouse model with many states, validated on real data with an indoor-temperature
RMSE of about 1.7 to 2.0 °C (to be verified in [10]). Such high-order models are accurate but need many
parameters; a first-order lumped model, as used here, needs five and can be identified from a few hours of
data.

## 2.4 Predictive control of greenhouse climate

Bersani et al. [11] review model predictive control (MPC) for greenhouses and note that few studies compare MPC
with traditional rule-based control. Lin et al. [13] apply MPC to a Venlo greenhouse with energy, water and
CO2 costs; Kerkhof and Keviczky [12] control a simulated greenhouse with a data-driven predictive method. These
works optimise over a horizon; this project uses a simpler *forecast-threshold* controller (switch when the
30-minute forecast crosses a band) that is easy to explain and run on a laptop, and compares it with rules on
identical weather.

## 2.5 IoT sensing and communication

Farooq et al. [17] survey IoT in agriculture (sensors, networks, platforms) and identify MQTT as a common
lightweight protocol. Greenhouse monitoring systems built from low-cost nodes, MQTT and Grafana dashboards are
widely reported, e.g. [18]. Eclipse Mosquitto [19] is the open-source broker used in this work.

## 2.6 Comparison

| Work | Twin type [2] | Model | Data assimilation | Control from twin | Validation metric |
|---|---|---|---|---|---|
| Verdouw et al. [2] | framework | n/a | n/a | conceptual | use cases |
| Pylianidis et al. [1] | review | n/a | n/a | n/a | n/a |
| Ariesen-Verschuur et al. [3] | review (greenhouse) | various | rarely | rarely | n/a |
| Katzin et al. GreenLight [10] | model | high-order physics | no | no | temperature RMSE |
| Bersani et al. [11] | review (MPC) | various | n/a | yes (MPC) | energy, comfort |
| Howard et al. [7] | framework (greenhouse) | to verify | to verify | to verify | n/a |
| **This work** | **predictive + prescriptive** | **1st-order, 5 params, blind LSQ** | **scalar Kalman filter** | **yes, with edge fallback** | **matured 30-min RMSE, KPIs, latency** |

## 2.7 Research gap

The reviews agree that agricultural twins are rarely closed-loop and rarely validated quantitatively. In
particular, (i) the forecast error of a *running* twin (forecasts compared with the measurement that arrives
30 minutes later) is seldom reported, (ii) predictive and rule-based control are seldom compared on identical
weather, and (iii) safety when the twin fails is rarely addressed. This project addresses all three on a
low-cost architecture, with the honest limitation that the plant is simulated.
