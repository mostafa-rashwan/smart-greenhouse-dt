# 1 Introduction

## 1.1 Background

Protected cultivation lets growers control what open fields cannot: temperature, humidity, water and light.
Small greenhouses, however, are usually run by simple thermostats: a fan switches on above a threshold and a
heater below another. Such rules react only after the air has already drifted, and in a small, light envelope
the temperature can rise by several degrees within minutes of full sun. The IoT era makes cheap sensing and
connectivity available (ESP32 micro-controllers, MQTT brokers, time-series databases), which opens the door to
controllers that *anticipate* instead of react.

A **digital twin** (DT) is a virtual representation of a physical asset that is kept synchronised with it by
data and that can feed decisions back to it [1], [2], [14]. Unlike a dashboard (data only) or an offline model
(no data), a DT closes the loop: measurements correct the model, and the model's predictions drive actions.

## 1.2 Problem statement

How can a low-cost greenhouse controller use a calibrated model, synchronised with live sensor data, to (a)
estimate the current air temperature despite noisy and missing readings, (b) forecast it 30 minutes ahead, and
(c) switch the fan and heater *before* the temperature leaves the comfort band, while remaining safe if the
model or the network fails?

## 1.3 Why a digital twin

- **Prediction:** a model plus filtered state gives a 30-minute forecast that a rule cannot.
- **What-if:** the operator can ask "what happens if I turn the heater on now?" without touching the plant.
- **Diagnosis:** a growing gap between predicted and measured temperature signals a fault (Chapter 7, W3).
- **Comparison on identical weather:** in simulation, controllers can be compared fairly on the same weather
  seed, which no physical experiment can repeat.

## 1.4 Goals and objectives

1. Build all five DT layers (physical, edge, communication, model, application) end to end (Chapter 3).
2. Identify a first-order thermal model from noisy data and validate it on unseen weather; target 30-minute
   forecast RMSE < 1.0 °C (Chapter 5).
3. Synchronise the twin with live data every 5 s with sub-second latency (Chapter 7).
4. Compare no control, rule control and twin predictive control on identical weather (Chapter 7).
5. Keep the edge safe on its own: local safety rules and a watchdog fallback when the twin is silent.

## 1.5 Scope and the simulation decision

The project was built in two days without purchasing hardware. The physical greenhouse is replaced by a
hidden, deliberately richer simulator (two thermal nodes instead of the twin's one), and the ESP32 firmware runs
in the Wokwi browser simulator. Chapter 4 gives the reference hardware (schematic, BOM, power budget) a
physical build would use, and Chapter 7 states clearly what a simulated plant can and cannot prove.

## 1.6 Report organisation

Chapter 2 reviews agricultural digital twins, greenhouse models and IoT sensing. Chapter 3 presents the
architecture and data flow, Chapter 4 the (virtual) hardware, Chapter 5 the model, calibration and Kalman
filter, Chapter 6 the software, Chapter 7 the results, and Chapter 8 concludes.
