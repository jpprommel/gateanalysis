import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyArrowPatch, Circle, Rectangle, Polygon, FancyBboxPatch, Ellipse
import numpy as np

fig = plt.figure(figsize=(16, 15))
fig.patch.set_facecolor("white")
gs = fig.add_gridspec(2, 2, height_ratios=[1.3, 0.8], hspace=0.32, wspace=0.25, top=0.93, bottom=0.04)

def style_ax(ax, title):
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.set_aspect('equal')
    ax.axis('off')
    ax.set_title(title, fontsize=13, fontweight='bold', pad=12)

# ---------------- PANEL 1: insole top-down with sensor placement ----------------
ax1 = fig.add_subplot(gs[0,0])
style_ax(ax1, "1. INSOLE LAYOUT — where each sensor goes (right foot, top-down)")

# foot outline (rough)
foot_pts = [
    (5.0, 9.3), (6.2, 9.0), (6.7, 8.0), (6.5, 6.5), (6.6, 5.0), (6.5, 3.2),
    (6.0, 1.6), (5.0, 0.8), (4.0, 1.6), (3.5, 3.2), (3.4, 5.0), (3.5, 6.5),
    (3.3, 8.0), (3.8, 9.0),
]
foot = Polygon(foot_pts, closed=True, facecolor="#f5e3d0", edgecolor="#8a6d4f", linewidth=2, zorder=1)
ax1.add_patch(foot)
# toes hint
for tx in [4.0, 4.6, 5.2, 5.7, 6.1]:
    ax1.add_patch(Ellipse((tx, 9.1), 0.45, 0.55, facecolor="#f5e3d0", edgecolor="#8a6d4f", linewidth=1.3, zorder=1))

sensors = [
    (4.0, 9.1, "S1", "Big toe\n(hallux)", "round FSR"),
    (6.0, 7.9, "S2", "1st metatarsal\nhead", "round FSR"),
    (6.3, 7.3, "S3", "2nd-3rd\nmetatarsal", "round FSR"),
    (6.0, 6.7, "S4", "5th metatarsal\nhead (pinky side)", "round FSR"),
    (5.0, 4.8, "S5", "Midfoot / arch", "square FSR"),
    (5.0, 1.6, "S6", "Heel", "square FSR"),
]
colors = ["#e85d04","#1f6feb","#1f6feb","#1f6feb","#2a9d8f","#c9184a"]
label_ys = [9.1, 8.3, 7.1, 5.9, 4.8, 1.6]
for (x,y,tag,label,kind),c,ly in zip(sensors,colors,label_ys):
    r = 0.42 if "square" in kind else 0.3
    ax1.add_patch(Circle((x,y), r, facecolor=c, alpha=0.75, edgecolor='black', linewidth=1.3, zorder=5))
    ax1.annotate(tag, (x,y), ha='center', va='center', fontsize=9, fontweight='bold', color='white', zorder=6)
    # label offset to the right of foot, vertically spread to avoid overlap
    lx = 8.3
    ax1.annotate(f"{tag}: {label}\n({kind})", (lx, ly), ha='left', va='center', fontsize=8.3, color=c, fontweight='bold')
    ax1.plot([x+r, lx-0.15],[y,ly], color=c, lw=0.8, linestyle=':', zorder=2)

ax1.annotate("wires route along the\narch to the ankle, then\nup to the board on the\nshin/ankle strap", (2.0, 2.6), ha='center', fontsize=8, color="#555", style='italic')
ax1.annotate("6 sensors per foot\n(12 total for both feet)", (5.0, 0.1), ha='center', fontsize=9, fontweight='bold')

# ---------------- PANEL 2: circuit schematic (one channel + repeat note) ----------------
ax2 = fig.add_subplot(gs[0,1])
style_ax(ax2, "2. WIRING — one sensor channel (repeat x6 per foot)")

# 3.3V rail
ax2.plot([1.0, 9.0],[9.0,9.0], color='#c9184a', lw=2.5)
ax2.annotate("3.3V (from ESP32)", (1.0, 9.3), fontsize=9, color="#c9184a", fontweight='bold')
# GND rail
ax2.plot([1.0, 9.0],[1.0,1.0], color='#333', lw=2.5)
ax2.annotate("GND", (1.0, 0.6), fontsize=9, color="#333", fontweight='bold')

# FSR symbol (zigzag resistor box) from 3.3V down to midpoint
fx = 4.0
ax2.plot([fx, fx],[9.0, 6.5], color='black', lw=2)
fsr_box = Rectangle((fx-0.4, 5.6), 0.8, 0.9, facecolor="#ffe8d6", edgecolor='black', lw=1.5, zorder=5)
ax2.add_patch(fsr_box)
ax2.annotate("FSR", (fx, 6.05), ha='center', va='center', fontsize=9, fontweight='bold', zorder=6)
ax2.annotate("(variable R)", (fx + 0.55, 6.05), ha='left', va='center', fontsize=9,
             fontweight='bold', zorder=6)
ax2.plot([fx, fx],[5.6, 5.0], color='black', lw=2)

midpoint = (fx, 5.0)
ax2.add_patch(Circle(midpoint, 0.07, facecolor='#e85d04', edgecolor='black', zorder=6))
ax2.annotate("to ESP32\nADC pin", (fx+1.9, 5.0), ha='left', va='center', fontsize=8.6, color="#e85d04", fontweight='bold')
ax2.annotate("(analog input,\nreads voltage here)", (fx+1.9, 4.5), ha='left', va='center', fontsize=7.5, color="#777")
arrow = FancyArrowPatch(midpoint, (fx+1.6, 5.0), arrowstyle='-|>', mutation_scale=14, color="#e85d04", lw=1.6, zorder=6)
ax2.add_patch(arrow)

