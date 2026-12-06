# hardware.py: PDF 3, hardware, wiring and the hardware-related code: English first, Egyptian Arabic under it.
from common import build, code, cover, fig, pair, table

P = pair
body = cover("Smart Greenhouse<br>Hardware &amp; Wiring Explained", "Every part, every wire, and why · English with Arabic under it",
             "ESP32 · sensors · relays · power · hardware code")

# ------------------------------------------------------------------ 1. overview
body += "<h1>1. What the hardware is · الهاردوير ده إيه</h1>"
body += P("The edge node is an <b>ESP32 DevKit V1</b> that reads two DHT22 sensors (inside and outside air), a soil-moisture probe and a light sensor, shows its state on an OLED, "
          "and switches four loads: a <b>fan</b>, a <b>heater</b> and a <b>pump</b> through relays, and a <b>grow light</b> through a MOSFET with PWM dimming. "
          "<b>Nothing was purchased.</b> The circuit runs in the Wokwi simulator with the same firmware a real board would run; the numbers (BOM, power budget) describe what a physical build would need.",
          "الـ edge node عبارة عن <b>ESP32 DevKit V1</b> بيقرا حساسين DHT22 (هوا جوه وبره) وحساس رطوبة تربة وحساس إضاءة، وبيعرض حالته على OLED، وبيشغّل 4 أحمال: "
          "<b>fan</b> و <b>heater</b> و <b>pump</b> عن طريق relays، و<b>grow light</b> عن طريق MOSFET بـ PWM. <b>مفيش حاجة اتشترت.</b> الدايرة بتشتغل في محاكي Wokwi "
          "بنفس الـ firmware اللي بورد حقيقية هتشغله؛ والأرقام (BOM وقدرة التغذية) بتوصف اللي البناء الحقيقي هيحتاجه.")
body += fig("schematic.png", "Figure 1: reference schematic (nets joined by name labels) · المخطط التوصيلي")
body += fig("wokwi_circuit.png", "Figure 2: the same circuit running in Wokwi · نفس الدايرة شغالة في Wokwi")
body += P("Reading the Wokwi picture: the ESP32 is in the middle; two DHT22 on top; the OLED at the top right; three red relay modules on the right, each driving a LED (FAN blue, PUMP cyan, HEATER red); "
          "the GROW LED (white) with a resistor at the bottom; the potentiometer (soil probe stand-in) at the bottom left and the photoresistor module (light) under it.",
          "إزاي تقرا صورة Wokwi: الـ ESP32 في النص؛ الـ DHT22 الاتنين فوق؛ الـ OLED فوق على اليمين؛ تلات relay modules حمرا على اليمين، كل واحد بيشغّل LED (FAN أزرق و PUMP سماوي و HEATER أحمر)؛ "
          "الـ GROW LED (أبيض) ومعاه resistor تحت؛ والـ potentiometer (بديل حساس التربة) تحت شمال وتحته module الـ photoresistor (الإضاءة).")

