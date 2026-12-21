# Python

The Python API is sugar over the same pydantic models that define the [JSON format](scenes.md). Anything you
build here can be saved as JSON and vice versa.

```python
from buttery import *

dot = Circle("dot", r=0.3, fill="coral")
dot.x = tween(-3, 3, at=0, dur=1.5, ease="out_cubic")
dot.y = 0.2 * sin(6 * T)

ring = Circle("ring", fill=None, stroke="white")
ring.x = dot.ref.x
ring.r = dot.ref.r + 0.5

scene = Scene(duration=3).add(dot, ring, Text("label", content="Hello", y=-1.6))
scene.state(1.0)                       # plain data
scene.preview(1.0, path="p.png")       # quick low-res PNG
scene.render("out.mp4")                # motion blur, all cores, ffmpeg
scene.save("scene.json")               # the same thing as JSON
```

## Objects

The first positional argument is the `id`. Every other property is a keyword, and every animatable property
can also be assigned after construction.

```python
Circle("dot", x=0, y=0, r=0.5, fill="white", stroke=None, stroke_width=0.05, opacity=1)
Rect("box", x=0, y=0, w=1, h=1, corner_radius=0, rotation=0, fill="white")
Line("edge", x1=-1, y1=0, x2=1, y2=0, stroke="white", stroke_width=0.05)
Polyline("wave", points=[(-3, 0), (0, sin(3 * T)), (3, 0)], smooth=True, closed=False, fill=None, start=0, end=1)
Text("label", content="Hello", x=0, y=0, size=0.5, fill="white", align="center", max_width=None)
Code("fn", content="def f(x):\n    return x + 1", size=0.34, theme="default", spans=[...])
Group("tree", x=0, y=0, rotation=0, scale=1, scale_x=1, scale_y=1, skew=0, children=[...])
```

Every object also takes `delay=` in seconds: its expressions see `t - delay`, and delays add up through groups.
`Group("row3", delay=0.45, children=[...])` plays the same motion as the other rows, 0.45 s later.

The [Scenes](scenes.md#primitives) page lists every property of every type. Ids are global, including inside
groups, and errors quote them.

## Expressions

Any numeric property accepts a number or an expression in terms of time. `T` is scene time in seconds.
Python operators on `T`, on references, and on other expressions build a tree; nothing is evaluated until
`state(t)`.

```python
dot.y = 0.2 * sin(6 * T)
dot.r = 0.3 + 0.05 * sin(tau * T)
box.rotation = 8 * noise(2 * T)
ball.y = -0.5 + 0.9 * abs(sin(4 * T))
```

Available functions: `sin cos abs exp pow_ min_ max_ clamp smoothstep noise`. `min_`, `max_` and `pow_` have
trailing underscores so they do not shadow the builtins; the JSON ops are `min`, `max` and `pow`. The `**`
operator builds a `pow` too: `T ** 2`.

`ringing(at, hz, decay)` is a damped wave that starts at time `at`: `exp(-decay * s) * sin(tau * hz * s)` with
`s` the seconds since `at`, and zero before it. Scale it and add it to something that has just arrived. It is
sugar: the JSON holds plain ops.

```python
box.w = tween(1, 2, at=1, dur=0.15, ease="out_quad") + 0.2 * ringing(at=1.15, hz=3, decay=4)
```

## Tweens and keyframes

`tween` goes from one value to another starting at `at` over `dur` seconds. `keyframes` takes several keys.
Both hold the first value before their first key and the last value after their last key.

```python
dot.x = tween(-3, 3, at=0.5, dur=1.5, ease="out_cubic")
dot.x = keyframes([(0, -3), (1, 0), (2, 0), (3, 3)], ease="in_out_cubic")
dot.x = keyframes({0: -3, 1: 0, 2: 0, 3: 3})
```

Eases: `linear in_quad out_quad in_out_quad in_cubic out_cubic in_out_cubic in_quint out_quint in_out_quint in_expo out_expo in_out_expo in_out_sine out_back spring`.

An ease can also be a cubic bezier, as four numbers with the meaning of CSS `cubic-bezier()`, and a key can
carry its own ease for the segment that arrives at it:

```python
dot.x = tween(-3, 3, at=0.5, dur=1.5, ease=(0.25, 0.1, 0.25, 1.0))
dot.x = keyframes([(0.5, 0), (1.8, -2, "out_cubic"), (1.95, 0, "out_quad")])   # slow pull, fast release
```

Colors tween too. `fill` and `stroke` accept a color, `None`, or a tween between colors:

```python
dot.fill = tween("#4a90d9", "coral", at=1, dur=0.5, ease="in_out_quad")
```

## References

`obj.prop` reads the stored expression. `obj.ref.prop` makes a *reference* to it that another object can
use. The spec's `dot.r + 0.5` became `dot.ref.r + 0.5` because a plain attribute read cannot be both a
value and a reference.

```python
ring.x = dot.ref.x
ring.r = dot.ref.r + 0.5
shadow.x = ball.ref.x - 0.3
```

References form a dependency graph. Validation rejects cycles and references to properties that do not
exist or are not numeric.

## Scene

```python
scene = Scene(duration=5, fps=60, size=(1920, 1080), background="#111111", view_width=8)
scene.slit_scan = SlitScan(delay=0.07, band=0.04)   # optional: each band of the frame at its own time
scene.add(a, b, c)          # returns the scene, so it chains
scene.check()               # list of SceneError, empty when the scene is valid
scene.state(t)              # {"t": t, "objects": [...]} with every property resolved
scene.preview(t, scale=0.25, path="p.png")
scene.render("out.mp4", motion_blur=True, samples=8, shutter=0.5, workers=None)
scene.render("frames/")     # PNG sequence, no ffmpeg needed
scene.save("scene.json")
Scene.load("scene.json")
scene.find("dot")           # look an object up by id, including inside groups
```

Coordinates are world units with the origin at the center and y up. The frame is `view_width` units wide,
so by default x runs from -4 to 4 and at 16:9 y runs from -2.25 to 2.25.

## Code blocks

A `Code` object lays its characters on a fixed grid, so `code.width` and `code.height` are known without
rendering:

```python
code = Code("fn", content=SRC, size=0.34, theme="default")
code.x = -code.width / 2
code.y = code.height / 2
```

Spans select part of the snippet and give it their own animatable `fill`, `background`, and `opacity`:

```python
Span("kw", token="return", fill="coral")
Span("arg", token="x", nth=-1, background="#2b2b3d")
Span("l1", line=1, opacity=tween(0, 1, at=0.5, dur=0.5))
Span("call", line=2, chars=(11, 16), fill="#e0a54a")
```

See [Scenes](scenes.md#code) for the selector rules.

## Errors

Structural problems (unknown fields, wrong arity, bad colors) raise pydantic's `ValidationError` at construction.
Semantic problems (duplicate ids, unresolved references, cycles, tween key kinds) are found by `scene.check()`,
which returns a list of `SceneError` objects with the same `path`, `message`, `object`, `property`, and `t`
fields the CLI prints. Loading a scene from JSON runs both kinds of check. `EvalError` and `RenderError`
cover evaluation and rasterization.
