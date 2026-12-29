# coding.py: PDF 2, the code explained: English first, Egyptian Arabic directly under it.
from common import build, code, cover, fig, pair, table

P = pair
body = cover("Smart Greenhouse<br>Code Explained", "Every module and every important line · English with Arabic under it",
             "Python twin · ESP32 firmware · MQTT contracts")

# ------------------------------------------------------------------ 1. big picture
body += "<h1>1. The big picture · الصورة الكاملة</h1>"
body += P("The system is a loop of four programs that only talk through MQTT: the <b>plant</b> (the hidden greenhouse), the <b>edge</b> (the ESP32 logic), "
          "the <b>twin</b> (estimation, forecast, control) and the <b>recorder</b> (stores everything). The Python edge and the C++ firmware implement the "
          "same specification (<code>contracts/edge_logic.md</code>), so either can sit in the loop.",
          "السيستم كله 4 برامج بيتكلموا مع بعض بـ MQTT بس: الـ <b>plant</b> (الصوبة المخفية)، والـ <b>edge</b> (منطق الـ ESP32)، والـ <b>twin</b> "
          "(تقدير وتوقع وتحكم)، والـ <b>recorder</b> (بيسجل كل حاجة). الـ edge بنسختين: Python و C++ firmware، والاتنين مبنيين على نفس الـ spec "
          "(<code>contracts/edge_logic.md</code>) علشان أي واحد فيهم يشتغل مكان التاني.")
body += fig("dataflow.png", "Figure 1: data flow · مسار البيانات")
body += fig("sequence_cmd.png", "Figure 2: what happens when a command is sent · اللي بيحصل لما تبعت أمر")
body += P("<b>MQTT topics</b> (all under <code>course/&lt;TEAM_ID&gt;/greenhouse/</code>, built by <code>ghdt.common.topics.Topics</code>). "
          "Every payload is JSON with <code>\"v\":1</code> and a <code>ts</code> in epoch milliseconds, validated against <code>contracts/schemas/*.schema.json</code>.",
          "كل الـ topics تحت <code>course/&lt;TEAM_ID&gt;/greenhouse/</code> والـ class <code>Topics</code> هو اللي بيبنيها (علشان مفيش typo). كل رسالة JSON فيها "
          "<code>\"v\":1</code> و <code>ts</code> بالـ milliseconds، وبتتفحص ضد الـ schemas اللي في <code>contracts/schemas</code>.")
body += table(["Topic", "Publisher → Subscriber", "Content · المحتوى"], [
    ["<code>telemetry</code>", "edge → twin, recorder, Node-RED", "readings every 5 s + actuators + mode · القراءات كل 5 ثواني"],
    ["<code>cmd</code>", "twin / Node-RED / CLI → edge", "<code>set</code> actuators and/or <code>mode</code> · أوامر التحكم"],
    ["<code>state</code>", "edge → twin, sim, Node-RED (retained)", "effective actuators, mode, fallback, <code>last_cmd</code> (accepted or not) · حالة الأجهزة ورد على آخر أمر"],
    ["<code>status</code>", "edge (+ LWT) → all (retained)", "<code>online</code> true/false · الجهاز شغال ولا لأ"],
    ["<code>alarm</code>", "edge and twin → recorder, Node-RED", "code, severity, value, msg · الإنذارات"],
    ["<code>twin/predict</code>", "twin → edge, recorder, Node-RED", "estimate, forecast, RMSE; also the watchdog heartbeat · التوقع، وكمان heartbeat للـ edge"],
    ["<code>twin/status</code>", "twin (+ LWT)", "twin online or not · الـ twin شغال ولا لأ"],
    ["<code>twin/whatif/req | res</code>", "Node-RED ↔ twin", "what-if request and answer · طلب what-if والرد"],
    ["<code>sim/env</code>", "plant → Wokwi firmware (mode B)", "raw sensor values from the virtual plant · قراءات الصوبة الوهمية للـ firmware"],
    ["<code>sim/truth</code>", "plant → recorder (evaluation only)", "true hidden state; <b>the twin never reads it</b> · الحالة الحقيقية، الـ twin ممنوع يقراها"],
])
body += P("<b>Golden rule:</b> the twin only sees what a real twin would see: telemetry and state. It never imports <code>ghdt.plant</code> and never subscribes to "
          "<code>sim/truth</code>; otherwise the accuracy numbers would be cheating.",
          "<b>القاعدة الذهبية:</b> الـ twin بيشوف بس اللي twin حقيقي هيشوفه: telemetry و state. مفيش import لـ <code>ghdt.plant</code> ومفيش subscribe على "
          "<code>sim/truth</code>، وإلا الأرقام تبقى غش.")

# ------------------------------------------------------------------ 2. file map
body += "<h1 class='new'>2. File map · خريطة الملفات</h1>"
fm = [
    ["<code>common/settings.py</code>", "Loads TEAM_ID, broker, Influx settings from env/.env", "بيقرا الإعدادات من <code>.env</code>"],
    ["<code>common/topics.py</code>", "All MQTT topic names", "أسماء الـ topics كلها"],
    ["<code>common/schemas.py</code>", "JSON-schema validation of payloads", "بيفحص كل رسالة ضد الـ schema"],
    ["<code>common/mqttio.py</code>", "Connect with LWT + publish helper", "اتصال MQTT و LWT ودالة publish"],
    ["<code>common/clock.py</code>", "SimClock: sim time at 1x, 10x or max speed", "ساعة المحاكاة بسرعة متغيرة"],
    ["<code>common/interfaces.py</code>", "Actuators, SensorReadings, Protocols", "الأنواع المشتركة بين plant/edge/twin"],
    ["<code>plant/physics.py</code>", "Differential equations + RK4", "معادلات الصوبة الحقيقية وحلّها"],
    ["<code>plant/plant.py</code>", "Plant object: step, read_sensors, truth", "الصوبة الوهمية"],
    ["<code>plant/weather.py</code>", "Seeded daily weather + OU noise", "طقس بره بالـ seed"],
    ["<code>plant/sensors.py</code>", "DHT22/soil/BH1750 error models", "الـ noise بتاع الحساسات"],
    ["<code>plant/params.py</code>", "Loads <code>truth_params.yaml</code>", "ثوابت الصوبة"],
    ["<code>edge/logic.py</code>", "Edge brain: modes, rules, safety, watchdog, commands", "عقل الـ ESP32 (نسخة Python)"],
    ["<code>edge/node.py</code>", "<code>ghdt-sim</code>: plant + edge over MQTT", "برنامج المحاكاة"],
    ["<code>twin/model.py</code>", "First-order temperature model (exact step)", "معادلة الحرارة"],
    ["<code>twin/kf.py</code>", "Scalar Kalman filter", "فلتر Kalman"],
    ["<code>twin/forecast.py</code>", "30-min forecast, exogenous estimator", "توقع 30 دقيقة"],
    ["<code>twin/controller.py</code>", "Predictive controller with hysteresis + dwell", "الـ controller التنبؤي"],
    ["<code>twin/engine.py</code>", "Telemetry in → predict/cmd/alarm out (no MQTT)", "قلب الـ twin"],
    ["<code>twin/whatif.py</code>", "What-if trajectories", "حساب الـ what-if"],
    ["<code>twin/metrics.py</code>", "Rolling RMSE and matured-forecast ledger", "حساب الـ RMSE"],
    ["<code>twin/service.py</code>", "<code>ghdt-twin</code>: engine over MQTT + watchdog", "برنامج الـ twin"],
    ["<code>recorder/*</code>", "MQTT → InfluxDB points + CSV", "تسجيل في InfluxDB و CSV"],
    ["<code>calib/*</code>", "Datasets E1 to E6, least-squares fit, evaluation, plots", "معايرة الـ twin وتقييمه"],
    ["<code>experiments/*</code>", "Closed-loop batch runs, KPIs, latency", "التجارب والـ KPIs"],
    ["<code>firmware/src/sketch.ino</code>", "<code>setup()</code> / <code>loop()</code> of the ESP32", "البرنامج الرئيسي للـ ESP32"],
    ["<code>firmware/src/config.h</code>", "Pins, thresholds, Wi-Fi/MQTT settings", "كل الـ pins والـ thresholds"],
    ["<code>firmware/src/sensors.cpp</code>", "DHT22 ×2, soil ADC, light → lux", "قراءة الحساسات"],
    ["<code>firmware/src/actuators.cpp</code>", "Relays (GPIO) + grow light (PWM)", "تشغيل الأجهزة"],
    ["<code>firmware/src/display.cpp</code>", "SSD1306 OLED over I2C", "الشاشة"],
    ["<code>firmware/src/net.cpp</code>", "Wi-Fi, NTP, MQTT with last-will", "الشبكة"],
    ["<code>firmware/src/logic.cpp / .h</code>", "C++ port of the edge brain", "نسخة C++ من عقل الـ edge"],
    ["<code>nodered/build_flows.py</code>", "Generates the Node-RED flows and dashboard", "بيولّد flows الـ Node-RED"],
    ["<code>grafana/dashboards/greenhouse.json</code>", "Grafana dashboard", "الـ dashboard"],
]
body += table(["File", "What it does", "بيعمل إيه"], fm)

