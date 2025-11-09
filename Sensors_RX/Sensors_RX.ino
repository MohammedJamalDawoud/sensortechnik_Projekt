#include <SX126x.h>

#include <SPI.h>

// SPI pins for ESP32 VSPI
#define VSPI_MISO 11
#define VSPI_MOSI 10
#define VSPI_SCLK 9

// LoRa control pins
#define LORA_NSS 8
#define LORA_RESET 12
#define LORA_BUSY 13

#if CONFIG_IDF_TARGET_ESP32S2 || CONFIG_IDF_TARGET_ESP32S3
#define VSPI FSPI
#endif

SX126x LoRa;
SPIClass vspi = SPIClass(VSPI);

void setup() {
  Serial.begin(115200);

  // Initialize SPI (same as transmitter)
  vspi.begin(VSPI_SCLK, VSPI_MISO, VSPI_MOSI);
  LoRa.setSPI(vspi, 16000000);

  // Begin LoRa radio
  Serial.println("Begin LoRa radio");
  int8_t irqPin = -1, txenPin = -1, rxenPin = -1;
  if (!LoRa.begin(LORA_NSS, LORA_RESET, LORA_BUSY, irqPin, txenPin, rxenPin)) {
    Serial.println("Something wrong, can't begin LoRa radio");
    while (1) {}
  }

  // Configure TCXO (if present on module)
  Serial.println("Set RF module to use TCXO as clock reference");
  uint8_t dio3Voltage = SX126X_DIO3_OUTPUT_1_8;
  uint32_t tcxoDelay = SX126X_TCXO_DELAY_10;
  LoRa.setDio3TcxoCtrl(dio3Voltage, tcxoDelay);

  // Use DIO2 as RF switch control if module supports it
  LoRa.setDio2RfSwitch(true);

  // Set frequency to 868 MHz
  Serial.println("Set frequency to 868 MHz");
  LoRa.setFrequency(868000000);

  // RX gain
  Serial.println("Set RX gain to power saving gain");
  LoRa.setRxGain(SX126X_RX_GAIN_POWER_SAVING);

  // Modulation params
  Serial.println("Set modulation parameters:\n\tSpreading factor = 7\n\tBandwidth = 125 kHz\n\tCoding rate = 4/5");
  uint8_t sf = 7;
  uint32_t bw = 125000;
  uint8_t cr = 5;
  LoRa.setLoRaModulation(sf, bw, cr);

  // Packet params (explicit header, CRC on)
  Serial.println("Set packet parameters:\n\tExplicit header type\n\tPreamble length = 12\n\tPayload Length = 15\n\tCRC on");
  uint8_t headerType = SX126X_HEADER_EXPLICIT;
  uint16_t preambleLength = 12;
  uint8_t payloadLength = 15; // not enforced in explicit header mode
  bool crcType = true;
  LoRa.setLoRaPacket(headerType, preambleLength, payloadLength, crcType);

  // Public network sync word
  Serial.println("Set syncronize word to 0x3444");
  LoRa.setSyncWord(0x3444);

  Serial.println("\n-- LORA RECEIVER --\n");
}

void loop() {
  // Request and wait for packet
  LoRa.request();
  LoRa.wait();

  // Ensure at least 1 byte for counter
  int16_t remaining = LoRa.available();
  if (remaining <= 0) {
    return;
  }

  // Read message bytes (all except last counter byte)
  uint8_t msgLen = (remaining > 0) ? (remaining - 1) : 0;
  char message[uint8_t(msgLen + 1)];
  uint8_t i = 0;
  while (LoRa.available() > 1 && i < msgLen) {
    message[i++] = LoRa.read();
  }
  message[i] = '\0';

  // Read trailing counter
  uint8_t counter = LoRa.read();

  // Print received message and counter
  Serial.print(message);
  Serial.print("  ");
  Serial.println(counter);

  // Print packet/signal status
  Serial.print("Packet status: RSSI = ");
  Serial.print(LoRa.packetRssi());
  Serial.print(" dBm | SNR = ");
  Serial.print(LoRa.snr());
  Serial.println(" dB");

  // Error status
  uint8_t status = LoRa.status();
  if (status == SX126X_STATUS_CRC_ERR) Serial.println("CRC error");
  else if (status == SX126X_STATUS_HEADER_ERR) Serial.println("Packet header error");
  Serial.println();
}
