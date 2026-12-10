// The controller node: everything the ESP32 program does except touching hardware, so it runs
// and is tested natively. main.cpp only connects it to the UART, the drivers and the watchdog.
//
//  * UART in (from the edge): cmd/agent, cmd/manual, alarm_ack, heartbeat  -> SafetyController;
//    display {"l1","l2","ttl_s"} -> the status LCD shows those two lines for ttl_s (display only)
//  * every tick_s (5 s): controller tick; telemetry every telemetry_s (10 s); alarm transitions
//  * alarm transitions wait in an outbox while the edge heartbeat is missing; when it comes back
//    every active alarm is re-sent (same rule as the Step 3 simulator, edge/spg/runtime)
//  * wall clock: set from the edge heartbeat's "ts"; before that the node regulates on day-0
//    targets (warmest target: the cautious side for chicks) and reports "time_synced": false
#pragma once

#include <functional>
#include <optional>
#include <string>
#include <vector>

#include "link.h"
#include "safety.h"

namespace spg {

// Two lines the edge asked the LCD to show until `until` (mono seconds).
struct DisplayMessage {
    std::string l1, l2;
    double until = 0;
};

struct NodeConfig {
    int zone = 1;
    double placement_epoch = 0;   // day 0 of the flock, UTC epoch seconds
    double tick_s = 5, telemetry_s = 10;
    double link_timeout_s = 25;   // heartbeat silence before the edge is considered gone
};

// "YYYY-MM-DDTHH:MM:SS[.fff](Z|+00:00)" -> epoch seconds (UTC only). nullopt if malformed.
std::optional<double> parse_iso_utc(const std::string& s);
std::string iso_utc(double epoch);

class Node {
public:
    using Send = std::function<void(const std::string& frame)>;
    Node(const NodeConfig& nc, const SafetyConfig& cfg, const AgeCurve& curve, ControllerHal& hal, Send send);

    void start(double mono);                       // boot: min ventilation + status frame
    void on_line(const std::string& line, double mono);
    void loop(double mono);                        // call often; ticks when due

    double age_days(double mono) const;
    std::optional<double> wall(double mono) const;
    size_t frames_bad() const { return bad_; }
    size_t frames_ok() const { return ok_; }
    bool link_up() const { return link_up_; }
    std::optional<double> last_tick() const { return last_tick_; }   // mono time of the last controller tick
    const SafetyController& controller() const { return ctl_; }
    std::optional<Outputs> last;                   // outputs of the last tick
    // the edge's message for the LCD while it is due (fan change, chick down, no vision, backup server)
    std::optional<DisplayMessage> display(double mono) const {
        if (display_ && mono < display_->until) return display_;
        return std::nullopt;
    }

private:
    void send_msg(const char* leaf, const std::string& payload_json);
    std::string telemetry_json(const Outputs& o, double mono) const;
    std::string alarm_json(const AlarmTransition& a, double mono) const;

    NodeConfig nc_;
    SafetyController ctl_;
    Send send_;
    std::optional<double> clock_offset_;           // wall = mono + offset
    std::optional<double> last_tick_, last_tel_, edge_seen_;
    bool link_up_ = false;
    std::optional<DisplayMessage> display_;
    std::vector<AlarmTransition> outbox_;
    size_t ok_ = 0, bad_ = 0;
};

}  // namespace spg