# ------------------------------------------------------------------ 2. components
body += "<h1 class='new'>2. Every part and why it is there · كل قطعة وليه موجودة</h1>"
body += table(["Part", "Why it is here", "ليه موجودة"], [
    ["<b>ESP32 DevKit V1</b> (38 pins)", "The brain. 32-bit dual-core, built-in Wi-Fi (needed for MQTT), 3.3 V logic, 12-bit ADC, PWM (LEDC), I2C. An Arduino Uno has no Wi-Fi.",
     "العقل. معالجين 32 bit، Wi-Fi جواه (لازم لـ MQTT)، منطق 3.3 فولت، ADC بـ 12 bit، PWM و I2C. الـ Arduino Uno مفيهوش Wi-Fi."],
    ["<b>DHT22 × 2</b> (GPIO4 inside, GPIO13 outside)", "Temperature ±0.5 °C and humidity ±2 to 5 % over one wire. We need <b>two</b>: the model's input is the outdoor temperature <code>T_out</code> (the heat flows between inside and outside).",
     "حرارة ورطوبة بسلك واحد. محتاجين <b>اتنين</b> لأن مدخل الـ model هو حرارة بره <code>T_out</code> (الحرارة بتتبادل بين جوه وبره)."],
    ["<b>Capacitive soil probe v1.2</b> (GPIO34)", "Analog output proportional to soil water. <b>Capacitive</b> (not the two-prong resistive type) because resistive probes corrode within weeks. Calibrated: raw 3000 = dry, 1200 = wet.",
     "خرج analog على حسب مية التربة. <b>Capacitive</b> مش النوع اللي بسنتين معدن لأن النوع ده بيصدّي في أسابيع. المعايرة: 3000 = جاف و 1200 = مبلول."],
    ["<b>Light: LDR module (Wokwi) / BH1750 (real build)</b> (GPIO35)", "Light level for the grow-light rule and the model's solar gain term. In Wokwi it is a photoresistor read with <code>analogRead</code>, converted to lux; a BH1750 on I2C would give lux directly.",
     "مستوى الإضاءة لقاعدة الـ grow light ولحد الشمس في الـ model. في Wokwi هو photoresistor بنقراه بـ <code>analogRead</code> ونحوّله لـ lux؛ في البناء الحقيقي BH1750 على I2C يدي lux مباشرة."],
    ["<b>SSD1306 OLED 128×64</b> (I2C, GPIO21/22, address 0x3C)", "Local display of T, humidity, soil, lux, actuators, mode and MQTT status. Two wires only (I2C).", "شاشة بتعرض الحالة محليًا. سلكين بس (I2C)."],
    ["<b>3 × relay module 5 V</b> (GPIO26 fan, GPIO27 pump, GPIO25 heater)", "A GPIO gives 3.3 V and a few mA; the loads need 12 V and amps. The relay is an electrically isolated switch: the 5 V coil is driven by the module's transistor, the contacts switch the 12 V load.",
     "الـ GPIO بيدي 3.3 فولت وكام mA، والأحمال محتاجة 12 فولت وأمبيرات. الـ relay مفتاح معزول كهربيًا: الملف 5 فولت بيتحرك بترانزستور الـ module، والـ contacts بتفصل وتوصل الحمل."],
    ["<b>IRLZ44N MOSFET</b> (GPIO32 PWM) + 220 Ω gate resistor + 100 kΩ pull-down", "A relay cannot dim. A <b>logic-level</b> N-MOSFET switches the 12 V grow strip fast enough for PWM. 220 Ω limits gate ringing; 100 kΩ keeps the gate low so the lamp stays off while the ESP32 boots.",
     "الـ relay مينفعش يعمل dimming. الـ MOSFET من نوع <b>logic-level</b> بيفصل ويوصل شريط الإضاءة بسرعة تكفي PWM. الـ 220 Ω بتقلل الـ ringing على الـ gate، والـ 100 kΩ pull-down بتخلي الـ gate low فاللمبة تفضل مطفية وقت الـ boot."],
    ["<b>Fan, heater, pump, grow strip</b> (12 V)", "The actuators the control acts on: fan = ventilation, heater = heating, pump = irrigation, grow = light.", "الأجهزة اللي التحكم بيشتغل عليها: تهوية وتسخين وري وإضاءة."],
    ["<b>12 V / 5 A adapter + LM2596 buck 12→5 V + 1N4007 diodes + fuse</b>", "One 12 V source for loads; the buck makes 5 V for the ESP32 VIN and relay coils; flyback diodes across motors absorb the voltage spike when a motor is switched off; the fuse protects the wiring.",
     "مصدر 12 فولت للأحمال؛ الـ buck بيطلّع 5 فولت للـ ESP32 وملفات الـ relays؛ الـ flyback diodes على الموتورات بتمتص نبضة الجهد لما الموتور يتفصل؛ والـ fuse بيحمي الأسلاك."],
])
body += "<h2>2.1 Parts from the labs that are NOT here, and why · قطع من اللابات مش موجودة وليه</h2>"
body += table(["Lab part", "Why not in the greenhouse", "ليه مش موجودة"], [
    ["Arduino Uno / Nano (sections 1, 6)", "No Wi-Fi, so no MQTT; 5 V logic; 10-bit ADC. The ESP32 replaces it with the same programming style.", "مفيش Wi-Fi يعني مفيش MQTT. الـ ESP32 بيحل محله بنفس أسلوب البرمجة."],
    ["HC-SR04 ultrasonic (section 3)", "We do not measure distance. (It could measure the water-tank level in an extension.)", "مش بنقيس مسافة. (ممكن يقيس مستوى خزان المية في توسعة.)"],
    ["PIR HC-SR501 (section 5)", "No need to detect people or animals; the control depends on climate, not motion.", "مش محتاجين نكتشف حركة؛ التحكم معتمد على المناخ."],
    ["Buzzer (section 5)", "Alarms are published over MQTT and shown on the dashboard (and the OLED); a buzzer inside a greenhouse nobody stands in is useless.", "الإنذارات بتتنشر MQTT وبتظهر في الـ dashboard والـ OLED؛ buzzer مالوش لازمة في صوبة مفيش حد واقف فيها."],
    ["Push button (section 5)", "Manual control comes from the dashboard (<code>manual</code> mode), which also works remotely.", "التحكم اليدوي من الـ dashboard (<code>manual</code> mode) وبيشتغل عن بُعد."],
    ["RFID RC522 + SPI (section 6)", "No access control or tag identification. The only bus used is I2C (OLED).", "مفيش access control. الـ bus الوحيد I2C للـ OLED."],
])