# ------------------------------------------------------------------ 3. common
body += "<h1 class='new'>3. Shared code · الكود المشترك</h1>"
body += "<h2>3.1 <code>common/clock.py</code>: simulation time</h2>"
body += code('''def sleep_until_next(self, dt_s: float) -> int:
    self.advance(dt_s)
    if self.speed > 0:
        deadline = self._wall0 + self._sim_elapsed_s / self.speed
        delay = deadline - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    return self.now_ms()''')
body += P("Everything in the project uses <b>simulated time</b> (the message <code>ts</code>), never the PC clock. Each step advances sim time by <code>dt_s</code>, then sleeps "
          "until the <i>absolute</i> wall-clock deadline <code>start + elapsed/speed</code>. Sleeping to a deadline (not \"sleep dt\") stops drift from accumulating. "
          "With <code>speed = 0</code> there is no sleep, so batch experiments run as fast as the CPU allows with identical results.",
          "كل المشروع شغال بـ <b>sim time</b> (الـ <code>ts</code> اللي في الرسالة) مش بساعة الكمبيوتر. كل خطوة بتزوّد الوقت بـ <code>dt_s</code> وبعدين بتنام لحد "
          "<b>deadline مطلق</b> = البداية + الزمن ÷ speed. النوم لـ deadline (مش \"نام dt\") بيمنع الـ drift إنه يتراكم. لو <code>speed = 0</code> مفيش نوم "
          "فالتجارب تجري بأقصى سرعة والنتايج نفسها.")
body += "<h2>3.2 <code>common/mqttio.py</code> and <code>schemas.py</code></h2>"
body += code('''client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
if lwt_topic is not None:
    client.will_set(lwt_topic, json.dumps(lwt_payload or {}), qos=1, retain=True)
client.reconnect_delay_set(min_delay=1, max_delay=10)
...
client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
client.loop_start()''')
body += P("<code>will_set</code> registers the <b>Last Will and Testament</b>: if the connection drops without a clean goodbye, the broker itself publishes "
          "<code>{\"online\": false}</code> (retained) on <code>status</code>, so dashboards know a device died. <code>loop_start()</code> runs the network loop in a background thread; "
          "<code>reconnect_delay_set</code> makes reconnects automatic. <code>publish_json</code> validates the payload against its schema <i>before</i> sending, "
          "so a contract violation fails immediately.",
          "<code>will_set</code> بيسجّل الـ <b>Last Will</b>: لو الاتصال اتقطع من غير سلام، الـ broker نفسه بينشر <code>{\"online\": false}</code> (retained) على "
          "<code>status</code> فالـ dashboards تعرف إن الجهاز وقع. <code>loop_start()</code> بيشغّل الشبكة في thread لوحده، و <code>reconnect_delay_set</code> بيخلي "
          "الاتصال يرجع لوحده. <code>publish_json</code> بتفحص الـ payload ضد الـ schema <i>قبل</i> ما تبعت، فأي مخالفة للـ contract تفشل فورًا.")

# ------------------------------------------------------------------ 4. plant
body += "<h1 class='new'>4. The virtual greenhouse · الصوبة الوهمية (<code>ghdt.plant</code>)</h1>"
body += "<h2>4.1 <code>physics.py</code>: the real equations</h2>"
body += code('''dt_a = ((t_out - t_a) * exchange        # air exchange with outside (fan multiplies it)
        + (t_m - t_a) / p.tau_am         # heat from the thermal mass (soil, walls)
        + p.k_h * eta                    # heater output
        + p.g_s * s                      # sun
        + p.g_g * grow / 100.0)          # grow light
dt_m  = (t_a - t_m) / p.tau_ma + p.g_ms * s
deta  = (heater - eta) / p.tau_h         # heater warm-up lag: eta follows the on/off command slowly
exchange = (1.0 + p.kappa_f * fan) / p.tau_env''')
body += P("State = air temperature <code>T_a</code>, thermal mass <code>T_m</code>, heater output <code>eta</code> (0..1), absolute humidity, soil moisture and sensed soil moisture. "
          "The air temperature changes because of: exchange with outdoors, heat from the thermal mass, the heater, sunlight and the grow lamp. "
          "The <b>fan</b> works by multiplying the exchange term by <code>(1 + kappa_f·fan)</code>. The truth plant is deliberately <b>richer</b> than the twin's model "
          "(two thermal nodes, heater lag, humidity, soil water), so the twin has a realistic model mismatch, like with a real greenhouse.",
          "الحالة = حرارة الهوا <code>T_a</code>، الكتلة الحرارية <code>T_m</code>، خرج الـ heater <code>eta</code> (من 0 لـ 1)، الرطوبة، رطوبة التربة. "
          "حرارة الهوا بتتغير بسبب: تبادل الهوا مع بره، حرارة الكتلة الحرارية، الـ heater، الشمس، والـ grow lamp. الـ <b>fan</b> شغله إنه بيضرب حد التبادل في "
          "<code>(1 + kappa_f·fan)</code>. الـ plant <b>أغنى</b> من model الـ twin عن قصد (عقدتين حراريتين، تأخير heater، رطوبة، مية تربة) علشان الـ twin يتعامل مع "
          "غلط حقيقي في الـ model زي الصوبة الحقيقية.")
body += code('''def rk4_step(x, u, w, p, dt):
    h2 = 0.5 * dt
    k1 = derivatives(x, u, w, p)
    k2 = derivatives(tuple([a + h2 * b for a, b in zip(x, k1)]), u, w, p)
    k3 = derivatives(tuple([a + h2 * b for a, b in zip(x, k2)]), u, w, p)
    k4 = derivatives(tuple([a + dt * b for a, b in zip(x, k3)]), u, w, p)
    c = dt / 6.0
    new = [xi + c * (a + 2.0 * b + 2.0 * cc + d) for xi, a, b, cc, d in zip(x, k1, k2, k3, k4)]
    return _clamp(tuple(new))''')
