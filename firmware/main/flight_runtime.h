#pragma once

#include <cstdint>

enum class FlightState {
    kCountdown,
    kAscend,
    kOutbound,
    kOrbit,
    kReturn,
    kDescend,
    kLanded,
    kWait,
    kIdle,
};

struct FlightSample {
    FlightState state;
    uint32_t flight_index;
    double elapsed_s;
    double east_m;
    double north_m;
    double relative_altitude_m;
    double speed_mps;
    bool has_heading;
    double heading_deg;
    bool has_phase;
    double phase_rad;
};

struct FlightTiming {
    double countdown_s;
    double ascend_s;
    double outbound_s;
    double orbit_s;
    double return_s;
    double descend_s;
    double airborne_s;
    double wait_s;
    double cycle_s;
};

const char* flight_state_name(FlightState state);
FlightTiming fixed_flight_timing();
FlightSample fixed_flight_sample(double elapsed_s, double sample_period_s);