# ------------------------------------------------------------------ 3. pin map
body += "<h1 class='new'>3. Pin map and why these pins · الـ pins وليه الاختيار ده</h1>"
body += table(["config.h", "GPIO", "Signal", "Connects to", "Notes · ملاحظات"], [
    ["<code>PIN_DHT_IN</code>", "4", "Inside T / RH", "DHT22 #1 DATA", "10 kΩ pull-up to 3V3; single-wire protocol"],
    ["<code>PIN_DHT_OUT</code>", "13", "Outside T / RH", "DHT22 #2 DATA", "10 kΩ pull-up to 3V3"],
    ["<code>PIN_SOIL</code>", "34", "Soil (analog)", "Probe AOUT / potentiometer", "ADC1, input-only; raw 3000 dry, 1200 wet"],
    ["<code>PIN_LIGHT</code>", "35", "Light (analog)", "LDR divider", "ADC1, input-only"],
    ["<code>PIN_FAN</code>", "26", "Fan relay", "Relay IN (ch 1)", "active HIGH"],
    ["<code>PIN_PUMP</code>", "27", "Pump relay", "Relay IN (ch 2)", "active HIGH; max 30 s ON, 60 s lock-out"],
    ["<code>PIN_HEATER</code>", "25", "Heater relay", "Relay IN (ch 3)", "active HIGH; cut-off at 35 °C"],
    ["<code>PIN_GROW</code>", "32", "Grow light PWM", "IRLZ44N gate via 220 Ω", "LEDC PWM 5 kHz, 8-bit"],
    ["<code>PIN_SDA</code> / <code>PIN_SCL</code>", "21 / 22", "I2C", "SSD1306 OLED", "address 0x3C; default ESP32 I2C pins"],
    ["power", "3V3 / VIN / GND", "supplies", "sensors on 3.3 V; relay VCC on 5 V (VIN); one common GND", "star ground"],
])
body += P("<b>Why these GPIOs?</b> (1) The analog inputs are on <b>ADC1</b> (GPIO34/35) because <b>ADC2 cannot be used while Wi-Fi is on</b>. GPIO34 to 39 are input-only, which is fine for sensors. "
          "(2) We avoided the <b>strapping pins</b> (GPIO0, 2, 12, 15) that change boot behaviour if a wire pulls them at reset. (3) GPIO21/22 are the default I2C pins. "
          "(4) 25/26/27/32 are normal outputs. The single source of truth is <code>config.h</code>; <code>firmware/tools/check_diagram.py</code> fails if the Wokwi <code>diagram.json</code> disagrees with it.",
          "<b>ليه الـ GPIOs دي؟</b> (1) المداخل الـ analog على <b>ADC1</b> (GPIO34/35) لأن <b>ADC2 مبيشتغلش والـ Wi-Fi شغال</b>. الـ GPIO من 34 لـ 39 input بس وده مناسب للحساسات. "
          "(2) تجنبنا الـ <b>strapping pins</b> (GPIO0 و2 و12 و15) لأنها بتغيّر سلوك الـ boot لو سلك سحبها وقت الـ reset. (3) GPIO21/22 هي الـ I2C الافتراضية. "
          "(4) الـ 25/26/27/32 مخارج عادية. مصدر الحقيقة الوحيد هو <code>config.h</code>، وأداة <code>check_diagram.py</code> بتفشل لو <code>diagram.json</code> بتاع Wokwi مختلف عنه.")