body += P("<b>RK4</b> (4th-order Runge-Kutta) solves the differential equations numerically: it evaluates the slope four times inside the step "
          "(start, two midpoints, end) and averages them with weights 1, 2, 2, 1. It is far more accurate than simple Euler for the same step. "
          "<code>_clamp</code> keeps the state physical (humidity below saturation, percentages 0..100).",
          "<b>RK4</b> بيحل المعادلات التفاضلية رقميًا: بيحسب الميل 4 مرات جوه الخطوة (أول، نقطتين في النص، آخر) ويعمل متوسط بأوزان 1 و2 و2 و1. أدق بكتير من Euler "
          "لنفس حجم الخطوة. <code>_clamp</code> بيخلي الحالة منطقية (الرطوبة تحت التشبع، النسب بين 0 و100).")
body += "<h2>4.2 <code>plant.py</code>, <code>weather.py</code>, <code>sensors.py</code></h2>"
body += P("<code>Plant.step(dt, act)</code> advances the physics in 1-second RK4 sub-steps with the actuators held. <code>read_sensors()</code> returns what an ESP32 would read; "
          "<code>truth()</code> returns the hidden state for <code>sim/truth</code>. Weather = a daily sine (the predictable part) plus <b>Ornstein-Uhlenbeck</b> noise "
          "(slow random drift, passing clouds) advanced with its exact discrete update, so results do not depend on step size. "
          "Everything is seeded (<code>numpy.random.default_rng</code>), so a run is reproducible.",
          "<code>Plant.step(dt, act)</code> بتقدّم الفيزياء بخطوات RK4 مدتها ثانية والأجهزة ثابتة. <code>read_sensors()</code> بترجع اللي الـ ESP32 هيقراه، و "
          "<code>truth()</code> بترجع الحالة المخفية لـ <code>sim/truth</code>. الطقس = sine يومي (الجزء المتوقع) + noise من نوع <b>Ornstein-Uhlenbeck</b> (انحراف "
          "عشوائي بطيء وسحاب) بتحديث exact، فالنتيجة متتغيرش بحجم الخطوة. كل حاجة بـ seed فالتجربة بتتكرر بنفس النتيجة.")
body += code('''raw = round(p.soil_raw_dry - p.soil_raw_slope * theta_s + self._rng.normal(0.0, p.soil_raw_noise))
raw = int(min(4095, max(0, raw)))                  # 12-bit ADC, 3000 = dry
lux = p.lux_per_wm2 * s + p.lux_grow_full * grow / 100.0
lux *= 1.0 + self._rng.normal(0.0, p.lux_rel_noise)''')
body += P("Sensor models add what real parts have: bias, Gaussian noise, 0.1 resolution on the DHT22, rare failed reads (<code>None</code>), a 12-bit ADC count for the soil probe "
          "(3000 = dry, falling 18 counts per %), and lux from sunlight plus the grow lamp. This lets the Kalman filter and the edge's \"3 failed reads\" safety be exercised.",
          "موديلات الحساسات بتضيف اللي الحساسات الحقيقية فيها: bias و noise و دقة 0.1 للـ DHT22 وقراءات بتفشل أحيانًا (<code>None</code>) وقراءة ADC بـ 12 bit للتربة "
          "(3000 = جاف وبتنزل 18 لكل 1%) وlux من الشمس والـ grow lamp. ده بيخلي الـ Kalman والـ safety بتاعة \"3 قراءات فاشلة\" تتجرّب فعلًا.")

# ------------------------------------------------------------------ 5. edge
body += "<h1 class='new'>5. The edge brain · عقل الـ ESP32 (<code>edge/logic.py</code>)</h1>"
body += P("Design: the edge keeps <b>requested</b> actuators (what the current mode wants) and derives <b>effective</b> actuators by applying safety. "
          "Telemetry and state always report the effective set. All timers use message timestamps.",
          "التصميم: الـ edge بيحتفظ بـ <b>requested</b> (اللي الـ mode عايزه) وبيطلّع منها الـ <b>effective</b> بعد الـ safety. الـ telemetry والـ state دايمًا بيبلّغوا بالـ effective. "
          "كل الـ timers بتستخدم timestamps الرسائل.")
body += "<h2>5.1 Thresholds</h2>"
body += code('''FAN_ON, FAN_OFF = 30.0, 27.0           # fan: on above 30 C, off below 27 C  (hysteresis)
HEATER_ON, HEATER_OFF = 16.0, 19.0     # heater: on below 16 C, off above 19 C
PUMP_ON, PUMP_OFF = 35.0, 60.0         # pump: on below 35 % soil, off above 60 %
GROW_ON_LUX, GROW_OFF_LUX, GROW_DUTY = 5000, 9000, 80
T_CUTOFF, T_FAN_FORCE, T_UNDER = 35.0, 38.0, 12.0
NULL_LIMIT = 3
PUMP_MAX_MS, PUMP_LOCK_MS = 30_000, 60_000
WATCHDOG_MS = 30_000''')
body += P("<b>Hysteresis</b> means two different thresholds for ON and OFF (the fan turns on at 30 °C but off only at 27 °C). Without it the device would chatter on and off around one value.",
          "الـ <b>hysteresis</b> يعني حدّين مختلفين للتشغيل والإيقاف (الـ fan بيشتغل عند 30 ويقفل عند 27 بس). من غيره الجهاز هيفضل يفصل ويوصل حوالين رقم واحد.")
body += "<h2>5.2 <code>on_sample</code>: one 5-second sample</h2>"
body += code('''if r.temp is None:
    self.null_count += 1
else:
    self.null_count = 0
    self.t_last = float(r.temp)

if self.mode == "twin":                                   # watchdog (twin mode only)
    if not self.fallback and now - self.last_twin_ts > WATCHDOG_MS:
        self._set_fallback(True)
        alarms += self._alarm(now, "TWIN_OFFLINE", None, "no twin/predict for 30 s, rule fallback")

if self.mode == "rule" or (self.mode == "twin" and self.fallback):
    self._apply_rules(r.temp, soil, r.lux, now)

self._apply_safety(now)''')
body += P("1) Count consecutive failed temperature reads. 2) In twin mode, if no <code>twin/predict</code> arrived for 30 s, switch to <b>fallback</b> and raise <code>TWIN_OFFLINE</code>. "
          "3) In rule mode (or twin mode in fallback) apply the baseline rules. 4) <b>Always</b> apply safety last, so safety wins over any mode. "
          "Then alarms are checked (rate-limited to once a minute per code) and the telemetry dictionary is built.",
          "1) بيعدّ قراءات الحرارة الفاشلة ورا بعض. 2) في twin mode لو مجاش <code>twin/predict</code> لمدة 30 ثانية بيدخل <b>fallback</b> وبيرفع <code>TWIN_OFFLINE</code>. "
          "3) في rule mode (أو twin في fallback) بيطبق الـ rules الأساسية. 4) الـ safety بتتطبق <b>دايمًا في الآخر</b> علشان تغلب أي mode. "
          "بعدين بيشيّك الإنذارات (مرة في الدقيقة لكل code) وبيبني الـ telemetry.")
