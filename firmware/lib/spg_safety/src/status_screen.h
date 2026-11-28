// What the 20x2 status LCD shows (docs/wiring/pilot_wiring.html, "The status screen"). Pure text
// formatting from the controller's outputs, so it runs and is tested natively; the I2C driver in
// src/drivers.cpp only writes the two lines. The screen is display only: nothing here feeds back into
// the safety loop.
//
//  * no alarm: four pages in turn, page_s each -- climate, fan, battery and SMS, link to the Pi
//  * any active alarm: the rotation is replaced by one page per active alarm, "!! <alarm name>"
//    over the two numbers that matter for it
#pragma once

#include <optional>
#include <string>
#include <vector>

#include "safety.h"

namespace spg {

constexpr size_t kLcdCols = 20;

// Facts the controller outputs do not carry.
struct ScreenExtras {
    bool time_synced = false;   // wall clock from the edge heartbeat: without it the age is unknown
    bool sms_enabled = false;   // at least one SMS recipient flashed
};

struct ScreenLines {
    std::string l1, l2;   // always exactly kLcdCols characters, plain ASCII
};

// Pads or cuts to the screen width.
std::string fit_line(const std::string& s);

class StatusScreen {
public:
    explicit StatusScreen(double page_s = 4.0) : page_s_(page_s) {}

    // Call once per controller tick, with that tick's outputs: remembers when an SMS last left.
    void on_tick(const Outputs& o, double now);

    // The two lines to show at `now`. `o` is nullptr before the first tick.
    ScreenLines render(const Outputs* o, const ScreenExtras& x, double now) const;

private:
    ScreenLines page(int n, const Outputs& o, const ScreenExtras& x, double now) const;
    ScreenLines alarm_page(const std::string& name, const Outputs& o, const ScreenExtras& x, double now) const;
    std::string sms_state(const Outputs& o, const ScreenExtras& x, double now) const;

    double page_s_;
    std::optional<double> last_sms_;
};

}  // namespace spg
