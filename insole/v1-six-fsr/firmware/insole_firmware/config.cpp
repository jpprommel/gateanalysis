#include "config.h"

// Channel order is ALWAYS [hallux, met1, met23, met5, midfoot, heel].
// These two arrays MUST stay index-aligned with each other and with every
// `mv` array we transmit. See PROTOCOL.md section 2.
//
// All six are ADC1 pins. ADC2 is unusable while WiFi is active.
const uint8_t kChannelGpio[kChannelCount] = {
    36,  // ch0 hallux   -- printed "36", 3rd pin down the left column -- input only
    39,  // ch1 met1     -- printed "39", 4th pin down the left column -- input only
    34,  // ch2 met23    -- printed 34            -- input only, no pull-ups
    35,  // ch3 met5     -- printed 35            -- input only, no pull-ups
    32,  // ch4 midfoot  -- printed 32
    33   // ch5 heel     -- printed 33
};

const char* const kChannelNames[kChannelCount] = {
    "hallux", "met1", "met23", "met5", "midfoot", "heel"
};