# ------------------------------------------------------------------ 4. power
body += "<h1 class='new'>4. Power and cost · القدرة والتكلفة</h1>"
body += table(["Rail", "Main loads", "Current", "Power"], [
    ["5 V", "ESP32 Wi-Fi peak 240 mA, 3 relay coils 225 mA, sensors and OLED", "493 mA", "2.47 W"],
    ["12 V (worst case, everything ON)", "heater 1.75 A (21 W lamp), grow strip 1.2 A, pump 0.5 A, fan 0.18 A, buck input 0.24 A", "3.87 A", "46.5 W"],
])
body += P("Choose a <b>12 V / 5 A (60 W)</b> adapter (25 % headroom), a 5 V buck converter rated <b>2 A or more</b>, a 5 A slow-blow fuse on the 12 V input, and flyback diodes across the fan and pump. "
          "The edge logic never runs the fan and heater together (interlock), so the real peak is about 3.69 A. Values are datasheet typicals; nothing was measured because nothing was built. "
          "Approximate cost of a physical build: <b>2135 EGP</b> (minimum for real data: ESP32 + one DHT22 + wires, about 500 EGP).",
          "اختار adapter <b>12 فولت / 5 أمبير (60 واط)</b> (هامش 25%)، و buck converter 5 فولت <b>2 أمبير أو أكتر</b>، و fuse 5 أمبير slow-blow على مدخل الـ 12 فولت، وflyback diodes على الـ fan والـ pump. "
          "منطق الـ edge مبيشغّلش الـ fan والـ heater مع بعض (interlock) فالذروة الحقيقية حوالي 3.69 أمبير. القيم من الـ datasheets؛ مفيش حاجة اتقاست لأن مفيش حاجة اتبنت. "
          "تكلفة البناء الحقيقي التقريبية: <b>2135 جنيه</b> (الحد الأدنى لبيانات حقيقية: ESP32 + DHT22 واحد + أسلاك حوالي 500 جنيه).")
body += table(["Item", "Qty", "EGP"], [
    ["ESP32 DevKit V1", "1", "300"], ["DHT22", "2", "340"], ["Capacitive soil sensor", "1", "60"], ["BH1750", "1", "90"], ["SSD1306 OLED", "1", "150"],
    ["Relay module 5 V", "3", "120"], ["IRLZ44N MOSFET", "1", "25"], ["Fan 12 V", "1", "100"], ["Heater 12 V 21 W", "1", "80"], ["Pump 12 V", "1", "150"],
    ["LED grow strip 12 V", "1", "80"], ["Adapter 12 V / 5 A", "1", "200"], ["LM2596 buck", "1", "60"], ["Diodes, resistors, LDR", "1", "30"],
    ["Breadboard and wires", "1", "100"], ["Enclosure / frame", "1", "250"], ["<b>Total</b>", "", "<b>2135</b>"],
])

