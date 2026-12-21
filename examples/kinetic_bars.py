"""Kinetic bars: one pose sequence, played by every row a beat apart. Run: uv run python examples/kinetic_bars.py

A row is seven bars that share a fixed width. In each pose one bar is wide and the rest squeeze to make room;
the poses go by with no holds, then the row lets go and rings. What makes it feel like more than that:

  delay      every row has the same expressions and a `delay` of its own, so the stagger is one number per row
  skew       each row is a group that leans 12 degrees, like an italic
  slit_scan  the frame is drawn in thin bands, higher bands a little later, so whatever moves fast shears
  ringing    a damped wave added to the widths when the row settles, starting a touch later on each bar
  polyline   the underline is a smooth path whose points sway and whose `end` draws it on
"""

from buttery import Group, Polyline, Rect, Scene, SlitScan, T, keyframes, ringing, sin, tween

ROWS, BARS = 4, 7
ROW_W, ROW_H, ROW_GAP, GAP = 6.0, 0.62, 0.12, 0.06
AMP = 2.6                  # the wide bar is (1 + AMP) times an even one
T0, STEP = 0.5, 0.36       # first move, seconds per pose
ROW_LAG = 0.16             # each row runs this far behind the one above
ORDER = [0, 4, 1, 5, 2, 6, 3]  # which bar is wide in each pose: it jumps around instead of walking along
SETTLE = T0 + (len(ORDER) + 1) * STEP

scene = Scene(duration=6.0, background="#0e0e11", slit_scan=SlitScan(delay=0.07, band=0.04))
avail = ROW_W - GAP * (BARS - 1)

for r in range(ROWS):
    bars: list[Rect] = []
    shares = []
    for i in range(BARS):
        # 1 while this bar is the wide one, 0 otherwise: up for one pose, straight back down in the next.
        beat = T0 + (ORDER.index(i) + 1) * STEP
        active = keyframes([(beat - STEP, 0), (beat, 1), (beat + STEP, 0)], ease="in_out_cubic")
        wobble = 0.35 * ringing(at=SETTLE + 0.04 * i, hz=3.2, decay=3.5)
        shares.append(1 + AMP * active + wobble)
        bars.append(Rect(f"b{r}_{i}", h=ROW_H, stroke=None, corner_radius=0.04))
        bars[-1].fill = keyframes(
            [(beat - STEP, "#e8e6e1"), (beat, "coral"), (beat + STEP, "#e8e6e1")], ease="in_out_cubic"
        )
    # The sum of the shares is needed by every bar. Parked once on an invisible object and referenced, it is
    # evaluated once per frame and written once in the JSON, instead of once per bar.
    total = Rect(f"total{r}", opacity=0, w=sum(shares[1:], shares[0]))
    for i, bar in enumerate(bars):
        bar.w = avail * shares[i] / total.ref.w  # the row keeps its width whatever the shares do
        if i == 0:
            bar.x = -ROW_W / 2 + bar.ref.w / 2
        else:
            prev = bars[i - 1]
            bar.x = prev.ref.x + prev.ref.w / 2 + GAP + bar.ref.w / 2  # each bar sits against the one before
    y = ((ROWS - 1) / 2 - r) * (ROW_H + ROW_GAP) + 0.25
    scene.add(Group(f"row{r}", y=y, skew=12, delay=r * ROW_LAG, children=[total, *bars]))

sway = [(-3 + 6 * k / 12, -1.75 + 0.09 * sin(5 * T + 0.9 * k)) for k in range(13)]
underline = Polyline("underline", points=sway, smooth=True, stroke="#4a90d9", stroke_width=0.05)
underline.end = tween(0, 1, at=0.3, dur=1.2, ease="out_expo")
scene.add(underline)

if __name__ == "__main__":
    scene.save("examples/kinetic_bars.json")
    scene.preview(T0 + 2.5 * STEP + 0.3, path="examples/kinetic_bars_preview.png")
    print(scene.render("examples/kinetic_bars.mp4"))