body += "<h2>5.3 Rules and safety</h2>"
body += code('''if temp > FAN_ON:  req.fan = 1
elif temp < FAN_OFF: req.fan = 0
if temp < HEATER_ON: req.heater = 1
elif temp > HEATER_OFF: req.heater = 0
...
eff = replace(self.requested)
if self.t_last >= T_CUTOFF:      eff.heater = 0; safety.append("HEATER_CUTOFF")
if self.t_last >= T_FAN_FORCE:   eff.fan = 1;    safety.append("FAN_FORCED")
if self.null_count >= NULL_LIMIT: eff.heater = 0; safety.append("SENSOR_FAIL_SAFE")
if eff.fan and eff.heater:       eff.heater = 0; safety.append("INTERLOCK")''')
body += table(["Safety flag", "Meaning", "معناها"], [
    ["<code>HEATER_CUTOFF</code>", "T ≥ 35 °C forces the heater off", "الحرارة 35 أو أكتر: الـ heater يتقفل غصب"],
    ["<code>FAN_FORCED</code>", "T ≥ 38 °C forces the fan on", "الحرارة 38 أو أكتر: الـ fan يشتغل غصب"],
    ["<code>SENSOR_FAIL_SAFE</code>", "3 failed reads in a row: heater off (we cannot see the temperature)", "3 قراءات فاشلة: الـ heater يقفل لأننا مش شايفين الحرارة"],
    ["<code>INTERLOCK</code>", "fan and heater never ON together; the fan wins", "الـ fan والـ heater مش مع بعض، والـ fan بيكسب"],
    ["<code>PUMP_LOCKOUT</code>", "pump ON for 30 s → forced OFF and locked for 60 s", "الـ pump بعد 30 ثانية يقفل وينقفل 60 ثانية (حماية)"],
])
body += "<h2>5.4 <code>on_command</code>: who is allowed to command?</h2>"
body += code('''if "mode" in cmd:
    self._set_mode(cmd["mode"], now)
if "set" in cmd:
    if cmd["src"] in ("dashboard", "cli"):
        if "mode" not in cmd:
            self._set_mode("manual", now)      # a human command switches to manual
        self._apply_set(cmd["set"])
    elif self.mode != "twin":
        accepted, reason = False, "not in twin mode"
    elif self.fallback:
        accepted, reason = False, "fallback active"
    else:
        self._apply_set(cmd["set"])''')
body += P("Precedence: a <b>human</b> command (dashboard or CLI) is always accepted and puts the edge in <code>manual</code>. A <b>twin</b> command is accepted only if the edge is in "
          "<code>twin</code> mode and not in fallback; otherwise it is rejected with a reason that shows up as <code>last_cmd</code> in the state (and as \"Ack\" on the dashboard). "
          "Safety is applied after every command.",
          "الأولوية: أمر <b>بشري</b> (dashboard أو CLI) دايمًا مقبول وبيحوّل الـ edge لـ <code>manual</code>. أمر الـ <b>twin</b> مقبول بس لو الـ edge في "
          "<code>twin</code> mode ومش في fallback، وإلا بيترفض بسبب بيظهر في <code>last_cmd</code> جوه الـ state (وبيظهر كـ \"Ack\" في الـ dashboard). الـ safety بتتطبق بعد كل أمر.")
body += "<h2>5.5 <code>edge/node.py</code>: the simulation loop</h2>"
body += code('''while not self._stop and (steps is None or i < steps):
    self._handle_inbox()                       # commands, twin heartbeats
    act = self.edge.actuators if self.edge is not None else self.external_act
    self.plant.step(1.0, act)                  # physics, 1 s
    i += 1
    if i % SAMPLE_EVERY_S == 0:                # every 5 s
        self._sample()                         # read sensors, publish telemetry / alarms / sim/truth
    ...
    self.clock.advance(1.0)
    if speed > 0:
        self._handle_inbox(timeout=wall0 + i / speed - time.monotonic())''')
body += P("Each loop is one simulated second: handle incoming MQTT messages, step the plant with the edge's effective actuators, and every 5th second sample and publish. "
          "MQTT callbacks only put messages into a <code>queue</code>; the simulation thread consumes it, so the edge logic never runs in two threads at once. "
          "With <code>--edge external</code> (mode B) the Python edge is replaced: the plant publishes <code>sim/env</code> and takes its actuators from the firmware's <code>state</code>.",
          "كل لفة = ثانية محاكاة: يعالج رسايل MQTT، يقدّم الـ plant بالـ effective actuators بتاعة الـ edge، وكل ثانية خامسة يقرا ويبعت. callbacks الـ MQTT بتحط الرسايل "
          "في <code>queue</code> بس، وthread المحاكاة هو اللي بيستهلكها، فمنطق الـ edge عمره ما يشتغل في thread-ين مرة واحدة. مع <code>--edge external</code> (mode B) "
          "الـ edge بتاع Python بيتشال: الـ plant بينشر <code>sim/env</code> وبياخد الأجهزة من <code>state</code> بتاع الـ firmware.")

# ------------------------------------------------------------------ 6. twin
body += "<h1 class='new'>6. The digital twin · الـ Twin (<code>ghdt.twin</code>)</h1>"
body += "<h2>6.1 <code>model.py</code>: the first-order model</h2>"
body += code('''# dT/dt = a(u_fan)*(T_out - T) + k_h*u_heater + g_l*L + b,    a(u_fan) = (1 + c_f*u_fan)/tau
def step_zoh(t, dt, u_fan, u_heater, t_out, lux, p):
    a = exchange_rate(u_fan, p)
    t_eq = equilibrium(u_fan, u_heater, t_out, lux, p)   # T_eq = T_out + (k_h*u_heater + g_l*L + b)/a
    return t_eq + (t - t_eq) * math.exp(-a * dt)''')
body += P("One thermal node: the temperature moves toward an <b>equilibrium</b> <code>T_eq</code> (where heating balances loss to the outside) with time constant <code>1/a</code>. "
          "With inputs held constant over a step (<b>zero-order hold</b>) this linear equation has an <b>exact</b> solution, so irregular sample spacing needs no special handling. "
          "Parameters: <code>tau</code> envelope time constant, <code>c_f</code> fan multiplier, <code>k_h</code> heater rate, <code>g_l</code> light gain, <code>b</code> unmodelled bias. "
          "They are not guessed: <code>calib/fit.py</code> identifies them from telemetry only.",
          "عقدة حرارية واحدة: الحرارة بتتحرك ناحية <b>نقطة اتزان</b> <code>T_eq</code> (اللي التسخين فيها بيساوي الفقد لبره) بثابت زمني <code>1/a</code>. لما المدخلات ثابتة طول الخطوة "
          "(<b>zero-order hold</b>) المعادلة الخطية ليها حل <b>دقيق</b>، فمفيش مشكلة لو العينات مش منتظمة. الـ parameters: <code>tau</code> ثابت الزمن، <code>c_f</code> معامل الـ fan، "
          "<code>k_h</code> معدل الـ heater، <code>g_l</code> تأثير الإضاءة، <code>b</code> bias مش متموّل. مش متخمّنين: <code>calib/fit.py</code> بيطلّعهم من الـ telemetry بس.")
body += "<h2>6.2 <code>kf.py</code>: the Kalman filter</h2>"
body += code('''def predict(self, dt, inputs):
    self.x = step_zoh(self.x, dt, u_fan, u_heater, t_out, lux, self.p)      # model step
    phi = math.exp(-exchange_rate(u_fan, self.p) * dt)
    self.P = phi * phi * self.P + self.q * dt                              # uncertainty grows
    if dt > GAP_S: self.P = 1.0                                           # long gap: do not trust x

def update(self, z):
    innov = float(z) - self.x
    k = self.P / (self.P + self.r)                                         # Kalman gain
    self.x = self.x + k * innov                                            # move toward the measurement
    self.P = (1.0 - k) * self.P''')
body += P("The sensor is noisy and the model imperfect. The Kalman filter is a <b>weighted average of model and sensor</b>: <code>P</code> is how unsure we are about the estimate, "
          "<code>R</code> how noisy the sensor is, and the gain <code>K = P/(P+R)</code> decides how far to move toward each new measurement. "
          "A failed read (<code>z = None</code>) only predicts. The <b>innovation</b> <code>z − x⁻</code> is the one-step prediction error that feeds <code>rmse_1step</code>.",
          "الحساس فيه noise والـ model مش مثالي. الـ Kalman هو <b>متوسط موزون بين الـ model والحساس</b>: الـ <code>P</code> يعني إحنا مش متأكدين قد إيه من التقدير، "
          "الـ <code>R</code> الحساس noisy قد إيه، والـ gain <code>K = P/(P+R)</code> بيحدد نتحرك ناحية القراءة الجديدة قد إيه. القراءة الفاشلة (<code>z = None</code>) بتعمل predict بس. "
          "الـ <b>innovation</b> = القراءة − التوقع = خطأ التوقع لخطوة واحدة، وده اللي بيدخل في <code>rmse_1step</code>.")