# ------------------------------------------------------------------ 5. code
body += "<h1 class='new'>5. Hardware code · الكود اللي بيكلّم الهاردوير</h1>"
body += "<h2>5.1 <code>config.h</code></h2>"
body += code('''#define PIN_DHT_IN 4
#define PIN_DHT_OUT 13
#define PIN_SOIL 34
#define PIN_LIGHT 35
#define PIN_FAN 26
#define PIN_PUMP 27
#define PIN_HEATER 25
#define PIN_GROW 32
#define PIN_SDA 21
#define PIN_SCL 22
#define RELAY_ACTIVE_LOW 0
#define SOIL_RAW_DRY 3000
#define SOIL_RAW_WET 1200''')
body += P("<code>#define</code> gives a name to a number, exactly like <code>#define TRIG_PIN 9</code> in the ultrasonic lab. Every pin and threshold is in this one file, so a pin change is a one-line edit. "
          "<code>RELAY_ACTIVE_LOW</code> is 0 because our relay modules turn ON with a HIGH signal; many cheap modules are active-low, so flipping this flag adapts the code.",
          "<code>#define</code> بتدي اسم لرقم، زي <code>#define TRIG_PIN 9</code> في لاب الـ ultrasonic بالظبط. كل الـ pins والـ thresholds في ملف واحد فتغيير pin سطر واحد. "
          "الـ <code>RELAY_ACTIVE_LOW</code> قيمته 0 لأن الـ relay عندنا بيشتغل مع إشارة HIGH؛ كتير من الـ modules الرخيصة active-low فبقلب الـ flag الكود يتأقلم.")
body += "<h2>5.2 <code>actuators.cpp</code>: relays and PWM</h2>"
body += code('''static void relay(int pin, uint8_t on) {
  digitalWrite(pin, (on ? HIGH : LOW) ^ (RELAY_ACTIVE_LOW ? HIGH : LOW));
}

void actuatorsBegin() {
  pinMode(PIN_FAN, OUTPUT);
  pinMode(PIN_HEATER, OUTPUT);
  pinMode(PIN_PUMP, OUTPUT);
  ledcAttach(PIN_GROW, GROW_FREQ, GROW_BITS);      // 5000 Hz, 8 bits
  actuatorsApply(Act());                           // everything OFF at boot
}

void actuatorsApply(const Act& a) {
  relay(PIN_FAN, a.fan);
  relay(PIN_HEATER, a.heater);
  relay(PIN_PUMP, a.pump);
  uint32_t duty = (uint32_t)a.grow * 255u / 100u;  // 0..100 % -> 0..255
  ledcWrite(PIN_GROW, duty);
}''')
body += P("<b>Relays:</b> <code>pinMode(pin, OUTPUT)</code> makes the pin a driver; <code>digitalWrite</code> sets HIGH or LOW. The XOR (<code>^</code>) with <code>RELAY_ACTIVE_LOW</code> flips the level for active-low modules. "
          "<b>Grow light:</b> the Arduino Uno's <code>analogWrite</code> (section 4) does not exist on the ESP32; it uses the <b>LEDC</b> peripheral instead: <code>ledcAttach(pin, frequency, bits)</code> "
          "then <code>ledcWrite(pin, duty)</code>. 8 bits means duty 0..255, so 80 % becomes 204. At 5 kHz the lamp does not flicker. "
          "<code>actuatorsApply(Act())</code> at boot turns everything off, so the heater can never start by accident. The code supports both Arduino-ESP32 2.x and 3.x APIs with <code>#if</code>.",
          "<b>الـ relays:</b> <code>pinMode(pin, OUTPUT)</code> بتخلي الـ pin مخرج؛ <code>digitalWrite</code> بتحط HIGH أو LOW. الـ XOR (<code>^</code>) مع <code>RELAY_ACTIVE_LOW</code> بيقلب المستوى للـ modules الـ active-low. "
          "<b>الـ grow light:</b> دالة <code>analogWrite</code> بتاعة الـ Uno (سكشن 4) مش موجودة في ESP32؛ بيستخدم <b>LEDC</b> بدلها: <code>ledcAttach(pin, frequency, bits)</code> وبعدين <code>ledcWrite(pin, duty)</code>. "
          "8 bits معناها duty من 0 لـ 255 فالـ 80% بتبقى 204. عند 5 kHz اللمبة مبتومضش. <code>actuatorsApply(Act())</code> وقت الـ boot بتقفل كل حاجة فالـ heater مستحيل يشتغل بالغلط. "
          "الكود بيدعم Arduino-ESP32 نسخة 2 و3 بـ <code>#if</code>.")
