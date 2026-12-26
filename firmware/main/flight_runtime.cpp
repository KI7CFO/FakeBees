#include "flight_runtime.h"

#include <cmath>

namespace {
constexpr double kCountdownS = 10.0;
constexpr double kHeightM = 60.0;
constexpr double kDiameterM = 100.0;
constexpr double kSpeedMps = 10.0;
constexpr double kClimbMps = 3.0;
constexpr double kDescentMps = 2.0;
constexpr double kLaps = 3.0;
constexpr double kWaitS = 30.0;
constexpr double kPi = 3.14159265358979323846;

FlightSample sample(FlightState state, double elapsed_s, double east_m,
                    double north_m, double altitude_m, double speed_mps,
                    bool has_heading = false, double heading_deg = 0.0,
                    bool has_phase = false, double phase_rad = 0.0) {
    return {state, 0, elapsed_s, east_m, north_m, altitude_m, speed_mps,
            has_heading, heading_deg, has_phase, phase_rad};
}
}

const char* flight_state_name(FlightState state) {
    switch (state) {
        case FlightState::kCountdown:
            return "COUNTDOWN";
        case FlightState::kAscend:
            return "ASCEND";
        case FlightState::kOutbound:
            return "OUTBOUND";
        case FlightState::kOrbit:
            return "ORBIT";
        case FlightState::kReturn:
            return "RETURN";
        case FlightState::kDescend:
            return "DESCEND";
        case FlightState::kLanded:
            return "LANDED";
        case FlightState::kWait:
            return "WAIT";
        case FlightState::kIdle:
            return "IDLE";
    }
    return "ERROR";
}

FlightTiming fixed_flight_timing() {
    const double radius_m = kDiameterM / 2.0;
    const double ascend_s = kHeightM / kClimbMps;
    const double outbound_s = radius_m / kSpeedMps;
    const double orbit_s = kLaps * kPi * kDiameterM / kSpeedMps;
    const double return_s = radius_m / kSpeedMps;
    const double descend_s = kHeightM / kDescentMps;
    const double airborne_s =
        ascend_s + outbound_s + orbit_s + return_s + descend_s;
    return {
        kCountdownS,
        ascend_s,
        outbound_s,
        orbit_s,
        return_s,
        descend_s,
        airborne_s,
        kWaitS,
        airborne_s + kWaitS,
    };
}

FlightSample fixed_flight_sample(double elapsed_s, double sample_period_s) {
    const FlightTiming timing = fixed_flight_timing();
    if (elapsed_s < timing.countdown_s) {
        return sample(FlightState::kCountdown, elapsed_s, 0.0, 0.0, 0.0, 0.0);
    }

    const double after_countdown_s = elapsed_s - timing.countdown_s;
    if (after_countdown_s > timing.cycle_s) {
        return sample(FlightState::kIdle, elapsed_s, 0.0, 0.0, 0.0, 0.0);
    }

    const double airborne_s = timing.airborne_s;
    if (after_countdown_s > airborne_s + sample_period_s) {
        return sample(FlightState::kWait, elapsed_s, 0.0, 0.0, 0.0, 0.0);
    }
    if (after_countdown_s >= airborne_s) {
        return sample(FlightState::kLanded, elapsed_s, 0.0, 0.0, 0.0, 0.0);
    }

    const double radius_m = kDiameterM / 2.0;
    const double orbit_start_s =
        timing.ascend_s + timing.outbound_s;
    const double orbit_end_s = orbit_start_s + timing.orbit_s;
    const double return_end_s = orbit_end_s + timing.return_s;

    if (after_countdown_s < timing.ascend_s) {
        return sample(FlightState::kAscend, elapsed_s, 0.0, 0.0,
                      kClimbMps * after_countdown_s, kClimbMps);
    }
    if (after_countdown_s < orbit_start_s) {
        const double outbound_elapsed_s = after_countdown_s - timing.ascend_s;
        return sample(FlightState::kOutbound, elapsed_s, 0.0,
                      kSpeedMps * outbound_elapsed_s, kHeightM, kSpeedMps,
                      true, 0.0);
    }
    if (after_countdown_s < orbit_end_s) {
        const double orbit_elapsed_s = after_countdown_s - orbit_start_s;
        const double angular_speed = kSpeedMps / radius_m;
        const double phase = angular_speed * orbit_elapsed_s;
        const double east = radius_m * std::sin(phase);
        const double north = radius_m * std::cos(phase);
        const double east_velocity = radius_m * angular_speed * std::cos(phase);
        const double north_velocity = -radius_m * angular_speed * std::sin(phase);
        double heading =
            std::atan2(east_velocity, north_velocity) * 180.0 / kPi;
        if (heading < 0.0) {
            heading += 360.0;
        }
        return sample(FlightState::kOrbit, elapsed_s, east, north, kHeightM,
                      kSpeedMps, true, heading, true, phase);
    }
    if (after_countdown_s < return_end_s) {
        const double return_elapsed_s = after_countdown_s - orbit_end_s;
        const double north =
            std::max(radius_m - kSpeedMps * return_elapsed_s, 0.0);
        return sample(FlightState::kReturn, elapsed_s, 0.0, north, kHeightM,
                      kSpeedMps, true, 180.0);
    }
    const double descent_elapsed_s = after_countdown_s - return_end_s;
    const double altitude =
        std::max(kHeightM - kDescentMps * descent_elapsed_s, 0.0);
    return sample(FlightState::kDescend, elapsed_s, 0.0, 0.0, altitude,
                  kDescentMps);
}
