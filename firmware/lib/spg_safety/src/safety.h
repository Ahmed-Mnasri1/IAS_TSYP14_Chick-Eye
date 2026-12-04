// Safety controller: 1:1 port of edge/spg/controller/safety.py (the tested reference).
// Runs on the ESP32 and always wins. Needs no edge box, no agent and no internet.
#pragma once

#include <functional>
#include <map>
#include <optional>
#include <string>
#include <vector>

#include "hal.h"
#include "spg_config.h"

namespace spg {

constexpr double kSmsRetryS = 60.0;   // a failed SMS attempt is tried again after this

enum class Mode { AUTO, MANUAL, FALLBACK };
const char* mode_name(Mode m);

class SensorValidator {
public:
    SensorValidator(std::string id, const SafetyConfig& cfg) : id(std::move(id)), c_(cfg) {}
    void update(bool ok, double t, double rh, double now);
    bool valid(double now) const;
    std::string fault(double now) const;   // "" = no fault
    std::string id;
    double t = 0, rh = 0;
    std::optional<double> last_ok_ts;
    std::string last_fault;                // "" = None

private:
    const SafetyConfig& c_;
    bool has_raw_ = false;
    double raw_t_ = 0, raw_rh_ = 0;
    std::optional<double> unchanged_since_;
};

struct Alarm {
    bool active = false;
    double since = 0;
    bool acked = false;
    std::optional<double> last_sms;
    bool last_sms_ok = true;   // false: no recipient got it, try again after kSmsRetryS
    std::string detail;
};

struct AlarmTransition {
    std::string type;
    bool active;
    std::string detail;
    double ts;
};

struct SmsSent {
    std::string to, alarm, text, reason;
    bool ok;
    double ts;
};

struct Outputs {
    Mode mode = Mode::FALLBACK;
    double requested_pct = 0, fan_pct = 0;
    std::optional<double> t_air, rh, rpm, t_ref, t_out, battery_v;
    std::optional<bool> mains_ok;          // nullopt: no mains sense fitted
    std::string sensor_status;             // ok | degraded | failed
    std::vector<std::string> overrides;
    std::vector<std::string> active_alarms;   // sorted
    bool fan_running = false, edge_link = false;
    double age_days = 0;
    AgeTarget target;
    std::vector<AlarmTransition> alarms;   // transitions this tick
    std::vector<SmsSent> sms;              // SMS sent this tick
};

struct AgentCommand {
    int zone;
    long seq;
    double fan_pct;
    int stage;
    double ttl_s;
};

class SafetyController {
public:
    SafetyController(int zone, const SafetyConfig& cfg, const AgeCurve& curve, ControllerHal& hal,
                     std::function<double(double)> age_of);

    // Before the first tick: fans to minimum ventilation of the current age (reset default).
    void boot(double now);

    void on_agent_command(const AgentCommand& cmd, double now);
    void on_manual_command(int zone, const std::string& mode, std::optional<double> fan_pct,
                           const std::string& user, double now);
    void on_edge_heartbeat(double now, bool cloud_ok, bool bird_down = false);
    void on_alarm_ack(const std::string& type);

    Outputs tick(double now);

    Mode mode() const { return mode_; }
    std::optional<double> applied_pct() const { return applied_pct_; }
    const std::map<std::string, Alarm>& alarms() const { return alarms_; }

private:
    bool agent_fresh(double now) const;
    double thermostat(double t_air, const AgeTarget& tgt);
    bool hysteretic(const std::string& name, bool set_cond, bool reset_cond) const;
    bool supervise_fan(double pct, std::optional<double> rpm, std::optional<bool> mains_ok,
                       std::optional<double> battery_v, double now);
    void supervise_battery(std::optional<double> v, double now);
    std::optional<double> battery_v();
    void supervise_edge(bool mains_ok, double now);
    void supervise_sms(double now);
    void supervise_internet(double now);
    void supervise_bird(double now);
    void set_alarm(const std::string& name, bool active, double now, const std::string& detail);
    std::vector<SmsSent> send_sms(double now, std::optional<double> t_air, std::optional<double> rh);
    std::optional<double> probe(TempProbe* p);
    bool alarm_active(const std::string& name) const;
    std::string sensor_detail(double now) const;

    int zone_;
    const SafetyConfig& c_;
    const AgeCurve& curve_;
    ControllerHal& hal_;
    std::function<double(double)> age_of_;
    std::vector<SensorValidator> validators_;

    Mode mode_ = Mode::FALLBACK;
    std::optional<double> boot_ts_, manual_pct_, applied_pct_, last_tick_, last_edge_ts_;
    std::string manual_user_;
    std::optional<AgentCommand> agent_cmd_;
    double agent_received_at_ = 0;
    int good_cmds_ = 0;
    size_t fb_stage_ = 0;
    bool cloud_ok_ = true;
    bool bird_down_ = false;   // edge heartbeat: an unacknowledged chick-down alert
    std::optional<double> cloud_down_since_;   // first heartbeat of the current run saying "no internet"
    std::optional<double> degraded_since_, mains_bad_since_, fan_low_since_, fan_on_since_, mains_off_at_,
        sms_down_since_;
    std::map<std::string, double> batt_low_since_;
    std::map<std::string, Alarm> alarms_;
    std::vector<AlarmTransition> out_alarms_;
};

}  // namespace spg