body += "<h2>5.3 <code>sensors.cpp</code>: reading the world</h2>"
body += code('''static DHT dhtIn(PIN_DHT_IN, DHT22);
static DHT dhtOut(PIN_DHT_OUT, DHT22);

void sensorsBegin() {
  dhtIn.begin();  dhtOut.begin();
  analogReadResolution(12);              // 0..4095
  analogSetAttenuation(ADC_11db);        // measure up to ~3.3 V
}

Reading sensorsReadHw(int64_t nowMs) {
  Reading r;  r.ts = nowMs;
  r.temp = dhtIn.readTemperature();
  r.hum = isnan(r.temp) ? NAN : dhtIn.readHumidity();
  if (isnan(r.hum)) r.temp = NAN;        // null together, like the contract
  ...
  r.soilRaw = analogRead(PIN_SOIL);
  r.lux = readLux();
  return r;
}''')
body += P("<b>DHT22:</b> the library speaks the single-wire protocol; a failed read returns <code>NaN</code> (Not a Number), which we turn into <code>null</code> in the JSON. "
          "Temperature and humidity are null together, as the contract says. The edge counts consecutive failures (3 = <code>SENSOR_FAIL</code>). "
          "<b>ADC:</b> <code>analogRead</code> returns 0..4095 (12-bit); <code>ADC_11db</code> attenuation extends the range to about 3.3 V. "
          "The raw soil count is sent as <code>soil_raw</code> and converted to percent by <code>soil% = (3000 − raw) / (3000 − 1200) × 100</code> (clamped to 0..100).",
          "<b>DHT22:</b> المكتبة بتتكلم بروتوكول السلك الواحد؛ القراءة الفاشلة بترجع <code>NaN</code> (Not a Number) وإحنا بنحوّلها لـ <code>null</code> في الـ JSON. الحرارة والرطوبة بيبقوا null سوا زي الـ contract. "
          "الـ edge بيعدّ الفشل المتتالي (3 = <code>SENSOR_FAIL</code>). <b>الـ ADC:</b> <code>analogRead</code> بترجع من 0 لـ 4095 (12 bit)؛ الـ <code>ADC_11db</code> بيوسّع المدى لحوالي 3.3 فولت. "
          "قراءة التربة الخام بتتبعت كـ <code>soil_raw</code> وبتتحول لنسبة بالمعادلة <code>soil% = (3000 − raw) / (3000 − 1200) × 100</code> (محصورة بين 0 و100).")
body += code('''static int readLux() {
  int adc = analogRead(PIN_LIGHT);
  float voltage = adc / 4095.0f * 3.3f;                         // ADC count -> volts
  if (voltage <= 0.001f) return 0;
  if (voltage >= 3.299f) return 65535;
  float resistance = 2000.0f * voltage / (1.0f - voltage / 3.3f);   // LDR resistance from the divider
  float lux = powf(RL10 * 1e3f * powf(10.0f, GAMMA) / resistance, 1.0f / GAMMA);
  ...
}''')
body += P("This is the <b>LDR lab (section 2)</b> extended. An LDR's resistance falls as light rises, so with a fixed resistor it forms a <b>voltage divider</b>: more light → different voltage at the pin. "
          "We convert ADC count → volts → LDR resistance (divider equation) → lux using the LDR's power law <code>R = RL10 · (10/lux)^γ</code> with Wokwi's constants (<code>RL10 = 50 kΩ</code>, <code>γ = 0.7</code>), "
          "inverted to <code>lux = (RL10 · 10^γ / R)^(1/γ)</code>. The result is clipped at 65535 (the BH1750 range) so both sensor sources give the same units.",
          "ده لاب الـ <b>LDR (سكشن 2)</b> متطوّر. مقاومة الـ LDR بتقل لما الإضاءة تزيد، فمع resistor ثابت بتكوّن <b>voltage divider</b>: إضاءة أكتر ← جهد مختلف على الـ pin. "
          "بنحوّل ADC ← فولت ← مقاومة الـ LDR (معادلة الـ divider) ← lux بالقانون الأسّي للـ LDR <code>R = RL10 · (10/lux)^γ</code> بثوابت Wokwi (<code>RL10 = 50 kΩ</code> و <code>γ = 0.7</code>) "
          "مقلوبة لـ <code>lux = (RL10 · 10^γ / R)^(1/γ)</code>. الناتج بيتقصّ عند 65535 (مدى BH1750) علشان المصدرين يدّوا نفس الوحدة.")
