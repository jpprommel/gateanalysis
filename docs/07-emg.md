# EMG: idea, not built

Surface EMG would show **when** a muscle switches on, which video and pressure cannot. Nothing here has been bought or tested. Prices were noted in November 2026.

| Path | Parts | Effort | Cost noted |
|---|---|---|---|
| **A. Wireless modules** (suggested start) | MyoWare 2.0 sensor + MyoWare Wireless Shield per muscle, gel electrodes | Snap together | About $170–190 for two muscles |
| **B. One ESP32, wired** | 4 × MyoWare 2.0 with cable shields, ADS1115 converter, LiPo battery | Some soldering, own firmware | About $260–290 for four muscles |
| **C. Ready-made** | BITalino, Shimmer3; Delsys Trigno for research | None | $200 to thousands |

**Reachable from the skin:** gastrocnemius, soleus (some crosstalk), tibialis anterior, peroneus longus. **Not reachable:** tibialis posterior and the deep toe flexors, which need fine-wire electrodes placed by a clinician. Small arch muscles are difficult.

**Rules**

- **Battery power only while electrodes are on skin.** Never connect to a laptop that is plugged into the wall.
- Never wire electrodes straight to an ESP32. The signal needs an amplifier and filter made for it.
- Shave, wipe with alcohol, and place along the muscle fibres following [SENIAM](http://www.seniam.org).
- Record a maximum voluntary contraction for each muscle every session. Without it, only timing can be compared, not strength of activation.
- Smoothed output needs 100–200 samples per second. Raw EMG needs 1000 or more and a better converter than the ESP32's.
- Sync with three heel stamps at the start and end, the same as the insole.

Start with one muscle, the inner calf, and get one clean signal before buying more.