# fixed resistor from midpoint to GND
ax2.plot([fx, fx],[5.0, 4.0], color='black', lw=2)
res_box = Rectangle((fx-0.35, 3.1), 0.7, 0.9, facecolor="#dfe7f3", edgecolor='black', lw=1.5, zorder=5, hatch='////')
ax2.add_patch(res_box)
ax2.annotate("10 k\u03a9 resistor\n(fixed)", (fx + 0.55, 3.55), ha='left', va='center',
             fontsize=9, fontweight='bold', zorder=6)
ax2.plot([fx, fx],[3.1, 1.0], color='black', lw=2)

ax2.annotate("More force on FSR -> lower FSR resistance\n-> higher voltage at the midpoint -> higher ADC reading", (5.6, 7.6), ha='left', fontsize=8.3, color="#444")
ax2.annotate("Repeat this exact divider for all 6 sensors,\neach going to a DIFFERENT ESP32 ADC1 pin\n(GPIO36, 39, 34, 35, 32, 33 - in that order)", (5.6, 2.0), ha='left', fontsize=8.6, color="#1f6feb", fontweight='bold')

# ---------------- PANEL 3: difficulty / no-solder vs solder path ----------------
ax3 = fig.add_subplot(gs[1,:])
ax3.axis('off')
ax3.set_xlim(0,10); ax3.set_ylim(0,10)
box = FancyBboxPatch((0.15,0.2), 9.7, 9.5, boxstyle="round,pad=0.08", facecolor="#f7f7f9", edgecolor="#999", linewidth=1.2)
ax3.add_patch(box)
ax3.annotate("3. HOW HARD IS THIS, REALLY? (first electronics project difficulty)", (5.0, 9.3), ha='center', fontsize=13, fontweight='bold')

ax3.annotate("Overall: beginner-friendly. THIS BUILD IS 100% NO-SOLDER — no iron, no solder, no soldering kit required.", (5.0, 8.5), ha='center', fontsize=9.5, style='italic', color="#444")

col_a = [
    ("OPTION A: NO-SOLDER  <- THIS BUILD", "#2a9d8f", True),
    ("• FSRs plug into a breadboard or", False, False),
    ("   screw-terminal breakout — no iron needed", False, False),
    ("• Use alligator clips or breadboard jumpers", False, False),
    ("   for all connections", False, False),
    ("• Fully reversible if you make a mistake", False, False),
    ("• Tools: none beyond a small screwdriver", False, False),
    ("• Downside: bulkier, less durable for", False, False),
    ("   repeated walking/flexing", False, False),
]
col_b = [
    ("OPTION B: SOLDERING — NOT PART OF", "#c9184a", True),
    ("THIS BUILD (possible future upgrade)", "#c9184a", True),
    ("• Nothing below is needed to finish the", False, False),
    ("   insoles — skip this column entirely", False, False),
    ("• Solder resistors + wire leads onto a", False, False),
    ("   small perfboard (NOT onto the FSR tabs", False, False),
    ("   themselves — those melt easily)", False, False),
    ("• Would need: iron + solder + helping-", False, False),
    ("   hands clamp (~$25-40 kit, not bought)", False, False),
    ("• Only worth it much later, for a flatter", False, False),
    ("   permanent in-shoe version", False, False),
]
col_c = [
    ("REALISTIC TIME & DIFFICULTY", "#1f6feb", True),
    ("• Ordering parts: 10 min", False, False),
    ("• Soldering practice: NOT NEEDED", False, False),
    ("   (no-solder build)", False, False),
    ("• Wiring one foot (6 channels): 2-4 hrs", False, False),
    ("• Flashing example firmware to ESP32:", False, False),
    ("   30-60 min (mostly software, well", False, False),
    ("   documented, copy-paste friendly)", False, False),
    ("• Calibration + insole mounting: 1-2 hrs", False, False),
    ("• Total: a focused weekend project", False, False),
]

for i,(line,color,bold) in enumerate(col_a):
    ax3.annotate(line, (0.5, 7.7-i*0.56), fontsize=9.2, fontweight='bold' if bold else 'normal', color=color if bold else "#222")
for i,(line,color,bold) in enumerate(col_b):
    ax3.annotate(line, (3.8, 7.7-i*0.56), fontsize=9.2, fontweight='bold' if bold else 'normal', color=color if bold else "#222")
for i,(line,color,bold) in enumerate(col_c):
    ax3.annotate(line, (7.1, 7.7-i*0.56), fontsize=9.2, fontweight='bold' if bold else 'normal', color=color if bold else "#222")

ax3.annotate("Build path: Option A (no-solder) is the whole project — it is what the manual, the parts list and the firmware all assume.\nOption B is listed only so you know a durable soldered version exists later; you do not need it, and no soldering kit was bought.",
             (5.0, 0.8), ha='center', fontsize=9, color="#333", fontweight='bold')

fig.suptitle("DIY Pressure-Sensing Insole — Build Schematic & Difficulty", fontsize=17, fontweight='bold', y=0.985)

out = "03_insole_build_schematic.png"
fig.savefig(out, dpi=160, bbox_inches='tight', facecolor='white')
print("saved", out)
