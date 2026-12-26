# FakeBees — Drone ID Test Transmitter

FakeBees is a controlled Remote ID transmission test fixture. It generates a
deterministic synthetic flight and transmits standards-format Drone ID traffic
so a separate local detector can be developed and validated.

The initial target is an ESP32-S3 and an offline DroneAware/dump3411 receiver
test setup. FakeBees is not intended to use real aircraft serial numbers,
operator credentials, or public production identities.

## Scope

The first vertical slice is deliberately small:

- ASTM F3411-22a / Open Drone ID message encoding.
- BLE Legacy Advertising on the 2.4 GHz BLE 1M PHY.
- One fixed synthetic identity.
- One fixed circular flight profile.
- A configurable flash-time flight profile, added as the vertical slice
  becomes stable.
- Automatic execution after boot; no host commands are required for a run.
- Transmission stops after landing. A physical reset starts the next run.
- Manual validation with dump3411 and/or an isolated DroneAware node.

The ESP32-S3 is sufficient for the first BLE milestone. The Skydio X10E
SR47P target is deferred because its observed Remote ID transmission is
5 GHz, which the ESP32-S3 cannot transmit. ESP32-C5 or other suitable
hardware will be evaluated later; 5 GHz support alone does not guarantee
support for the required Wi-Fi Beacon or Wi-Fi NAN management-frame
transmission APIs.

## Flight behavior

FakeBees uses a portable, deterministic flight model:

1. Boot and perform hardware/configuration checks.
2. Connect to the configured 2.4 GHz Wi-Fi network.
3. Synchronize real time with NTP.
4. Calculate the flight plan.
5. Wait for the configurable countdown, defaulting to 10 seconds.
6. Simulate takeoff, climb, outbound travel, circular flight, return, descent,
   and landing.
7. Stop all RF transmission after the final landing state.

The flight model should provide smooth acceleration and deceleration while
respecting configurable limits. It does not attempt to reproduce the
performance characteristics of a particular aircraft.

Initial motion parameters:

- maximum speed;
- altitude;
- radius;
- number of circles;
- direction;
- climb/descent rate;
- acceleration/deceleration;
- logical simulation rate;
- simulated flight start time.

The flight clock and each transport's standards-oriented transmission cadence
remain separate. A 10 Hz logical model is a useful initial value, but radio
adapters must use the cadence appropriate to their protocol.

## Message and transport plan

FakeBees will reuse an existing open-source Open Drone ID implementation where
practical, especially `opendroneid-core-c`, rather than reimplementing all
ASTM field encoding from scratch.

BLE Legacy has a tight payload limit, so each advertisement carries one
25-byte Open Drone ID message. The initial schedule should include valid
instances of:

- Basic ID;
- Location/Vector;
- System;
- Operator ID;
- Self-ID;
- Authentication when a meaningful valid fixture is available.

Message Pack is not part of the BLE Legacy first milestone. It is intended for
larger transports such as BLE Extended Advertising, Wi-Fi Beacon, and Wi-Fi
NAN.

The first profile should use standards-oriented repetition:

- Location/Vector at least once per second;
- Basic ID and System at least once per second initially;
- other static message families at least once every three seconds.

Future adapters will reuse the same flight truth and synthetic identity while
implementing their own transport packing and timing:

- BLE Extended Advertising;
- Wi-Fi Beacon at 2.4 GHz;
- Wi-Fi NAN at 2.4 GHz;
- 5 GHz transport qualification when appropriate hardware is available.

## Time and Wi-Fi

Real time synchronization is required by default. FakeBees will connect to the
actual local Wi-Fi network and obtain time using NTP.

The following behavior is fail-closed by default:

- Wi-Fi connection failure: no transmission.
- NTP synchronization failure: no transmission.
- invalid configuration: no transmission.
- unsupported protocol/capability: no silent fallback.
- runtime flight or encoding failure: stop transmission and enter `ERROR`.

Explicit opt-in flags may permit development fallback:

```json
{
  "allow_wifi_connect_failure": false,
  "allow_time_sync_failure": false
}
```

If synthetic time fallback is enabled, FakeBees uses an automatically embedded
build timestamp and logs that the time is synthetic.

Wi-Fi credentials are never committed. The project will use an ignored local
secrets file with a committed placeholder example. The exact file format will
follow the simplest conventional ESP-IDF/C++ approach.

## Status indication

The ESP32-S3 NeoPixel is diagnostic only. LED failures are logged as warnings
and do not prevent RF operation.

Proposed states:

| State | Indication |
|---|---|
| Boot/self-test | White single blink |
| Acquiring Wi-Fi/time | Red slow pulse |
| Wi-Fi connected, awaiting NTP | Cyan slow pulse |
| Calculating flight plan | Orange double flash |
| Countdown | Yellow once per second |
| Flying/transmitting | Green steady/pulsing |
| Returning/landing | Purple double slow pulse |
| Complete/no more transmissions | White solid |
| Fatal fail-closed error | Red rapid triple flash |

The first board profile will support `neopixel` and `none`, with configurable
data GPIO, color order, and brightness. Default brightness will be conservative
and overridable. A short LED self-test runs before Wi-Fi acquisition.

## Configuration

The intended layout is:

```text
config/
  fakebees.example.json       committed
  fakebees.local.json         ignored
  boards/
    lonelybinary-esp32-s3.json committed

include/
  secrets.example.h           committed
  secrets.local.h             ignored
```

The board profile contains hardware facts such as the NeoPixel GPIO. Local
secrets contain Wi-Fi credentials only. Missing secrets produce a build
warning rather than a build failure; normal boot-time fail-closed behavior
still applies unless the relevant continuation flags are explicitly enabled.

## Host-side development

The first increment is dependency-free configuration validation and can run
before an ESP32 or ESP-IDF is installed:

```powershell
cd C:\dev\src\DroneID_Mock_Transmitter\FakeBees
python -m unittest discover -s tests -v
```

The Linux equivalent is:

```bash
cd /path/to/FakeBees
python3 -m unittest discover -s tests -v
```

The example configuration is
`config/fakebees.example.json`. Copy it to
`config/fakebees.local.json` for local changes; the local file is ignored by
Git.

## ESP32-S3 build and flash

The current hardware increment is a **non-transmitting firmware scaffold with
the fixed flight clock enabled**. It boots, runs the LED self-test, executes
the fixed synthetic flight using the ESP32 monotonic timer, and emits state
transitions and 10 Hz truth samples as JSONL. It does not initialize BLE,
Wi-Fi, or transmit RF.

PlatformIO Core 6.1.19 is the supported local build path for now. The current
Lonely Binary hardware reference card identifies the onboard WS2812/RGB LED
data line as **GPIO48**. The generic `esp32-s3-devkitc-1` board definition is
used with committed overrides for this board. The committed board profile is
`config/boards/lonelybinary-esp32-s3.json`.

The connected board has been verified on `COM8` as:

- ESP32-S3 revision 0.2;
- 16 MB flash;
- 8 MB embedded PSRAM;
- BLE 5 LE and 2.4 GHz Wi-Fi;
- onboard WS2812/RGB LED data on GPIO48.

### Windows PowerShell

From the repository root:

```powershell
cd C:\dev\src\DroneID_Mock_Transmitter\FakeBees

# Host tests
python -m unittest discover -s tests -v

# Build firmware
pio run

# Flash the currently connected board (replace COM8 if needed)
pio run -t upload --upload-port COM8

# View boot/runtime logs
pio device monitor --port COM8 --baud 115200
```

If `pio` is not on PATH, use the installed PlatformIO executable:

```powershell
$pio = "C:\Users\jason\.platformio\penv\Scripts\pio.exe"
& $pio run
& $pio run -t upload --upload-port COM8
& $pio device monitor --port COM8 --baud 115200
```

If the PlatformIO dependency refresh fails on a disconnected Windows host,
retry the build with the approved offline mode:

```powershell
$env:PLATFORMIO_OFFLINE = "1"
& $pio run
```

### Linux

From the repository root:

```bash
python3 -m unittest discover -s tests -v
pio run
pio run -t upload --upload-port /dev/ttyUSB0
pio device monitor --port /dev/ttyUSB0 --baud 115200
```

The serial device may instead be `/dev/ttyACM0`. Confirm it with
`python -m serial.tools.list_ports` or `ls /dev/ttyUSB* /dev/ttyACM*`.

### Hardware smoke-test acceptance

After flashing, the onboard LED should briefly display white, red, green, blue,
and white, then turn off. The serial monitor should show the LED self-test,
followed by JSONL truth samples:

```text
FakeBees firmware scaffold booted
LED_SELF_TEST_START: GPIO48 WS2812
LED_SELF_TEST_COMPLETE
RF transmission: disabled
FLIGHT_CLOCK_START: countdown_s=10.0 airborne_s=154.248
{"event":"truth","state":"COUNTDOWN","flight_index":0,"elapsed_s":0.000,"east_m":0.000,"north_m":0.000,"relative_altitude_m":0.000,"speed_mps":0.000,"heading_deg":null,"phase_rad":null}
{"event":"truth","state":"ASCEND","flight_index":0,"elapsed_s":10.010,"east_m":0.000,"north_m":0.000,"relative_altitude_m":0.029,"speed_mps":3.000,"heading_deg":null,"phase_rad":null}
{"event":"truth","state":"ORBIT","flight_index":0,"elapsed_s":35.010,"east_m":0.095,"north_m":50.000,"relative_altitude_m":60.000,"speed_mps":10.000,"heading_deg":90.109,"phase_rad":0.001902}
{"event":"truth","state":"LANDED","flight_index":0,"elapsed_s":164.310,"east_m":0.000,"north_m":0.000,"relative_altitude_m":0.000,"speed_mps":0.000,"heading_deg":null,"phase_rad":null}
{"event":"truth","state":"IDLE","flight_index":0,"elapsed_s":194.310,"east_m":0.000,"north_m":0.000,"relative_altitude_m":0.000,"speed_mps":0.000,"heading_deg":null,"phase_rad":null}
FLIGHT_CLOCK_COMPLETE: RF transmission remains disabled
```

This smoke test proves only that the selected board definition, build, flash,
serial console, basic ESP-IDF runtime, status LED, and fixed flight state clock
work. It is not an RF or protocol test. If the LED cannot initialize, FakeBees
logs `LED_INIT_FAILED` and continues; the LED is never allowed to block RF
operation.

The hardware scaffold, GPIO48 NeoPixel self-test, and Step 3 fixed flight
clock/truth comparison were completed successfully on December 25, 2026. The
device booted the scaffold, reported the verified chip and memory values,
displayed the self-test colors, and produced 1,944 truth samples at 10 Hz.
Manual reset-button verification also confirmed the NeoPixel visibly cycles
through the colors rapidly and then turns off as expected.

### Step 3 host comparison

Save a serial capture containing the device output, then run:

```powershell
python tools\compare_flight_log.py C:\path\to\flight.log
```

The comparator ignores non-JSON boot lines, validates every truth sample
against `fakebees.flight`, checks the complete state sequence, and allows
bounded scheduler jitter at phase boundaries. The COM8 capture passed with:

```text
PASS: 1944 truth samples matched the host oracle
```

## Implementation and test strategy

Use ESP-IDF with C++ and CMake:

- portable C++ flight model and message/schedule core;
- ESP-IDF transport and hardware adapters;
- ESP-IDF Unity tests for embedded-facing code;
- a host executable using the same portable core for fast development tests;
- JSONL runtime logs for boot status, state transitions, transmission events,
  errors, and completion.

Host tests should cover:

- configuration validation;
- deterministic flight geometry;
- smooth motion and maximum-speed enforcement;
- takeoff, orbit, return, and exact landing;
- circle count and direction;
- message family coverage;
- transport packing;
- fail-closed behavior;
- repeatable output from a fixed profile.

A host-side oracle should generate expected truth logs independently enough to
catch firmware/model errors. Hardware logs can then be compared for state
transitions, positions, message types, sequence/order, and timing tolerances.
Exact wall-clock timestamp matching is a low-priority acceptance criterion.

## Milestones

### Milestone 1 — BLE Legacy vertical slice

- Build and run host tests in VS Code.
- Validate a fixed synthetic identity and fixed circular flight.
- Generate valid BLE Legacy Open Drone ID messages.
- Flash an ESP32-S3.
- Connect to Wi-Fi and synchronize NTP.
- Execute the autonomous 10-second-countdown flight.
- Stop after landing.
- Confirm visibility and decoded content manually with dump3411/DroneAware.

### Milestone 2 — Configurable BLE profile

- Add validated flash-time JSON profiles.
- Add configurable motion limits and flight geometry.
- Add deterministic truth/runtime log comparison.
- Add negative configuration tests and obvious fail-closed diagnostics.

### Milestone 3 — BLE Extended

- Verify ESP32-S3 controller and ESP-IDF support.
- Implement extended advertising only where the hardware and stack support
  the required mode.
- Keep legacy and extended adapters independent.

### Milestone 4 — Wi-Fi and additional hardware

- Add 2.4 GHz Wi-Fi Beacon and/or NAN after BLE is proven.
- Obtain and evaluate ESP32-C5 or other 5 GHz-capable hardware.
- Verify raw management-frame capabilities before claiming 5 GHz support.
- Add a Skydio X10E SR47P-oriented profile only after its observed transport
  and band are confirmed.

## Safety and test isolation

Use synthetic identities and controlled test configurations. Keep test
receivers offline or enforce ingress/egress controls so synthetic encounters
are not forwarded to public DroneAware history or other production feeds.
Use the lowest practical power and appropriate conducted, shielded, or
controlled local test arrangements. Do not claim hardware or RF results
without measurements.