body += "<h2>6.3 <code>forecast.py</code>: 30 minutes ahead</h2>"
body += code('''for k in range(1, h_s // step_s + 1):                      # 30 steps of 60 s
    ts_mid = start_ms + int((k - 0.5) * step_s * 1000)
    lux = max(0.0, est.lux_at(ts_mid) + lux_offset)
    t = step_zoh(t, step_s, u_fan, u_heater, est.t_out_at(ts_mid), lux, p)
    traj.append([int(start_ms + k * step_s * 1000), t])''')
body += P("We do not know the future weather, so we assume: outdoor temperature = last value + the <b>linear trend of the last 15 min</b> (slope clipped to ±2 °C/h); light = mean of the last 5 min. "
          "Then the model is stepped exactly every 60 s: 31 points from now to now + 30 min. <code>forecast_policy</code> lets a controller change the actuators <i>inside</i> the horizon "
          "(holding them for 30 minutes was the main 30-min forecast error and was fixed in T11).",
          "مش عارفين الطقس الجاي، فبنفترض: حرارة بره = آخر قيمة + <b>الاتجاه الخطي لآخر 15 دقيقة</b> (الميل محدود بـ ±2 °C في الساعة)، والإضاءة = متوسط آخر 5 دقايق. "
          "بعدين بنمشّي الـ model بخطوات 60 ثانية: 31 نقطة من دلوقتي لـ 30 دقيقة. الـ <code>forecast_policy</code> بتخلي الـ controller يغيّر الأجهزة <i>جوه</i> الـ horizon "
          "(تثبيت الأجهزة 30 دقيقة كان أكبر سبب للخطأ وإتصلّح في T11).")
body += "<h2>6.4 <code>controller.py</code>: the predictive controller</h2>"
body += code('''fc = c["fan"]
if not cur["fan"] and (f_off > fc["on_f"] or t_est > fc["on_t"]):
    if self._dwell_ok("fan", now_ms, fc["dwell_s"]):
        want["fan"] = 1
        reasons["fan"] = f"T_off(+30m)={f_off:.1f} > {fc['on_f']}" if f_off > fc["on_f"] else f"T={t_est:.1f} > {fc['on_t']}"
elif cur["fan"] and f_off < fc["off_f"] and t_est < fc["off_t"]:
    if self._dwell_ok("fan", now_ms, fc["dwell_s"]):
        want["fan"] = 0''')
body += table(["Actuator", "Rule (from <code>params.json</code>)", "القاعدة"], [
    ["Fan", "ON if F &gt; 29.0 or T &gt; 30.0; OFF if F &lt; 27.0 and T &lt; 28.5; dwell 120 s", "يشتغل لو التوقع 29 أو الحرارة 30 أكتر؛ يقفل لو التوقع تحت 27 والحرارة تحت 28.5؛ dwell 120 ثانية"],
    ["Heater", "ON if F &lt; 17.0 or T &lt; 16.0; OFF if F &gt; 19.5 and T &gt; 18.0; never with the fan", "نفس الفكرة بالعكس، ومش مع الـ fan"],
    ["Pump", "10 s pulse when soil &lt; 35 %, at least 120 s apart; keeps pulsing until soil ≥ 45", "نبضة 10 ثواني لما التربة أقل من 35، بينها 120 ثانية على الأقل"],
    ["Grow", "06:00 to 20:00 and lux &lt; 5000 → 80 %; lux &gt; 9000 or night → 0; dwell 300 s", "إضاءة 80% نهارًا لما النور قليل"],
])
body += P("<b>F</b> = the 30-minute forecast <i>with everything off</i> (\"where will we be if we do nothing?\"). A rule controller reacts only after the temperature is already too high; "
          "this one acts <b>early</b>. <b>Dwell time</b> = minimum time between two changes of the same actuator, so it does not chatter. The <i>reason</i> string is what you see as "
          "\"Last decision\" in Node-RED.",
          "<b>F</b> = توقع الـ 30 دقيقة <i>لو كل الأجهزة مقفولة</i> (\"هنبقى فين لو معملناش حاجة؟\"). الـ rule controller بيتحرك بعد ما الحرارة تعدّي الحد بالفعل؛ ده بيتحرك <b>بدري</b>. "
          "<b>Dwell time</b> = أقل مدة بين تغييرين لنفس الجهاز علشان ميفصلش ويوصل. جملة الـ <i>reason</i> هي اللي بتشوفها \"Last decision\" في Node-RED.")
body += "<h2>6.5 <code>engine.py</code>: <code>on_telemetry</code></h2>"
body += code('''if self.last_ts is not None and ts <= self.last_ts:
    if self.last_ts - ts < RESTART_MS:
        return None, [], []                    # 1. drop duplicates / out-of-order
    self.reset()                               #    clock jumped back > 60 s: the device restarted
...
self.kf.predict(dt, self.prev_inputs); innov = self.kf.update(temp)          # 2. Kalman
traj_off = forecast(t_est, ts, {}, self.est, self.p, ..., lux_offset=-grow_lux)
f_off = traj_off[-1][1]                                                      # 3. forecast, all off
if twin_active and self.pending is None:         # 5. one command at a time
    desired, reasons = self.ctrl.decide(ts, t_est, f_off, soil, lux_natural, hour, self.known_act)
    diff = {k: v for k, v in desired.items() if v != self.known_act.get(k)}
    if diff:
        cmd = {"v": 1, "id": new_id("tw"), "src": "twin", "ts": ts, "set": diff, "decision": decision}''')
body += P("For each telemetry sample the engine: (1) rejects duplicates (and starts again if the clock jumps back more than 60 s, because the device restarted), (2) runs the Kalman filter, (3) forecasts 30 minutes twice (everything off, and the expected course), "
          "(4) scores forecasts issued 30 minutes ago against the measurement that finally arrived (<b>matured-forecast ledger</b> → <code>rmse_h</code>, the honest 30-min score), "
          "(5) in twin mode asks the controller and sends a command <b>only when it differs from the edge's real state and no command is pending</b>, (6) raises "
          "<code>FORECAST_OVERHEAT</code> / <code>FORECAST_FROST</code>. It contains no MQTT, so the same class runs live, in offline experiments and in unit tests.",
          "لكل telemetry الـ engine بيعمل: (1) يرفض المكرر (ولو الساعة رجعت أكتر من 60 ثانية يبدأ من جديد لأن الجهاز عمل restart)، (2) يشغّل Kalman، (3) يتوقع 30 دقيقة مرتين (كله مقفول، والمسار المتوقع)، (4) يقيّم التوقعات اللي اتعملت من 30 دقيقة "
          "قصاد القراءة اللي وصلت أخيرًا (<b>matured-forecast ledger</b> ← <code>rmse_h</code>، وده التقييم الأمين)، (5) في twin mode يسأل الـ controller ويبعت أمر <b>بس لو مختلف "
          "عن حالة الـ edge الفعلية ومفيش أمر معلّق</b>، (6) يرفع <code>FORECAST_OVERHEAT</code> و <code>FORECAST_FROST</code>. مفيش MQTT جواه، فنفس الـ class بيشتغل live وفي التجارب وفي الـ unit tests.")
