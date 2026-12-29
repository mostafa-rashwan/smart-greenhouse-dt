# guide.py: PDF 1, "what the project is, how to run it, and what every dashboard shows" (Egyptian Arabic).
from common import build, code, cover, fig, table

C = lambda s: f'<code>{s}</code>'  # noqa: E731

body = cover("Smart Greenhouse<br>Digital Twin", "دليل المشروع: الهدف، التشغيل، وشرح كل Dashboard",
             "Catalogue Project 1 · IoT · محاكاة كاملة", rtl=True)

body += """
<h1>1. المشروع ده إيه وهدفه إيه؟</h1>
<p>المشروع عبارة عن <b>Digital Twin</b> لـ greenhouse (صوبة زراعية). الـ Digital Twin هو "نسخة برمجية" من الصوبة بتتعلم منها وبتتوقع
اللي هيحصل فيها. هنا الصوبة نفسها <b>مش حقيقية</b>: كلها محاكاة (simulation) ومفيش حاجة اتشترت.</p>
<p>الفكرة بالبساطة: الـ twin بياخد قراءات الحساسات، ويقدّر الحرارة الحقيقية جوه الصوبة، ويتوقع <b>الحرارة بعد 30 دقيقة</b>، ويقرر
يشغّل الـ fan أو الـ heater <b>قبل</b> ما المشكلة تحصل، بدل ما يستنى لحد ما الحرارة تعدّي الحد.</p>
<h2>اللي المشروع بيعمله</h2>
<ul>
<li>بيحاكي صوبة فيها حرارة ورطوبة وتربة وإضاءة وطقس بره (الـ Python <b>truth plant</b>، مخفية عن الـ twin).</li>
<li>بيحاكي <b>ESP32</b> بياخد القراءات كل 5 ثواني ويبعتها بـ MQTT، وبيشغّل fan / heater / pump / grow light.</li>
<li>الـ <b>twin</b> (Python) فيه: model بسيط للحرارة + <b>Kalman filter</b> + توقع 30 دقيقة + <b>predictive controller</b> + <b>what-if</b>.</li>
<li><b>InfluxDB + Grafana</b> بيخزنوا ويرسموا القراءات، و<b>Node-RED Dashboard</b> بيعرض ويخليك تتحكم.</li>
</ul>
<h2>الأرقام اللي تقولها في المناقشة</h2>
""" + table(["إيه", "النتيجة", "معناها"], [
    ["Live 30-min forecast RMSE (rule mode)", "0.79 °C", "هدفنا أقل من 1.0 °C، وحققناه"],
    ["Live 30-min forecast RMSE (twin mode)", "1.00 °C", "1.003 بالظبط، يعني فوق الهدف بشعرة. السبب إن الـ model بسيط ومش بيتوقع تسخين الـ heater كويس"],
    ["متوسط 10 أيام جديدة (rule / twin)", "0.73 / 1.02 °C", "لو افترضنا إن الحرارة مش هتتغير الخطأ 1.07 / 1.12: الـ twin أحسن بحوالي 32% في rule و9% بس في twin"],
    ["Degree-minutes برة 18 إلى 30 °C (48 ساعة)", "7857 / 931 / 91", "من غير تحكم / rules / twin: الـ twin أحسن بكتير"],
    ["Fan + heater switches", "62 ← 46", "الـ twin بيبدّل أقل من الـ rules، بس بيشغّل الـ heater أكتر (1.18 ← 3.64 ساعة)"],
    ["Latency (محلي)", "25.6 / 27.0 ms", "telemetry ← prediction / command ← state"],
    ["Latency (Wokwi عن طريق HiveMQ)", "2525 ms متوسط", "command ← state، والأقصى 7719 ms"],
]) + """
<div class="note"><b>مهم تقوله بصراحة:</b> الـ RMSE مقاس على صوبة محاكاة، يعني بيثبت جودة الـ model والـ identification، مش مطابقة صوبة حقيقية.</div>

<h1>2. المكونات وإزاي بتتكلم مع بعض</h1>
""" + fig("dataflow.png", "شكل 1: مسار البيانات بين المكونات") + """
<p>كل المكونات بتتكلم عن طريق <b>MQTT</b> (publish / subscribe). كل topic اسمه بالشكل ده:
""" + C("course/&lt;TEAM_ID&gt;/greenhouse/...") + """ و TEAM_ID بتاعك في ملف <code>.env</code> (اختار قيمة خاصة بيك زي <code>gh-x7k2q</code>).</p>
""" + table(["المكوّن", "بيعمل إيه", "تشغّله إزاي"], [
    ["Truth plant (<code>ghdt.plant</code>)", "الصوبة الوهمية: physics + طقس + حساسات فيها noise", "جزء من <code>ghdt-sim</code>"],
    ["Edge / ESP32 (<code>ghdt.edge</code> أو firmware في Wokwi)", "بياخد قراءة كل 5 ثواني، بيطبق الـ rules والـ safety، وبينفذ الأوامر", "<code>ghdt-sim</code> (Python) أو Wokwi (firmware حقيقي)"],
    ["Twin (<code>ghdt-twin</code>)", "estimate + forecast + قرارات + what-if", "<code>make twin</code>"],
    ["Recorder (<code>ghdt-recorder</code>)", "بيسجل كل رسالة MQTT في InfluxDB وفي ملفات CSV", "<code>make recorder</code>"],
    ["Mosquitto", "الـ MQTT broker المحلي (port 1883)", "Docker (<code>make up</code>)"],
    ["InfluxDB", "قاعدة بيانات time-series (port 8086)", "Docker"],
    ["Grafana", "رسومات التاريخ (port 3000)", "Docker"],
    ["Node-RED", "Dashboard للتحكم والعرض (port 1880)", "Docker"],
]) + """

<h1 class="new">3. إزاي تشغّل المشروع</h1>
<h2>قبل ما تبدأ (مرة واحدة)</h2>
<ul>
<li>Docker Desktop شغال (اتأكد بـ <code>docker info</code>).</li>
<li>Git Bash مفتوح جوه فولدر المشروع.</li>
<li>الملف <code>.env</code> موجود وفيه <code>TEAM_ID=gh-x7k2q</code>.</li>
<li>أول مرة بس: <code>make setup</code> (بيعمل venv ويسطّب المكتبات).</li>
</ul>
<h2>تشغيل الـ demo العادي (الأسهل)</h2>
""" + code("""make up      # بيشغّل Mosquitto + InfluxDB + Grafana + Node-RED ويستنى لحد ما يبقوا healthy
make demo    # بيشغّل sim + twin + recorder بسرعة 10x في twin mode (Ctrl-C لإيقافهم)""") + """
<p>استنى حوالي دقيقة علشان Grafana يبقى فيه بيانات، وبعدها افتح:</p>
""" + table(["الصفحة", "الرابط"], [
    ["Node-RED Dashboard", "<code>http://localhost:1880/dashboard</code>"],
    ["Grafana (dashboard اسمه greenhouse-dt، وخلّي الوقت Last 1 hour)", "<code>http://localhost:3000</code>"],
]) + """
<h2>إيقاف المشروع</h2>
<ul>
<li><b>Ctrl-C</b> في نافذة <code>make demo</code> بيوقف sim و twin و recorder.</li>
<li><code>make down</code> بيوقف الـ containers (البيانات بتفضل محفوظة).</li>
</ul>
<h2>أوامر مفيدة</h2>
""" + table(["الأمر", "بيعمل إيه"], [
    ["<code>make help</code>", "بيعرض كل الأوامر"],
    ["<code>make test</code>", "unit + contract tests (من غير شبكة)"],
    ["<code>make release-check</code>", "فحص كامل: lint، tests، services، integration، calibration، experiment، firmware build"],
    ["<code>make twin</code> / <code>make recorder</code> / <code>make sim</code>", "تشغّل كل جزء لوحده (لو عايز تعمل الـ demo بإيدك)"],
    ["<code>make calibrate</code>", "بيعمل fit للـ twin من بيانات الـ telemetry ويكتب <code>params.json</code>"],
    ["<code>make experiments</code>", "بيطلّع جداول ورسومات الـ report (control + what-if + E6)"],
    ["<code>make flows</code>", "بيعيد توليد flows الـ Node-RED"],
]) + """
<h2>أوضاع التشغيل (Run modes)</h2>
""" + table(["Mode", "الصوبة", "الـ Edge", "الأمر"], [
    ["<b>A</b> Python live (الـ demo)", "<code>ghdt.plant</code>", "Python edge", "<code>make demo</code>"],
    ["<b>B</b> Wokwi software-in-the-loop", "<code>ghdt.plant</code> بيبعت <code>sim/env</code>", "firmware حقيقي في Wokwi عبر HiveMQ", "<code>bash scripts/wokwi_sil.sh</code>"],
    ["<b>C</b> Wokwi لوحده", "sliders في Wokwi", "firmware حقيقي", "<code>make fw-pack</code> وتلصق الملفات في wokwi.com"],
    ["<b>D</b> Batch (offline)", "<code>ghdt.plant</code>", "Python edge", "<code>make calibrate</code> / <code>make experiments</code>"],
]) + """
<h2>لو حاجة وقفت</h2>
""" + table(["المشكلة", "الحل"], [
    ["<code>make up</code> بيفشل: Cannot connect to the Docker daemon", "شغّل Docker Desktop واستنى لحد ما يقول running"],
    ["Port مشغول (1883 / 8086 / 3000 / 1880)", "فيه broker أو Grafana تاني شغال: وقفه أو <code>make down</code>"],
    ["Grafana: No data", "اختار Last 1 hour، وتأكد إن <code>make demo</code> شغال، وإن متغير team = gh-x7k2q"],
    ["Node-RED فاضي أو الـ topics غلط", "<code>make flows</code> ثم <code>docker compose restart nodered</code>"],
    ["مفيش predictions", "الـ twin وقع: بص على <code>data/runs/demo-*/twin.log</code> وشغّل <code>make twin</code>"],
    ["TWIN_OFFLINE بيتكرر", "الـ twin واقف أو TEAM_ID مختلف: شغّله بنفس <code>.env</code>"],
    ["Wokwi: Telemetry بتقف بعد كام سطر", "tab الـ Wokwi في الخلفية والـ Chrome بيبطّأها: سيبها في window لوحدها وظاهرة"],
]) + """

<h1 class="new">4. Node-RED Dashboard: كل صفحة وكل Widget</h1>
<p>الرابط: <code>http://localhost:1880/dashboard</code>. فيه 5 صفحات في القايمة الشمال: <b>Live, Control, Twin, What-if, Alarms</b>.</p>

<h2>4.1 صفحة Live (القراءات الحية)</h2>
""" + table(["Widget", "معناه"], [
    ["Data status", "وقت آخر قراءة ومصدرها (محاكاة ولا حساسات حقيقية). لو مفيش قراءات جديدة لمدة 20 ثانية بيقول إن القيم قديمة"],
    ["Gauge: Temperature", "الحرارة جوه الصوبة (من حساس DHT22 الداخلي) بالدرجة المئوية"],
    ["Gauge: Humidity", "الرطوبة النسبية جوه الصوبة %"],
    ["Gauge: Soil", "رطوبة التربة % (محسوبة من قراءة الـ ADC: 3000 = جاف تمامًا، 1200 = مبلول تمامًا)"],
    ["Gauge: Light", "الإضاءة بالـ lux"],
    ["Charts (Temperature, Humidity, Soil moisture, Light)", "تاريخ آخر فترة لكل قراءة"],
    ["Text: Outdoor T", "الحرارة بره الصوبة (من DHT22 الخارجي)"],
    ["Text: Fan / Heater / Pump / Grow light", "حالة كل جهاز <b>الفعلية</b> (بعد الـ safety): on / off، والـ grow light نسبته %"],
    ["Text: Mode", "وضع الـ edge الحالي: <code>manual</code> أو <code>rule</code> أو <code>twin</code> (ولو بيقول fallback يبقى الـ twin اتقطع)"],
    ["Text: Edge", "هل الـ ESP32 online ولا لأ (من topic <code>status</code> و LWT)"],
    ["Text: Twin", "هل الـ twin online ولا لأ (من <code>twin/status</code>)"],
]) + """
<h2>4.2 صفحة Control (التحكم)</h2>
""" + table(["Widget", "بيعمل إيه"], [
    ["Dropdown: Mode", "بيغيّر الوضع: <b>manual</b> (إنت اللي بتتحكم)، <b>rule</b> (الـ edge بيتحكم بالـ hysteresis rules)، <b>twin</b> (الـ twin هو اللي بيقرر)"],
    ["Switch: Fan / Heater / Pump", "بيبعت أمر <code>set</code> للجهاز. أول ما تدوس بيتحول الوضع تلقائي لـ <b>manual</b>"],
    ["Slider: Grow light %", "بيحدد نسبة الـ PWM للإضاءة (0 إلى 100)"],
    ["Text: Ack", "رد الـ edge على آخر أمر: accepted أو rejected ومعاه السبب"],
]) + """
<div class="note">الـ edge فيه <b>safety</b> بتحمي النظام حتى لو أنت أو الـ twin بعتّوا أمر غلط: مثلًا الـ heater والـ fan مش ممكن يشتغلوا مع بعض (INTERLOCK)،
والـ heater بيتقطع لو الحرارة 35 °C أو أكتر، والـ pump بيشتغل 30 ثانية بالكتير وبعدها ينقفل 60 ثانية.</div>

<h2>4.3 صفحة Twin (عقل النظام)</h2>
""" + table(["Widget", "معناه"], [
    ["Chart: Temperature measured vs twin", "الحرارة المقاسة (نقط) جنب تقدير الـ twin بعد الـ Kalman filter (خط): كل ما قربوا من بعض يبقى الـ twin دقيق"],
    ["Chart: Forecast for the next 30 min", "منحنى التوقع للـ 30 دقيقة الجاية"],
    ["Text: T +30 min", "الحرارة المتوقعة بعد 30 دقيقة مع قرارات الـ controller الشغال (في manual: الأجهزة زي ما هي)"],
    ["Text: T +30 min, all off", "الحرارة المتوقعة بعد 30 دقيقة لو <b>كل الأجهزة اتقفلت</b>. ده المتغير اللي الـ controller بيقرر على أساسه"],
    ["Text: RMSE 1-step", "متوسط خطأ التوقع لخطوة واحدة (5 ثواني): كل ما قل يبقى أحسن"],
    ["Text: RMSE 30-min", "خطأ التوقع الحقيقي بعد 30 دقيقة (بيتحسب لما التوقع القديم يوصل لوقته). الهدف أقل من 1.0 °C"],
    ["Text: Last decision", "آخر قرار للـ twin وسببه، مثلًا <code>fan: T_off(+30m)=32.0 &gt; 29.0</code> يعني \"لو مفيش حاجة اتعملت الحرارة هتبقى 32 والحد 29 فشغّلت الـ fan\""],
]) + """
<h2>4.4 صفحة What-if (جرّب قبل ما تنفّذ)</h2>
<p>بتسأل الـ twin: "لو شغّلت الجهاز ده، الحرارة هتعمل إيه في الفترة الجاية؟" من غير ما تلمس الصوبة.</p>
""" + table(["Widget", "معناه"], [
    ["Switch: Fan / Heater, Slider: Grow light", "الأجهزة اللي عايز تجرّبها"],
    ["Dropdown: Horizon", "المدة: 15 أو 30 أو 60 دقيقة"],
    ["Button: Run what-if", "بيبعت الطلب على <code>twin/whatif/req</code> والرد بيرجع على <code>twin/whatif/res</code>"],
    ["Chart: Scenario vs baseline", "الخط الأول: لو شغلت الأجهزة دي. الخط التاني (baseline): لو سبت الأجهزة زي ما هي دلوقتي"],
    ["Text: Result", "مثال: <code>after 30 min: 34.43 °C vs 28.17 °C baseline (+6.26 °C)</code>"],
]) + """
<div class="note">لو الجهاز اللي بتجرّبه <b>شغال أصلًا</b> الفرق هيطلع <code>+0.00</code>، لأن الـ baseline هو الوضع الحالي. جرّب جهاز مختلف علشان تشوف فرق حقيقي.</div>

<h2>4.5 صفحة Alarms (الإنذارات)</h2>
<p>جدول بآخر الإنذارات، وكمان إنذار الـ critical بيظهر toast فوق الشاشة.</p>
""" + table(["Alarm code", "من مين", "Severity", "معناه"], [
    ["<code>OVERHEAT</code>", "edge", "crit", "الحرارة 35 °C أو أكتر، والـ heater اتقطع"],
    ["<code>UNDERTEMP</code>", "edge", "warn", "الحرارة 12 °C أو أقل"],
    ["<code>SOIL_DRY</code>", "edge", "warn", "رطوبة التربة أقل من 20%"],
    ["<code>SENSOR_FAIL</code>", "edge", "crit", "3 قراءات حرارة فاشلة ورا بعض، والـ heater اتقفل للأمان"],
    ["<code>TWIN_OFFLINE</code>", "edge", "warn", "الـ edge في twin mode ومجاش twin/predict لمدة 30 ثانية، فرجع للـ rules (fallback)"],
    ["<code>FORECAST_OVERHEAT</code>", "twin", "warn", "توقع 30 دقيقة أعلى من الحد"],
    ["<code>FORECAST_FROST</code>", "twin", "warn", "توقع 30 دقيقة أقل من الحد"],
    ["<code>DEVICE_OFFLINE</code>", "twin", "warn", "مفيش telemetry وصلت للـ twin لمدة 30 ثانية"],
]) + """

<h1 class="new">5. Grafana: كل Panel</h1>
<p>الرابط: <code>http://localhost:3000</code> ← Dashboards ← Greenhouse ← <b>Greenhouse Digital Twin (simulated data)</b> (uid: <code>greenhouse-dt</code>).
خلّي الوقت <b>Last 1 hour</b> والـ refresh 5s، ومتغير <b>team</b> = الـ TEAM_ID بتاعك.</p>
""" + fig("grafana_dashboard.png", "شكل 2: الـ dashboard من Grafana وإحنا شغالين") + table(["Panel", "معناه"], [
    ["Temperature: measured vs twin", "الأزرق: تقدير الـ twin (Kalman). الرمادي: قراءات DHT22 الخام. قريبين جدًا = الـ twin كويس"],
    ["RMSE now (1-step)", "خطأ التوقع لخطوة واحدة. الأخضر معناه كويس (مثلًا 0.17 °C)"],
    ["RMSE over time", "تطوّر الخطأ مع الوقت. الهدف للـ 30-min أقل من 1.0 °C"],
    ["Humidity", "الرطوبة جوه (hum) وبره (h_out)"],
    ["Soil moisture", "رطوبة التربة %"],
    ["Light", "الإضاءة lux (بتطلع مع الشمس وبتتأثر بالـ grow light)"],
    ["Outdoor temperature", "حرارة الجو بره"],
    ["Actuators", "state-timeline: إمتى كان كل جهاز شغال (fan, heater, pump, grow)"],
    ["Mode / fallback", "state-timeline: الوضع (manual / rule / twin) وهل كان في fallback"],
    ["Alarms (latest 50)", "جدول آخر 50 إنذار"],
    ["30-min forecast: expected vs everything off", "المنحنيين: التوقع مع الـ controller الشغال، والتوقع لو كله اتقفل"],
]) + """

<h1 class="new">6. جرّب بنفسك (سيناريو كامل 10 دقايق)</h1>
<ol>
<li><b>Live:</b> افتح الصفحة وشوف العدادات بتتحرك كل نص ثانية (الـ demo بسرعة 10x).</li>
<li><b>Control:</b> شغّل Fan. هتلاقي Ack = accepted، وفي Live الـ Fan = on والـ Mode = manual.</li>
<li><b>Control:</b> غيّر Mode لـ <b>twin</b>. افتح <b>Twin</b>: هتلاقي Last decision فيه سبب القرار.</li>
<li><b>What-if:</b> قفل Fan وشغّل Heater، اختار 30 min، دوس Run. هيطلع فرق موجب كبير.</li>
<li><b>Grafana:</b> شوف measured vs twin و RMSE.</li>
<li><b>وقف الـ twin</b> (Ctrl-C لـ <code>ghdt-twin</code> أو اقفله من Task Manager). بعد 30 ثانية (sim time) هيظهر <code>TWIN_OFFLINE</code> في Alarms والـ Mode يبقى fallback. شغّله تاني بـ <code>make twin</code> وهيرجع طبيعي.</li>
</ol>
<h2>إزاي الـ twin بيشتغل (ملخص تقوله شفهي)</h2>
<ol>
<li>بيجيله telemetry كل 5 ثواني.</li>
<li><b>Kalman filter</b> بيدمج الـ model مع قراءة الحساس (فيه noise) ويطلّع تقدير أنضف للحرارة.</li>
<li>بيتوقع الـ 30 دقيقة الجاية باستخدام الـ model (معادلة من الدرجة الأولى فيها exchange مع الجو + heater + إضاءة).</li>
<li>الـ <b>controller</b> بيبص على التوقع "لو معملناش حاجة" ويقرر fan / heater / pump / grow بـ hysteresis و dwell time علشان ميبقاش بيفصل ويوصل كتير.</li>
<li>الأمر بيروح للـ edge، والـ edge بيطبق الـ safety قبل ما ينفذ.</li>
</ol>
"""

if __name__ == "__main__":
    print(build("Project_Guide_AR", body, rtl_body=True))
