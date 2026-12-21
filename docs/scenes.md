# Scenes

A scene is JSON. The Python API builds the same models, so everything on this page applies to both. `buttery
schema` prints the full JSON schema, generated from the pydantic models with `Scene.model_json_schema()`.

```json
{
  "duration": 5, "fps": 60, "size": [1920, 1080], "background": "#111111", "view_width": 8,
  "objects": [
    {"id": "dot", "type": "circle", "r": 0.3, "fill": "coral",
     "x": {"op": "tween", "keys": [[0, -3], [1.5, 3]], "ease": "out_cubic"},
     "y": "0.2 * sin(6*t)"},
    {"id": "ring", "type": "circle", "fill": null, "stroke": "white", "x": "dot.x", "r": "dot.r + 0.5"},
    {"id": "label", "type": "text", "content": "Hello", "y": -1.6, "size": 0.4, "fill": "#dddddd"}
  ]
}
```

Only `duration` is required. The defaults are 60 fps, 1920×1080, a near-black background, and a view 8 units
wide.

## Coordinates

World units, origin at the center, **y up**. The frame is `view_width` units wide, so with the default of 8,
x runs from -4 to 4 and at 16:9 y runs from -2.25 to 2.25. `size` and `view_width` are the only link between
world units and pixels, and they live on the scene, not on the objects. Angles are degrees, counter-clockwise.
Colors are hex (`#ff7f50`) or CSS names (`coral`).

## Primitives

