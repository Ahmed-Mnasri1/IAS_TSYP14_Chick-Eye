// Replays the Python reference (edge/spg/controller/safety.py) tick by tick on the C++ port.
// Vectors: python ../edge/tools/export_vectors.py  ->  test/vectors/<scenario>.jsonl
// Each scenario must agree on every tick: mode, fan %, fused T/RH, sensor status, overrides,
// active alarms, fan running, edge link, KPI probes, alarm transitions and SMS.
#include <unity.h>

#include <ArduinoJson.h>

#include <algorithm>

#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

#include "safety.h"
#include "spg_json.h"

using namespace spg;
namespace fs = std::filesystem;

// ------------------------------------------------------------------ replay drivers
struct ReplaySensor : THSensor {
    std::string sid;
    bool ok = false;
    double t = 0, rh = 0;
    explicit ReplaySensor(std::string s) : sid(std::move(s)) {}
    const char* id() const override { return sid.c_str(); }
    bool read(double& t_c, double& rh_pct) override {
        t_c = t;
        rh_pct = rh;
        return ok;
    }
};
struct RecFan : Actuator {
    double pct = -1;
    void set_pct(double p) override { pct = p; }
};
struct ReplayTach : Tachometer {
    bool ok = false;
    double v = 0;
    bool read_rpm(double& rpm) override {
        rpm = v;
        return ok;
    }
};
struct ReplayPower : PowerMonitor {
    bool ok = true;
    bool mains_ok() override { return ok; }
};
struct ReplayProbe : TempProbe {
    bool ok = false;
    double v = 0;
    bool read_c(double& t) override {
        t = v;
        return ok;
    }
};
struct ReplaySms : SmsModem {
    std::vector<bool> results;   // the modem's answers, taken from the reference run
    size_t i = 0;
    bool up = true;
    bool send(const std::string&, const std::string&) override { return i < results.size() ? results[i++] : true; }
    bool ready() override { return up; }
};

static bool close(double a, double b) { return std::fabs(a - b) <= 1e-9 * std::max(1.0, std::fabs(b)); }

static std::string g_path;
static std::vector<std::string> g_names;