body += "<h2>5.4 <code>display.cpp</code>: the OLED over I2C</h2>"
body += code('''Wire.begin(PIN_SDA, PIN_SCL);                       // I2C on GPIO21 / GPIO22
ok = oled.begin(SSD1306_SWITCHCAPVCC, 0x3C);        // device address 0x3C
...
oled.clearDisplay();
oled.setCursor(0, 0);
oled.printf("T %5.1f C  RH %4.1f%%\\n", r.temp, r.hum);
oled.printf("Fan %d Heat %d Pump %d\\n", a.fan, a.heater, a.pump);
oled.display();                                      // push the buffer to the screen''')
body += P("<b>I2C</b> is a two-wire bus: <b>SDA</b> (data) and <b>SCL</b> (clock). Each device has an address (the OLED is 0x3C; a BH1750 would be 0x23 on the same bus). "
          "The Adafruit library draws into a memory buffer; <code>display()</code> sends it to the screen. If the OLED is missing, <code>begin</code> returns false and the program continues without it (<code>ok = false</code>), "
          "so a display failure never stops the greenhouse. This is the <b>I2C</b> counterpart of the SPI protocol taught in section 6: I2C needs 2 wires and addresses, SPI needs 4 lines (MOSI, MISO, SCK, SS) and is faster.",
          "<b>I2C</b> bus بسلكين: <b>SDA</b> (بيانات) و <b>SCL</b> (clock). كل جهاز ليه address (الـ OLED هو 0x3C؛ و BH1750 هيبقى 0x23 على نفس الـ bus). "
          "مكتبة Adafruit بترسم في buffer في الذاكرة؛ و <code>display()</code> بتبعته للشاشة. لو الـ OLED مش موجودة <code>begin</code> بترجع false والبرنامج بيكمل من غيرها (<code>ok = false</code>) "
          "فعطل الشاشة مبيوقفش الصوبة. ده مقابل الـ <b>I2C</b> لبروتوكول SPI اللي في سكشن 6: الـ I2C محتاج سلكين وaddresses، والـ SPI محتاج 4 خطوط (MOSI و MISO و SCK و SS) وأسرع.")
body += "<h2>5.5 <code>diagram.json</code> and <code>check_diagram.py</code></h2>"
body += P("<code>firmware/diagram.json</code> is the Wokwi circuit (parts and wires). <code>firmware/tools/check_diagram.py</code> parses both <code>config.h</code> and <code>diagram.json</code> and fails if any pin, part or wire differs; "
          "<code>report/schematic/tables.py</code> reuses the same parser to generate the wiring table, so the drawing, the table, the firmware and the Wokwi circuit cannot disagree. "
          "<code>tools/pack_wokwi.py</code> copies the sources into <code>firmware/wokwi_bundle/</code> with your <code>TEAM_ID</code> so you can paste them into wokwi.com.",
          "<code>firmware/diagram.json</code> هو دايرة Wokwi (القطع والأسلاك). أداة <code>check_diagram.py</code> بتحلل <code>config.h</code> و <code>diagram.json</code> وبتفشل لو أي pin أو قطعة أو سلك مختلف؛ "
          "و <code>report/schematic/tables.py</code> بيستخدم نفس الـ parser علشان يولّد جدول التوصيلات، فالرسمة والجدول والـ firmware ودايرة Wokwi مستحيل يختلفوا. "
          "<code>tools/pack_wokwi.py</code> بتنسخ الملفات في <code>firmware/wokwi_bundle/</code> بالـ <code>TEAM_ID</code> بتاعك علشان تلصقها في wokwi.com.")