Every object needs a unique `id` (global, including inside groups) and accepts `opacity` and a static
[`delay`](#delay). Properties marked *static* are plain values; every other property is animatable and accepts
an [expression](#expressions).

| type   | properties |
|--------|-----------|
| circle | `x y r fill stroke stroke_width` |
| rect   | `x y w h corner_radius rotation fill stroke stroke_width` (`x`, `y` is the center) |
| line   | `x1 y1 x2 y2 stroke stroke_width` |
| polyline | `points fill stroke stroke_width start end` · static: `closed smooth`. A path through `points`, a list of `[x, y]` pairs. |
| text   | `x y size fill` · static: `content font align max_width line_height`. Newlines in `content` start new lines; `max_width` wraps at words. |
| code   | `x y size fill` · static: `content font char_width line_height theme spans`. A monospace block with its top-left at (`x`, `y`) on a fixed grid. |
| span   | only inside `code.spans`: `fill background opacity` · static selectors: `line token nth chars` |
| group  | `x y rotation scale scale_x scale_y skew children`. Children are transformed with the group; their ids are still global. |

`fill` and `stroke` accept a color, `null` (not drawn), or a tween between colors.

### Polyline

```json
{"id": "wave", "type": "polyline", "smooth": true, "stroke": "#4a90d9",
 "points": [[-3, 0], [-1, "0.5 * sin(3*t)"], [1, "dot.y"], [3, 0]],
 "end": {"op": "tween", "keys": [[0.3, 0], [1.5, 1]], "ease": "out_expo"}}
```

- Each coordinate of each point is its own expression, so the shape itself animates and can follow other
  objects. A polyline needs at least two points.
- Stroked and open by default (`fill` is `null`). `closed` joins the last point to the first; with a `fill`
  that is a polygon.
- `smooth` runs a curve through the points (Catmull-Rom) instead of straight segments.
- `start` and `end` trim the stroke to that part of its length, 0 to 1. Tweening `end` from 0 to 1 draws the
  line on. The fill is not trimmed.
- `points` resolves to a list of `[x, y]` numbers in `state`. It cannot be referenced from another object;
  reference the things the points are built from instead.

### Group transforms

`scale` is uniform. `scale_x` and `scale_y` multiply it per axis, and `skew` leans the children to the right
by that many degrees (`x += y * tan(skew)`), like an italic. Children are scaled first, then skewed, then
rotated, then moved. The per-axis scales and the skew distort strokes and corner radii as well; `scale` on its
own does not change their proportions.

### Delay

`delay` is a static number of seconds on any object. The object's expressions see `t - delay`, so it plays
the same motion later (or earlier, if negative). Delays add up through groups, and from a code block to its
spans. Give five rows the same tweens and `delay` 0, 0.15, 0.3, ... and they play one after another. A
reference still reads the value the other object has now: `"x": "lead.x"` follows `lead` wherever its own
delay has put it.

## Expressions

Any numeric property accepts:

| form | example |
|------|---------|
| a number | `1.5` |
| time | `"t"` |
| a reference to another object's property | `"dot.x"` |
| a shorthand string | `"0.2 * sin(6*t)"`, `"dot.r + 0.5"` |
| an op node | `{"op": "mul", "args": [0.2, {"op": "sin", "args": [{"op": "mul", "args": [6, "t"]}]}]}` |
| a tween | `{"op": "tween", "keys": [[0, -3], [1.5, 3]], "ease": "out_cubic"}` |

Shorthand strings are parsed into the same op tree, never `eval`ed. The parser knows `pi` and `tau`.

**Ops**: `add sub mul div neg sin cos abs exp pow min max clamp smoothstep noise`.

- `clamp(x, lo, hi)` and `smoothstep(edge0, edge1, x)` follow the GLSL conventions.
- `noise(x)` is smooth 1D noise in roughly -1..1; a second argument, `noise(x, 3)`, picks a different
  channel so two objects do not wobble in sync.
- `exp(x)` and `pow(x, y)` are for decay and for curves of your own: `exp(-4 * s) * sin(tau * 3 * s)` is a
  ring that dies away. `pow` of a negative base with a fractional exponent is an evaluation error.

**Tween**: `{"op": "tween", "keys": [[t, v], ...], "ease": "..."}`. Keys are sorted by time. The value holds
at the first key before it and at the last key after it, so a tween is also a way to say "hold, then go".
Color properties tween between colors: `"keys": [[1, "#4a90d9"], [1.5, "coral"]]`.

**Eases**: `linear in_quad out_quad in_out_quad in_cubic out_cubic in_out_cubic in_quint out_quint in_out_quint in_expo out_expo in_out_expo in_out_sine out_back spring`.

- `out_back` overshoots about 10% once and settles; `spring` rings a few times. The `quint` and `expo` families
  are sharper versions of `cubic`: more of the travel in less of the time.
- `"ease": [x1, y1, x2, y2]` is a cubic bezier with the same meaning as CSS `cubic-bezier()`: a curve from
  (0, 0) to (1, 1) with those two control points. `x1` and `x2` must be between 0 and 1; `y` may go outside to
  overshoot.
- A key can carry its own ease as a third item, `[t, v, ease]`. It shapes the segment that arrives at that
  key; the other segments use the tween's `ease`. A slow pull and a fast release in one tween:
  `"keys": [[0.5, 0], [1.8, -2, "out_cubic"], [1.95, 0, "out_quad"]]`.

References form a dependency graph across objects. A ring can follow a dot with `"x": "dot.x"`, and an edge
can join two nodes with `"x1": "a.x", "y1": "a.y", "x2": "b.x", "y2": "b.y"`. Only numeric properties can be
referenced, and cycles are rejected at validation.

## Code

A `code` object is a monospace block anchored at its top-left (`x`, `y`); `size` is the font size. Characters
sit on a fixed grid, column `c` of row `r` at `(x + c*char_width*size, y - r*line_height*size)` (defaults 0.6
and 1.4), so layout never depends on the font. Use spaces, not tabs. `theme: "default"` syntax-highlights
Python; a mapping from token kind to color (`keyword`, `name`, `builtin`, `string`, `number`, `comment`) is a
custom theme.

Parts of the snippet are selected with `spans`, each with an `id` and animatable `fill`, `background`, and
`opacity`:

```json
{"id": "fn", "type": "code", "size": 0.34, "theme": "default", "content": "def f(x):\n    return x + 1",
 "spans": [
   {"id": "kw",   "token": "return", "fill": "coral"},
   {"id": "arg",  "token": "x", "nth": -1, "background": "#2b2b3d"},
   {"id": "l1",   "line": 1, "opacity": {"op": "tween", "keys": [[0.5, 0], [1, 1]]}},
   {"id": "call", "line": 2, "chars": [11, 16], "fill": "#e0a54a"}
 ]}
```

- `line: n` (1-based) selects a whole line.
- `token: "x"` selects the nth Python token with exactly that text (`nth` from 0, negative from the end).
  Add `line` to search only that line. Only `token` needs the content to be valid Python.
- `chars: [a, b]` is a half-open range of offsets into the snippet, or of columns when `line` is given.
- Span `opacity` multiplies the block's, `fill` replaces it, and `background` paints the cells. Later spans win
  where fills overlap.
- `buttery state` shows each span's resolved `start` and `end`, so you can check what a selector picked.

## Validation

Two layers, both run by `buttery validate` and by loading a scene in Python:

- **Structural**, from pydantic: unknown fields are rejected, op arity is checked, colors must parse, ids must
  be well formed.
- **Semantic**: ids are unique across the whole scene, references resolve to numeric animatable properties,
  there are no dependency cycles, and tween keys match the property kind (numbers for numeric properties,
  colors for `fill` and `stroke`).

Errors are objects, not stack traces:

```json
{"ok": false, "errors": [
  {"path": "objects[1].x", "message": "reference 'dott.x': no object with id 'dott'",
   "object": "ring", "property": "x", "t": null}
]}
```

## Evaluation and rendering

- Each expression is compiled to a closure once. `state(t)` walks the objects in dependency order and never
  mutates the scene, so every frame is independent.
- Motion blur samples `samples` sub-frames spread across `shutter` × the frame interval and averages them.
  The default, 8 samples at 0.5, is a 180° shutter.
- Frames render in parallel on every core and stream to ffmpeg for `.mp4` and `.mov`, or to a directory as
  numbered PNGs.

### Slit-scan

```json
{"duration": 5, "slit_scan": {"delay": 0.07, "band": 0.04}, "objects": [...]}
```

`slit_scan` on the scene cuts the frame into thin bands and draws each band at its own time. A band at
coordinate `c` along `axis` shows the scene at `t - delay * (c - origin)`. Anything that holds still looks
the same; anything that moves is sheared along the bands by its speed times the lag, which is the classic
slit-scan look for kinetic type. Because the scene is a pure function of time this is exact, not a post
effect, and it composes with motion blur.

| field | default | meaning |
|-------|---------|---------|
| `delay` | required | seconds of lag per world unit along the axis. Positive: higher bands (or bands further right) lag. Negative: they lead. |
| `axis` | `"y"` | `"y"` stacks horizontal bands bottom to top; `"x"` gives vertical bands, left to right. |
| `origin` | `0` | the coordinate of the band that is drawn at exactly `t`. |
| `mirror` | `false` | lag grows with the distance from `origin` in both directions, so the band at `origin` leads and motion bends into a chevron. |
| `band` | `0.05` | band thickness in world units (never less than one pixel). |

`state` is not affected: it still returns the scene at one time. Render time grows with the number of bands,
since each is its own evaluation and draw.

## Recipes

Values are numeric properties unless noted.

- **Fade in at 0.5 s over 0.4 s**: `"opacity": {"op": "tween", "keys": [[0.5, 0], [0.9, 1]], "ease": "out_quad"}`
- **Enter from the left, settle with overshoot**: `"x": {"op": "tween", "keys": [[0.2, -5], [1.0, -1.5]], "ease": "spring"}`
- **Stagger**: the same tween on several objects, each with `"delay"` 0.15 s more than the one before.
- **Pull back, let go, ring**: one tween with per-key eases for the pull and the snap, plus a damped wave
  from the moment it lands, the two joined by an `add` node:
  `{"op": "add", "args": [{"op": "tween", "keys": [[0.5, 0], [1.8, -2, "out_cubic"], [1.95, 0, "out_quad"]]}, "0.3 * exp(-4 * max(t - 1.95, 0)) * sin(tau * 3 * max(t - 1.95, 0))"]}`.
  In Python: `keyframes([...]) + 0.3 * ringing(at=1.95, hz=3, decay=4)`.
- **Draw a line on**: a `polyline` with `"end": {"op": "tween", "keys": [[0.3, 0], [1.5, 1]], "ease": "out_expo"}`.
- **Share a value**: when many properties need the same expression (a sum, a progress value), put it on an
  invisible object, `{"id": "total", "type": "rect", "opacity": 0, "w": ...}`, and reference `total.w`. It is
  evaluated once per frame and written once.
- **Keep a row's width while its parts change**: give each part a share, park the sum as above, and set
  `w = row_width * share / total.w`; chain positions with `x = prev.x + prev.w/2 + gap + w/2`. See
  [`examples/kinetic_bars.py`](https://github.com/fletchgraham/buttery/blob/main/examples/kinetic_bars.py).
- **Hold then go**: `"keys": [[0, 0], [1.2, 0], [2, 3]]`.
- **Multi-stage path**: `"keys": [[0, -3], [1, 0], [2, 0], [3, 3]]` (the flat segment holds).
- **Bounce (continuous)**: `"y": "-0.5 + 0.9 * abs(sin(4*t))"`
- **Squash on landing** (rect): `"h": "0.8 - 0.3 * smoothstep(0.9, 1.0, abs(cos(4*t)))"`
- **Pulse**: `"r": "0.3 + 0.05 * sin(tau * t)"`
- **Wobble**: `"rotation": "8 * noise(2*t)"`; decorrelate a second object with `noise(2*t, 3)`.
- **Orbit**: put children on a `group` and set `"rotation": "90*t"` on the group.
- **Follow**: `"x": "ball.x"`, or lag it: `"x": "ball.x - 0.3"`.
- **Color change**: `"fill": {"op": "tween", "keys": [[1, "#4a90d9"], [1.5, "coral"]], "ease": "in_out_quad"}`
- **Realistic bounce**: sum parabola windows that are zero outside their interval, each arc
  `4*h*u*(1-u)` with `u = clamp((t - start)/dur, 0, 1)`, and decay `h` and `dur` per bounce. See
  [`examples/squash_bounce.py`](https://github.com/fletchgraham/buttery/blob/main/examples/squash_bounce.py).

## Taste

- Ease almost everything. `out_cubic` for arrivals, `in_out_cubic` for point-to-point, `spring` sparingly.
- Match the ease to the length of the move. Short pose-to-pose moves (0.3 to 0.5 s) take `in_out_cubic`; a long
  push (1 to 1.5 s) reads better with the gentler `in_out_quad` or `in_out_sine`, with rests of only 0.1 to
  0.2 s between pushes.
- Pose-to-pose with no holds feels energetic; a hold on every pose feels mechanical. Let the wide or bright
  thing jump around rather than walk to its neighbour.
- Stagger rows 0.15 to 0.2 s apart. For a wave that travels along a row, 0.03 to 0.04 s per item.
- Pull and release: a slow pull (1 to 1.5 s, `out_cubic`), a pause of about 0.1 s at full tension, a snap of
  0.12 to 0.15 s, then a ring of about 3 Hz that dies over 1 to 1.5 s at 10 to 15% of the travel.
- Slit-scan: 0.1 to 0.2 s of lag across the height of the moving thing is plenty. The shear is speed times
  lag, so a fast move with a large lag tears the shape apart. When one band shifts further than a stroke is
  wide, thin lines break into dashes: use a thinner `band` or a thicker stroke.
- Leave air: start motion at 0.3 to 0.5 s, finish 0.5 s before the end.
- Motion blur is on by default. Fast crosses of the frame in under 0.5 s read well because of it.
- Stroke widths around 0.03 to 0.06 units; text size 0.35 to 0.5 for labels, up to 0.8 for titles.
- A dark background (`#0e0e11`, `#111111`) with one warm accent (`coral`) and one cool (`#4a90d9`) is a safe
  palette.
- Keep ids short and meaningful (`ball`, `shadow`, `title`); errors quote them.