static void replay_scenario() {
    std::ifstream in(g_path);
    TEST_ASSERT_TRUE_MESSAGE(in.good(), g_path.c_str());
    std::string line;
    std::getline(in, line);
    JsonDocument hdoc;
    TEST_ASSERT_FALSE(deserializeJson(hdoc, line));
    JsonVariantConst h = hdoc["header"];
    std::string cfg_json;
    serializeJson(h, cfg_json);
    SafetyConfig cfg;
    AgeCurve curve;
    std::string err;
    TEST_ASSERT_TRUE_MESSAGE(parse_config(cfg_json.c_str(), cfg, curve, err), err.c_str());

    std::vector<ReplaySensor> sensors;
    for (JsonVariantConst s : h["sensors"].as<JsonArrayConst>()) sensors.emplace_back(s.as<const char*>());
    RecFan fan;
    ReplayTach tach;
    ReplayPower pw;
    ReplayProbe ref, out;
    ReplaySms sms;
    ControllerHal hal;
    for (auto& s : sensors) hal.sensors.push_back(&s);
    hal.fans.push_back(&fan);
    hal.tach = &tach;
    hal.power = &pw;
    hal.sms = &sms;
    if (h["has_ref"].as<bool>()) hal.ref_probe = &ref;
    if (h["has_out"].as<bool>()) hal.outdoor_probe = &out;
    double age = 0;
    SafetyController ctl(h["zone"].as<int>(), cfg, curve, hal, [&](double) { return age; });

    long tick = 0, mismatches = 0;
    std::string first;
    auto bad = [&](const std::string& what) {
        if (!mismatches++) first = "tick " + std::to_string(tick) + ": " + what;
    };
    bool booted = false;
    JsonDocument d;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        d.clear();
        TEST_ASSERT_FALSE(deserializeJson(d, line));
        double now = num(d["now"]);
        age = num(d["age"]);
        if (!booted) {
            ctl.boot(now);
            booted = true;
        }
        for (JsonVariantConst m : d["msgs"].as<JsonArrayConst>()) {
            std::string kind = m[0].as<const char*>();
            double at = num(m[2]);
            if (kind == "agent") {
                JsonVariantConst c = m[1];
                ctl.on_agent_command({c["zone"].as<int>(), c["seq"].as<long>(), num(c["fan_pct"]), c["stage"].as<int>(),
                                      num(c["ttl_s"])}, at);
            } else if (kind == "manual") {
                JsonVariantConst c = m[1];
                std::optional<double> pct;
                if (!c["fan_pct"].isNull()) pct = num(c["fan_pct"]);
                ctl.on_manual_command(c["zone"].as<int>(), c["mode"].as<const char*>(), pct, c["user"].as<const char*>(), at);
            } else if (kind == "hb") {
                ctl.on_edge_heartbeat(at, m[1].as<bool>());
            } else if (kind == "ack") {
                ctl.on_alarm_ack(m[1].as<const char*>());
            }
        }
        JsonArrayConst th = d["th"].as<JsonArrayConst>();
        for (size_t i = 0; i < sensors.size(); ++i) {
            JsonVariantConst r = th[i];
            sensors[i].ok = !r.isNull();
            if (sensors[i].ok) {
                sensors[i].t = num(r[0]);
                sensors[i].rh = num(r[1]);
            }
        }
        tach.ok = !d["rpm"].isNull();
        if (tach.ok) tach.v = num(d["rpm"]);
        pw.ok = d["mains"].as<bool>();
        sms.up = d["sms_ready"].isNull() ? true : d["sms_ready"].as<bool>();
        ref.ok = !d["ref"].isNull();
        if (ref.ok) ref.v = num(d["ref"]);
        out.ok = !d["out"].isNull();
        if (out.ok) out.v = num(d["out"]);
        JsonVariantConst e = d["exp"];
        sms.results.clear();
        sms.i = 0;
        for (JsonVariantConst s : e["sms"].as<JsonArrayConst>()) sms.results.push_back(s[3].as<bool>());

        Outputs o = ctl.tick(now);

        if (std::string(mode_name(o.mode)) != e["mode"].as<const char*>()) bad(std::string("mode ") + mode_name(o.mode));
        if (!close(o.fan_pct, num(e["pct"])) || !close(fan.pct, num(e["pct"]))) bad("fan_pct " + std::to_string(o.fan_pct));
        auto opt_eq = [&](const std::optional<double>& got, JsonVariantConst want, const char* what) {
            if (want.isNull() != !got.has_value() || (got && !close(*got, num(want)))) bad(what);
        };
        opt_eq(o.t_air, e["t"], "t_air");
        opt_eq(o.rh, e["rh"], "rh");
        opt_eq(o.t_ref, e["tref"], "t_ref");
        opt_eq(o.t_out, e["tout"], "t_out");
        if (o.sensor_status != e["status"].as<const char*>()) bad("sensor_status " + o.sensor_status);
        std::vector<std::string> want;
        for (JsonVariantConst v : e["ovr"].as<JsonArrayConst>()) want.push_back(v.as<const char*>());
        if (o.overrides != want) bad("overrides");
        want.clear();
        for (JsonVariantConst v : e["alarms"].as<JsonArrayConst>()) want.push_back(v.as<const char*>());
        if (o.active_alarms != want) bad("active_alarms");
        if (o.fan_running != e["run"].as<bool>()) bad("fan_running");
        if (o.edge_link != e["link"].as<bool>()) bad("edge_link");
        JsonArrayConst tr = e["trans"].as<JsonArrayConst>();
        if (o.alarms.size() != tr.size()) {
            bad("alarm transitions count");
        } else {
            for (size_t i = 0; i < o.alarms.size(); ++i)
                if (o.alarms[i].type != tr[i][0].as<const char*>() || o.alarms[i].active != tr[i][1].as<bool>())
                    bad("alarm transition " + o.alarms[i].type);
        }
        JsonArrayConst sm = e["sms"].as<JsonArrayConst>();
        if (o.sms.size() != sm.size()) {
            bad("sms count");
        } else {
            for (size_t i = 0; i < o.sms.size(); ++i)
                if (o.sms[i].to != sm[i][0].as<const char*>() || o.sms[i].alarm != sm[i][1].as<const char*>() ||
                    o.sms[i].reason != sm[i][2].as<const char*>())
                    bad("sms " + o.sms[i].alarm);
        }
        ++tick;
    }
    std::string msg = std::to_string(mismatches) + " mismatching ticks out of " + std::to_string(tick) +
                      (mismatches ? "; first: " + first : "");
    TEST_ASSERT_TRUE_MESSAGE(tick > 0, "no ticks in the vector file");
    TEST_ASSERT_EQUAL_MESSAGE(0, mismatches, msg.c_str());
}

static fs::path vectors_dir() {
    if (const char* env = std::getenv("SPG_VECTORS_DIR")) return env;
    for (const char* p : {"test/vectors", "../test/vectors", "firmware/test/vectors"})
        if (fs::exists(p)) return p;
    return "test/vectors";
}

void setUp() {}
void tearDown() {}

int main(int, char**) {
    UNITY_BEGIN();
    fs::path dir = vectors_dir();
    std::vector<fs::path> files;
    if (fs::exists(dir))
        for (const auto& f : fs::directory_iterator(dir))
            if (f.path().extension() == ".jsonl") files.push_back(f.path());
    std::sort(files.begin(), files.end());
    if (files.empty()) {
        g_names.push_back("no_vectors_found_run_export_vectors_py");
        UnityDefaultTestRun([] { TEST_FAIL_MESSAGE("no vectors: python ../edge/tools/export_vectors.py"); },
                            g_names.back().c_str(), __LINE__);
    }
    g_names.reserve(files.size() + 1);
    for (const auto& f : files) {
        g_path = f.string();
        g_names.push_back(f.stem().string());
        UnityDefaultTestRun(replay_scenario, g_names.back().c_str(), __LINE__);
    }
    return UNITY_END();
}
