/*
  InsoleReader  -  16-sensor pressure insole reader for ESP32-DevKitC
  --------------------------------------------------------------------
  The SAME sketch goes on both ESP32 boards (left foot and right foot).
  You tell the dashboard which board is which when you click
  "Connect LEFT" or "Connect RIGHT" - nothing to edit here.

  What it does, 50 times a second:
    1. Tells the multiplexer (the "mux") to connect sensor 0 to pin 34
    2. Measures the voltage on pin 34
    3. Repeats for sensors 1 to 15
    4. Sends one line of text over USB:   I,<milliseconds>,v0,v1,...,v15
       (each v is in millivolts: about 0 = no pressure, up to ~3100 = hard press)

  Wiring (same on both feet):
    ESP32 3V3  -> breadboard + rail   (feeds mux VCC and the insole's common wires)
    ESP32 GND  -> breadboard - rail   (feeds mux GND, mux EN, and the resistor)
    ESP32 34   -> mux SIG             (47k resistor from SIG to the - rail)
    ESP32 25   -> mux S0
    ESP32 26   -> mux S1
    ESP32 27   -> mux S2
    ESP32 14   -> mux S3
*/

const int PIN_S0  = 25;
const int PIN_S1  = 26;
const int PIN_S2  = 27;
const int PIN_S3  = 14;
const int PIN_SIG = 34;          // analog input (ADC1 - works even with WiFi on)

const int  RATE_HZ      = 50;    // frames per second
const int  SETTLE_US    = 200;   // wait after switching channel
const int  SAMPLES      = 4;     // readings averaged per sensor

const unsigned long FRAME_US = 1000000UL / RATE_HZ;
unsigned long nextFrame = 0;

void selectChannel(int ch) {
  digitalWrite(PIN_S0, (ch >> 0) & 1);
  digitalWrite(PIN_S1, (ch >> 1) & 1);
  digitalWrite(PIN_S2, (ch >> 2) & 1);
  digitalWrite(PIN_S3, (ch >> 3) & 1);
}

int readChannel(int ch) {
  selectChannel(ch);
  delayMicroseconds(SETTLE_US);
  (void)analogReadMilliVolts(PIN_SIG);          // throw the first reading away
  long sum = 0;
  for (int i = 0; i < SAMPLES; i++) sum += analogReadMilliVolts(PIN_SIG);
  return (int)(sum / SAMPLES);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_S0, OUTPUT);
  pinMode(PIN_S1, OUTPUT);
  pinMode(PIN_S2, OUTPUT);
  pinMode(PIN_S3, OUTPUT);
  analogReadResolution(12);
  delay(300);
  Serial.println();
  Serial.println("# InsoleReader v1  16 channels  50 Hz  units=mV");
  nextFrame = micros();
}

void loop() {
  unsigned long now = micros();
  if ((long)(now - nextFrame) < 0) return;      // not time yet
  nextFrame += FRAME_US;
  if ((long)(now - nextFrame) > (long)FRAME_US) nextFrame = now + FRAME_US;  // fell behind: resync

  char line[160];
  int n = snprintf(line, sizeof(line), "I,%lu", millis());
  for (int ch = 0; ch < 16; ch++) {
    n += snprintf(line + n, sizeof(line) - n, ",%d", readChannel(ch));
  }
  Serial.println(line);
}