body += "<h2>6.6 <code>whatif.py</code></h2>"
body += code('''base = forecast(snap.t_est, snap.ts, snap.act, est, snap.params, h_s=h_s, step_s=snap.step_s)
scen = forecast(snap.t_est, snap.ts, scen_act, est, snap.params, h_s=h_s, step_s=snap.step_s)
scen_act = {**snap.act, **{k: int(v) for k, v in (req.get("act") or {}).items()}}''')
body += P("A what-if starts from the twin's current Kalman estimate and runs the model twice: once with the <b>current</b> actuators (<code>baseline</code>) and once with the requested ones "
          "(<code>scenario</code>). The engine's state is only read, never changed: no side effects on the real greenhouse. If the requested device is already on, scenario = baseline and the difference is +0.00.",
          "الـ what-if بيبدأ من تقدير Kalman الحالي ويشغّل الـ model مرتين: مرة بالأجهزة <b>الحالية</b> (<code>baseline</code>) ومرة بالأجهزة المطلوبة (<code>scenario</code>). حالة الـ engine بتتقرا بس "
          "ومبتتغيرش: مفيش تأثير على الصوبة. لو الجهاز المطلوب شغال أصلًا فالـ scenario = baseline والفرق +0.00.")
body += "<h2>6.7 <code>metrics.py</code>, <code>service.py</code></h2>"
body += P("<code>RollingRMSE</code> keeps the last 720 errors (one hour) in a bounded deque; <code>MaturedForecastLedger</code> stores each forecast with its target time and, when a "
          "measurement arrives within ±5 s of it, records (predicted − measured). <code>service.py</code> subscribes to telemetry, state and what-if requests; MQTT callbacks only queue "
          "messages and one worker thread runs the engine. A wall-clock watchdog raises <code>DEVICE_OFFLINE</code> if no telemetry arrives for 30 s, and <code>twin/status</code> "
          "is retained with a last-will \"offline\".",
          "<code>RollingRMSE</code> بتحتفظ بآخر 720 خطأ (ساعة) في deque محدودة؛ <code>MaturedForecastLedger</code> بتخزّن كل توقع مع وقت هدفه ولما قراءة توصل في حدود ±5 ثواني منه بتسجّل (المتوقع − المقاس). "
          "<code>service.py</code> بيعمل subscribe على telemetry و state وطلبات الـ what-if؛ الـ callbacks بتحط في queue وthread واحد بيشغّل الـ engine. watchdog بساعة حقيقية "
          "بيرفع <code>DEVICE_OFFLINE</code> لو مفيش telemetry 30 ثانية، و <code>twin/status</code> retained فيه last-will \"offline\".")

# ------------------------------------------------------------------ 7. calibration etc
body += "<h1 class='new'>7. Calibration, recorder, experiments · المعايرة والتسجيل والتجارب</h1>"
body += P("<b>Calibration</b> (<code>calib/fit.py</code>): the twin learns the greenhouse from telemetry only. Step 1: linear least squares on smoothed dT/dt for a first guess. "
          "Step 2: <b>output-error fit</b>: simulate the model over each training experiment with the measured inputs and minimise (simulated − measured) with "
          "<code>scipy.optimize.least_squares</code> (soft-L1 loss, bounds, 5 random starts). Standard errors come from the Jacobian. Then the Kalman <code>q</code> is chosen on E1 to E4 as the value that makes the one-step errors most likely (innovation likelihood). "
          "<code>calib/experiments.py</code> generates the datasets E1 to E6 (free response, heater steps, fan steps, random excitation, closed loop) and is the only calib module allowed to drive the plant.",
          "<b>المعايرة</b> (<code>calib/fit.py</code>): الـ twin بيتعلّم من الـ telemetry بس. خطوة 1: least squares خطي على dT/dt بعد تنعيمه لتخمين أولي. خطوة 2: <b>output-error fit</b>: "
          "بنشغّل الـ model على كل تجربة بالمدخلات المقاسة ونقلّل (المحاكى − المقاس) بـ <code>scipy.optimize.least_squares</code> (soft-L1 وحدود و5 بدايات عشوائية). "
          "الـ standard errors من الـ Jacobian. بعدين نختار الـ Kalman <code>q</code> على E1 لـ E4: القيمة اللي بتخلي أخطاء الخطوة الواحدة أكثر احتمالًا (innovation likelihood). <code>calib/experiments.py</code> بيولّد الـ datasets من E1 لـ E6 وهو الوحيد المسموح له يشغّل الـ plant.")
body += P("<b>Recorder</b>: subscribes to <code>course/&lt;team&gt;/greenhouse/#</code> and routes each message to an InfluxDB measurement (point time = message <code>ts</code>; null values skipped, never written as 0; "
          "actuators as integers; continuous values always floats so a field never changes type) and to a per-topic CSV. A bad payload is logged and counted, never fatal.",
          "<b>Recorder</b>: بيعمل subscribe على كل الـ topics ويوزّع كل رسالة على measurement في InfluxDB (وقت النقطة = <code>ts</code>؛ الـ null بيتتخطى ومبيتكتبش 0؛ الأجهزة أرقام صحيحة؛ "
          "القيم المستمرة دايمًا float علشان الـ field ميغيّرش نوعه) وعلى CSV لكل topic. الـ payload الغلط بيتسجل ويتعدّ ومبيوقفش البرنامج.")
body += P("<b>Experiments</b>: <code>closed_loop.py</code> wires plant + edge + twin in one process (no MQTT) so 48 simulated hours run in minutes. X1 = no control, X2 = edge rules, X3 = twin, "
          "same weather. KPIs: degree-minutes outside 18 to 30 °C (7857 / 931 / 91), switches, ON-hours, soil below 35 %. W1 to W3 are what-if checks; W3 breaks the fan in the plant so the twin's error grows.",
          "<b>التجارب</b>: <code>closed_loop.py</code> بيوصّل plant + edge + twin في برنامج واحد (من غير MQTT) فـ 48 ساعة محاكاة بتخلص في دقايق. X1 = من غير تحكم، X2 = rules، X3 = twin، بنفس الطقس. "
          "الـ KPIs: degree-minutes برة 18 إلى 30 (7857 / 931 / 91) وعدد التبديلات وساعات التشغيل وتربة أقل من 35%. W1 لـ W3 اختبارات what-if؛ W3 بيعطّل الـ fan في الـ plant فخطأ الـ twin بيزيد.")

# ------------------------------------------------------------------ 8. firmware
body += "<h1 class='new'>8. ESP32 firmware · الـ firmware (C++ / Arduino)</h1>"
body += fig("firmware_flowchart.png", "Figure 3: firmware flowchart · مخطط الـ firmware", "tall")
body += "<h2>8.1 <code>sketch.ino</code>: setup() and loop()</h2>"
body += code('''void setup() {
  Serial.begin(115200);
  actuatorsBegin();
  sensorsBegin();
  displayBegin();
  netBegin(onMessage);
}

void loop() {
  netLoop();
  uint32_t ms = millis();
#if SENSOR_SOURCE == SRC_HW
  if (ms - lastSampleMs >= SAMPLE_MS && netTimeValid()) {
    lastSampleMs = ms;
    process(sensorsReadHw(netNowMs()));
  }
#endif
  if (ms - lastStateCheckMs >= 1000) { ... netPublish("state", state, true); }
  delay(10);
}''')
body += P("<code>setup()</code> runs <b>once</b>: opens the serial port at 115200 baud, then initialises actuators, sensors, display and network. <code>loop()</code> <b>repeats forever</b>. "
          "It never blocks: instead of <code>delay(5000)</code> it compares <code>millis()</code> with the last sample time (<b>non-blocking scheduler</b>), so MQTT keeps being serviced "
          "(<code>netLoop()</code> → <code>mqtt.loop()</code>) and commands are handled instantly. The 10 ms <code>delay</code> only yields CPU. "
          "With <code>SRC_PLANT</code> (mode B) samples are not read from pins but arrive in <code>sim/env</code> messages.",
          "<code>setup()</code> بتشتغل <b>مرة واحدة</b>: بتفتح الـ serial على 115200 baud وبعدين بتجهّز الأجهزة والحساسات والشاشة والشبكة. <code>loop()</code> <b>بتتكرر للأبد</b>. "
          "مبتعملش blocking: بدل <code>delay(5000)</code> بتقارن <code>millis()</code> بوقت آخر قراءة (<b>non-blocking scheduler</b>) فالـ MQTT بيفضل شغال "
          "(<code>netLoop()</code> ← <code>mqtt.loop()</code>) والأوامر بتتنفذ فورًا. الـ <code>delay(10)</code> بس بتريّح الـ CPU. مع <code>SRC_PLANT</code> (mode B) القراءات مش جاية من الـ pins "
          "لكن من رسايل <code>sim/env</code>.")