# ------------------------------------------------------------------ 6. run / checks
body += "<h1 class='new'>6. Running the hardware (Wokwi) and what to check · تشغيل الهاردوير وإيه اللي تتأكد منه</h1>"
body += table(["Mode", "How", "What you see"], [
    ["<b>C</b> standalone (<code>SRC_HW</code>)", "<code>make fw-pack</code>, paste the bundle into a Wokwi ESP32 project, Start. Drag the DHT22 slider.",
     "Above 30 °C the fan LED turns on; above 35 °C the heater is cut off and an <code>OVERHEAT</code> alarm is sent. · فوق 30 الـ fan LED بيشتغل؛ فوق 35 الـ heater بيتقطع وبيطلع إنذار OVERHEAT."],
    ["<b>B</b> software-in-the-loop (<code>SRC_PLANT</code>)", "<code>bash scripts/wokwi_sil.sh</code>; <code>pack_wokwi.py --source plant</code>; Start in Wokwi.",
     "Serial: <code>WiFi OK</code>, <code>NTP OK</code>, <code>MQTT connected</code>, then <code>tel seq=… T=…</code> every 5 s; the sensors come from the Python plant through <code>sim/env</code>. · الحساسات جاية من الـ plant."],
])
body += P("Serial monitor line: <code>tel seq=3 T=18.1 soil=46.5 lux=14143 act=000/0 mode=rule</code> means sample number 3, temperature 18.1 °C, soil 46.5 %, 14143 lux, "
          "fan/heater/pump = 0/0/0 and grow light 0 %, rule mode. <code>cmd sil-end-89ee accepted=1</code> means a command with that id was accepted.",
          "سطر الـ serial: <code>tel seq=3 T=18.1 soil=46.5 lux=14143 act=000/0 mode=rule</code> يعني قراءة رقم 3، حرارة 18.1، تربة 46.5%، إضاءة 14143 lux، "
          "fan/heater/pump = 0/0/0 والـ grow light صفر%، وrule mode. و <code>cmd sil-end-89ee accepted=1</code> يعني الأمر ده اتقبل.")
body += P("<b>Measured in the Wokwi run:</b> telemetry every 5 s ± 1 s, firmware temperature within 0.37 °C of the plant's true temperature, a fan command changed the plant's temperature slope from +3.50 to −9.29 °C/h, "
          "command → state round trip 2525 ms on average through the public broker. If telemetry stops, keep the Wokwi tab visible: Chrome slows background tabs.",
          "<b>اتقاس في تشغيل Wokwi:</b> telemetry كل 5 ثواني ± 1، حرارة الـ firmware في حدود 0.37 °C من الحرارة الحقيقية للـ plant، وأمر الـ fan غيّر ميل الحرارة من +3.50 لـ −9.29 °C في الساعة، "
          "وزمن الأمر ← الـ state حوالي 2525 ms في المتوسط عبر الـ broker العام. لو الـ telemetry وقفت خلّي tab الـ Wokwi ظاهرة: Chrome بيبطّأ الـ tabs اللي في الخلفية.")
body += "<h2>Safety summary · ملخص الحماية</h2>"
body += table(["Hazard", "Protection", "الحماية"], [
    ["Overheating", "Heater cut-off at 35 °C; fan forced ON at 38 °C", "قطع الـ heater عند 35 وتشغيل الـ fan غصب عند 38"],
    ["Fan and heater together", "Interlock in the edge logic", "interlock في منطق الـ edge"],
    ["Pump running dry / flooding", "30 s max ON, then 60 s lock-out; soil rules with hysteresis", "30 ثانية بالكتير وبعدها قفل 60 ثانية"],
    ["Sensor failure", "3 failed reads → heater off, <code>SENSOR_FAIL</code> alarm", "3 قراءات فاشلة ← الـ heater يقفل وإنذار"],
    ["Twin or network lost", "Watchdog 30 s → rule fallback, <code>TWIN_OFFLINE</code>; LWT marks the device offline", "watchdog 30 ثانية ← rules لوحدها"],
    ["Boot glitch", "All outputs OFF at boot; 100 kΩ gate pull-down on the MOSFET", "كل المخارج مقفولة وقت الـ boot، و pull-down على الـ gate"],
    ["Motor back-EMF", "1N4007 flyback diodes across the fan and pump", "flyback diodes على الموتورات"],
])

if __name__ == "__main__":
    print(build("Hardware_Explained_EN_AR", body))
