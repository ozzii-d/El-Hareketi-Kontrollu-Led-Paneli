#include <WiFi.h>
#include <WebServer.h>

const char* ssid = "MÜHENDISHNM 0961"; // Wifi_name
const char* password = "4p-93P08"; // Wifi_password

WebServer server(80);

// Define GPIO pins for LEDs
const int thumbLedPin = 27;
const int indexLedPin = 26;
const int middleLedPin = 25;
const int ringLedPin = 33;
const int pinkyLedPin = 32;

void registerLedRoute(const char* path, int pin, int state, const char* responseText) {
  server.on(path, HTTP_GET, [pin, state, responseText]() {
    digitalWrite(pin, state);
    server.send(200, "text/plain", responseText);
  });
}

void setup() {
  Serial.begin(115200);

  const int pins[] = {thumbLedPin, indexLedPin, middleLedPin, ringLedPin, pinkyLedPin};
  for (int pin : pins) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, LOW);
  }

  Serial.println("Connecting to WiFi...");
  WiFi.begin(ssid, password);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 20) {
    delay(1000);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println("\nConnected to WiFi");
    Serial.print("IP Address: ");
    Serial.println(WiFi.localIP());

    registerLedRoute("/led/thumb/on", thumbLedPin, HIGH, "Thumb LED is ON");
    registerLedRoute("/led/thumb/off", thumbLedPin, LOW, "Thumb LED is OFF");

    registerLedRoute("/led/index/on", indexLedPin, HIGH, "Index finger LED is ON");
    registerLedRoute("/led/index/off", indexLedPin, LOW, "Index finger LED is OFF");

    registerLedRoute("/led/middle/on", middleLedPin, HIGH, "Middle finger LED is ON");
    registerLedRoute("/led/middle/off", middleLedPin, LOW, "Middle finger LED is OFF");

    registerLedRoute("/led/ring/on", ringLedPin, HIGH, "Ring finger LED is ON");
    registerLedRoute("/led/ring/off", ringLedPin, LOW, "Ring finger LED is OFF");

    registerLedRoute("/led/pinky/on", pinkyLedPin, HIGH, "Pinky finger LED is ON");
    registerLedRoute("/led/pinky/off", pinkyLedPin, LOW, "Pinky finger LED is OFF");

    server.begin();
    Serial.println("Server started");
  } else {
    Serial.println("\nFailed to connect to WiFi");
  }
}

void loop() {
  server.handleClient();
}