body += code('''static void process(const Reading& r) {
  JsonDocument tel;
  Alarm alarms[5];
  int n = edge.onSample(r, tel, alarms);       // rules + safety + build telemetry JSON
  actuatorsApply(edge.effective());            // drive the pins
  bool sent = netPublish("telemetry", tel);
  Serial.printf("tel seq=%u T=%.1f soil=%.1f lux=%d act=%d%d%d/%d mode=%s %s\\n", ...);
  ...
  displayShow(r, EdgeLogic::soilPercent(r.soilRaw), edge, netMqttConnected());
}''')
body += P("<code>process()</code> is the whole pipeline for one sample: run the edge brain, <b>apply the effective actuators to the pins</b>, publish telemetry, print one line on the serial monitor "
          "(<code>tel seq=… T=… act=fan/heater/pump/grow</code>), publish alarms and refresh the OLED. <code>Serial.printf</code> is the same idea as <code>Serial.println</code> in the labs, with a format string.",
          "<code>process()</code> هي الـ pipeline كاملة لقراءة واحدة: تشغّل عقل الـ edge، <b>تطبّق الـ effective actuators على الـ pins</b>، تنشر الـ telemetry، تطبع سطر على الـ serial monitor "
          "(<code>tel seq=… T=… act=…</code>)، تنشر الإنذارات وتحدّث الـ OLED. الـ <code>Serial.printf</code> نفس فكرة <code>Serial.println</code> اللي في اللابات لكن بـ format string.")
body += code('''static void onMessage(const char* topic, const uint8_t* payload, unsigned int len) {
  JsonDocument doc;
  if (deserializeJson(doc, payload, len)) { Serial.printf("bad JSON on %s\\n", topic); return; }
  const char* suffix = topic + strlen(TOPIC_PREFIX);
  if (!strcmp(suffix, "cmd")) {
    JsonDocument state;
    edge.onCommand(nowMs(), doc, state);
    actuatorsApply(edge.effective());
    netPublish("state", state, true);          // retained
  } else if (!strcmp(suffix, "twin/predict")) {
    if (doc["ts"].is<int64_t>()) edge.onTwinHeartbeat(doc["ts"].as<int64_t>());
  } else if (!strcmp(suffix, "sim/env")) { ... process(r); }
}''')
body += P("The MQTT callback: parse JSON (bad JSON is ignored), strip the topic prefix, then dispatch: <code>cmd</code> → apply and publish a retained <code>state</code>; "
          "<code>twin/predict</code> → feed the watchdog; <code>sim/env</code> → a sample (mode B).",
          "الـ callback بتاع MQTT: بيحلل الـ JSON (الغلط بيتتجاهل)، بيشيل بادئة الـ topic، وبعدين يوزّع: <code>cmd</code> ← ينفذ وينشر <code>state</code> retained؛ "
          "<code>twin/predict</code> ← يغذّي الـ watchdog؛ <code>sim/env</code> ← قراءة (mode B).")
body += "<h2>8.2 <code>net.cpp</code>: Wi-Fi, NTP, MQTT</h2>"
body += code('''WiFi.mode(WIFI_STA);
WiFi.begin(WIFI_SSID, WIFI_PASS, WIFI_CHANNEL);        // "Wokwi-GUEST", channel 6
mqtt.setServer(MQTT_HOST, MQTT_PORT);                  // broker.hivemq.com : 1883
mqtt.setBufferSize(MQTT_BUFFER_BYTES);                 // 2048 B; the default is 256 B
mqtt.setKeepAlive(30);
...
if (!mqtt.connect(clientId, nullptr, nullptr, willTopic, 1, true, will)) { ... }   // will: qos 1, retained
mqtt.subscribe(netTopic("cmd"), 1);
mqtt.subscribe(netTopic("twin/predict"), 0);''')
body += P("The ESP32 joins Wi-Fi as a station (<code>WIFI_STA</code>), syncs the clock with <b>NTP</b> (needed for the <code>ts</code> in every message), then connects to MQTT with a retained "
          "<b>last will</b> on <code>status</code>. It subscribes to <code>cmd</code> with QoS 1 (commands must not be lost) and to <code>twin/predict</code> with QoS 0. "
          "The buffer is 2048 bytes because a twin forecast can reach about 1300 bytes, and the library drops messages that do not fit.",
          "الـ ESP32 بيدخل الـ Wi-Fi كـ station (<code>WIFI_STA</code>)، بيظبط الساعة بـ <b>NTP</b> (لازم علشان الـ <code>ts</code> في كل رسالة)، وبعدين بيتصل بـ MQTT ومعاه <b>last will</b> retained "
          "على <code>status</code>. بيعمل subscribe على <code>cmd</code> بـ QoS 1 (الأوامر مينفعش تضيع) وعلى <code>twin/predict</code> بـ QoS 0. الـ buffer بقى 2048 byte لأن رسالة التوقع "
          "ممكن توصل 1300 byte، والمكتبة بترمي أي رسالة أكبر من الـ buffer.")
body += "<h2>8.3 Pins, ADC, PWM, I2C: see the Hardware PDF · الـ pins والـ ADC والـ PWM في ملف الـ Hardware</h2>"

# ------------------------------------------------------------------ 9. instructor mapping
body += "<h1 class='new'>9. Link to the instructor's sections · الربط بسكاشن المهندس</h1>"
body += P("The nine sections teach Arduino basics (1 to 6) and MATLAB image processing (7 to 9). Our project uses the Arduino ideas on an <b>ESP32</b>; the MATLAB sections are not part of this project.",
          "السكاشن التسعة بتشرح أساسيات Arduino (1 لـ 6) و MATLAB لمعالجة الصور (7 لـ 9). مشروعنا بيستخدم أفكار الـ Arduino على <b>ESP32</b>؛ سكاشن MATLAB مش جزء من المشروع.")
body += table(["Section", "Topic taught", "Where it appears in our project", "فين في مشروعنا"], [
    ["1", "Arduino, microcontroller vs microprocessor, breadboard, <code>setup()</code>/<code>loop()</code>, <code>pinMode</code>, <code>digitalWrite</code>, <code>digitalRead</code>, <code>analogRead</code>, <code>analogWrite</code>, <code>delay</code>",
     "<code>sketch.ino</code> setup/loop; <code>actuatorsBegin()</code> uses <code>pinMode(PIN_FAN, OUTPUT)</code>; <code>relay()</code> uses <code>digitalWrite</code>; <code>sensorsReadHw</code> uses <code>analogRead</code>; ESP32 is a microcontroller (CPU + memory + I/O on one chip)",
     "نفس الدوال بالظبط: <code>pinMode</code> و <code>digitalWrite</code> للـ relays، و <code>analogRead</code> للتربة والإضاءة"],
    ["2", "Serial communication, Serial Monitor, <code>Serial.begin(9600)</code>, baud rate, LDR",
     "<code>Serial.begin(115200)</code> and <code>Serial.printf(\"tel seq=...\")</code> in <code>sketch.ino</code>; light sensor read in <code>sensors.cpp readLux()</code>",
     "الـ Serial Monitor هو اللي كنت بتبص عليه في Wokwi. الـ LDR بتتحول لـ lux في <code>readLux()</code>"],
    ["3", "Ultrasonic HC-SR04: <code>pulseIn</code>, distance = duration × 0.034 / 2, speed from two readings",
     "Not used (we measure no distance). The speed idea (change ÷ time) is the same as the twin's trend estimate of outdoor temperature in <code>forecast.py</code>",
     "مش مستخدم. بس فكرة (التغيّر ÷ الزمن) هي نفسها اللي الـ twin بيحسب بيها اتجاه حرارة بره"],
    ["4", "PWM, duty cycle, <code>analogWrite</code>, <code>map</code>, <code>constrain</code>",
     "Grow light dimming in <code>actuators.cpp</code>: LEDC PWM at 5 kHz, 8-bit: <code>duty = grow * 255 / 100</code> (same as <code>map(0..100 → 0..255)</code>). <code>min/max</code> clamps in Python = <code>constrain</code>",
     "الـ grow light بتتحكم فيها بـ PWM (duty من 0 لـ 255). الـ ESP32 بيستخدم LEDC بدل <code>analogWrite</code>"],
    ["5", "PIR sensor, buzzer (<code>tone</code>), push button (<code>digitalRead</code>)",
     "Not used. Alarms are MQTT messages and dashboard toasts instead of a buzzer; commands come from the dashboard instead of a button",
     "مش مستخدمين. الإنذار رسالة MQTT بدل buzzer، والأوامر من الـ dashboard بدل button"],
    ["6", "UART, SPI, RFID RC522, Arduino Nano",
     "UART = the USB serial of the ESP32 (<code>Serial</code>). I2C (not SPI) is used for the OLED on GPIO21/22. No RFID (no access control needed)",
     "الـ UART هو الـ Serial. الـ OLED على I2C مش SPI. مفيش RFID"],
    ["7 to 9", "MATLAB: matrices, images, filters, histograms, Fourier",
     "Not part of the project. (Our plots use Python: matplotlib.) Concept link: the Kalman filter is also a filter, but on a time series, not an image",
     "مش في المشروع. الرسومات عندنا بـ Python (matplotlib)"],
])
body += P("<b>Arduino Uno (labs) vs ESP32 (project):</b> the Uno has an 8-bit ATmega328P, 5 V logic, a 10-bit ADC (<code>analogRead</code> 0 to 1023) and no Wi-Fi. "
          "The ESP32 is a 32-bit dual-core chip with built-in Wi-Fi, 3.3 V logic and a 12-bit ADC (0 to 4095). We need Wi-Fi for MQTT, which is why the project uses the ESP32. "
          "The code style (<code>setup</code>, <code>loop</code>, <code>pinMode</code>, <code>digitalWrite</code>, <code>analogRead</code>) is the same.",
          "<b>Arduino Uno (اللابات) مقابل ESP32 (المشروع):</b> الـ Uno فيه ATmega328P بـ 8 bit ومنطق 5 فولت و ADC بـ 10 bit (<code>analogRead</code> من 0 لـ 1023) ومفيش Wi-Fi. "
          "الـ ESP32 شريحة 32 bit بمعالجين وWi-Fi جوّاها ومنطق 3.3 فولت و ADC بـ 12 bit (من 0 لـ 4095). إحنا محتاجين Wi-Fi علشان MQTT، وده سبب اختيار الـ ESP32. "
          "أسلوب الكود واحد (<code>setup</code> و <code>loop</code> و <code>pinMode</code> و <code>digitalWrite</code> و <code>analogRead</code>).")

# ------------------------------------------------------------------ 10. exam practice
body += "<h1 class='new'>10. Exam practice from Models.pdf · تدريب على نماذج الامتحان</h1>"
body += P("The three exam models ask the same kinds of questions. Model answers:",
          "نماذج الامتحان التلاتة بتسأل نفس النوع من الأسئلة. الإجابات النموذجية:")
body += table(["Question", "Answer", "الإجابة"], [
    ["Turn ON an LED on pin 13", "<code>pinMode(13, OUTPUT);</code> once in <code>setup()</code>, then <code>digitalWrite(13, HIGH);</code>", "<code>pinMode(13, OUTPUT)</code> في setup وبعدين <code>digitalWrite(13, HIGH)</code>"],
    ["2-second delay", "<code>delay(2000);</code> (milliseconds)", "<code>delay(2000)</code> (بالـ milliseconds)"],
    ["Send \"Hello, World!\" to the Serial Monitor", "<code>Serial.begin(9600);</code> in setup, then <code>Serial.println(\"Hello, World!\");</code>", "<code>Serial.begin(9600)</code> في setup وبعدين <code>Serial.println(\"Hello, World!\")</code>"],
    ["<code>setup()</code> vs <code>loop()</code>", "<code>setup()</code> runs once at start/reset (pin modes, serial). <code>loop()</code> repeats forever (read, decide, act).", "<code>setup()</code> مرة واحدة عند التشغيل أو الـ reset. <code>loop()</code> بتتكرر للأبد"],
    ["Tools &gt; Port", "Selects the serial (COM) port the board is connected to; the IDE uploads code and opens the Serial Monitor through it.", "بتحدد الـ COM port اللي البورد متوصلة عليه، ومنه بيترفع الكود وبيفتح الـ Serial Monitor"],
    ["Why select the correct board and port?", "The board sets the compiler, pin map and upload method; the port is where the upload goes. A wrong choice gives upload errors or code that behaves wrongly.", "البورد بتحدد الـ compiler والـ pins وطريقة الرفع، والـ port مكان الرفع. اختيار غلط = أخطاء أو سلوك غلط"],
    ["MATLAB <code>imadjust(I,[0.3 0.7],[0 1])</code>", "B (adjusts contrast); A ([0.3 0.7] is the input intensity range to stretch); C (imshowpair 'montage' shows both side by side)", "B ثم A ثم C"],
    ["MATLAB <code>fspecial('average',[3 3])</code> + <code>imfilter</code>", "B (3×3 averaging kernel); B (smooths by averaging); B (original and filtered side by side)", "B ثم B ثم B"],
    ["MATLAB <code>imresize(I, 0.5)</code>", "A (half size in both dimensions); B (resolution halved); A (<code>imshowpair(I, resizedImage, 'montage')</code>)", "A ثم B ثم A"],
])
body += P("Sensor identification questions show a picture. The sensors in the labs: LDR (light → resistance changes, section 2), HC-SR04 (ultrasonic distance, section 3), PIR HC-SR501 (motion from infrared, section 5), "
          "RC522 (RFID reader, section 6), push button, buzzer. The sensors in our project: DHT22 (temperature and humidity), capacitive soil-moisture probe, LDR / BH1750 (light).",
          "أسئلة الـ Sensor Identification بتعرض صورة. حساسات اللابات: LDR (الضوء يغيّر المقاومة، سكشن 2)، HC-SR04 (مسافة بالموجات فوق الصوتية، سكشن 3)، PIR HC-SR501 (حركة من الأشعة تحت الحمراء، سكشن 5)، "
          "RC522 (قارئ RFID، سكشن 6)، push button، buzzer. حساسات مشروعنا: DHT22 (حرارة ورطوبة)، حساس رطوبة تربة capacitive، LDR أو BH1750 (إضاءة).")

if __name__ == "__main__":
    print(build("Code_Explained_EN_AR", body))
