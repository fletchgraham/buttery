# How v1 was written

Order of work, bottom up. Each step was smoke-tested before the next.

1. **Read the spec, check the toolchain.** uv, Python 3.13, ffmpeg, and whether skia-python has a macOS arm64 wheel. Spun up a scratch venv and drew one circle with skia to confirm array export and PNG encoding. Discovered the MCP SDK is 2.x (`MCPServer`, not `FastMCP`).

2. **Scaffold.** `pyproject.toml` (hatchling, `src/` layout, `animator` console script), `.python-version`, `.gitignore`, `uv sync`.

3. **Leaf modules, no dependencies.**
   - `color.py`: hex and CSS-name parsing, lerp, hex output, a pydantic `Color` type.
   - `easing.py`: the seven easing curves.
   - `ops.py`: numeric implementations and arity table for the op vocabulary, including the 1D value noise.

4. **Expression AST** (`expr.py`). `Ref`, `Op`, `Tween` as pydantic models with a shared operator-overloading mixin so `0.2 * sin(6 * T)` builds the same tree as the JSON. `Expr` is a discriminated union with a before-validator that parses strings. Sugar functions (`T`, `sin`, `tween`, `keyframes`, ...) and `deps()`.

5. **Shorthand parser** (`parse.py`). Tokenizer plus recursive descent for `+ - * /`, unary minus, calls, `pi`/`tau`, references. Folds constant sub-expressions.
   *Smoke test here:* Python vs JSON trees equal, parse errors readable. Hit and fixed a forward-ref problem by defining `Expr` after the node classes.

6. **Objects and scene.**
   - `errors.py`: `SceneError` (path, message, object, property, t) and conversion of pydantic errors into that shape.
   - `objects.py`: `Circle Rect Line Text Group`, positional `id`, `obj.ref.prop` proxy, `animatable()` introspection via a `Kind` marker in the annotations.
   - `evaluate.py`: compile each expression to a closure, topological order, `CompiledScene.state(t)`.
   - `scene.py`: `Scene` model, `check()` for ids / references / cycles / tween kinds, JSON load and save, `state()`.
   *Smoke test here:* state at t, JSON round trip, every error class.

7. **Renderer** (`render.py`). Skia rasterizer in world units with y up, fill/stroke paints, cap-height-centered text, group transforms, sub-frame motion blur, PNG encode, parallel render with a process pool, ffmpeg for mp4. Looked at a preview and a blurred frame to confirm orientation and blur.

8. **Agent surface.** `tools.py` (four functions, JSON in and out, all exceptions caught into structured errors), `cli.py`, `mcp_server.py`. Ran a full mp4 render from the CLI and listed tools through the MCP server in-process.

9. **Tests** (`tests/`): expressions and parser, scene validation and evaluation, rendering and tools. Fixed the deprecated default typeface with a font fallback chain.

10. **Examples, skill, README.** `examples/bounce.py`, `examples/launch_demo.json`, `skill/SKILL.md` and `reference.md`, this file.

- **Renamed to `buttery`** (2026-09-07). Package dir, pyproject name/script, imports, CLI, skill, README, examples, tests. The `animator` references above are historical.

- **Code blocks** (2026-09-08). `code` primitive plus `span` children (`objects.py`), selection logic in
  `code.py`. Decisions: glyphs sit on a fixed grid (0.6 x size per column) rather than measured advances, so
  a selection is a run of cells and geometry is known without a renderer; every selector (line, Python
  token, character range) resolves to one canonical `[start, end)` range, which is all the evaluator and
  renderer see; span opacity multiplies like a group's so a per-line reveal and a later highlight compose.
  Syntax highlighting is a later step on top of `code.python_tokens` (each token already carries a kind).
- **Syntax highlighting** (2026-09-08). `theme` on `code`: a built-in name or a token-kind -> color mapping
  (`code.THEMES`, `theme_colors`). Applied in the renderer as one more fill layer between the block's `fill` and
  its spans, so nothing else changed: no new objects, no JSON growth, spans still win. Validation checks the
  theme name structurally and that the snippet tokenizes semantically (`objects[i].theme`).
- **Syntax theme example** (2026-09-09). `examples/syntax_theme.py`: one block with a custom theme that colors
  all six kinds, a legend that reads each kind's color off the same mapping, and a per-kind beat that pulses
  every token of that kind (one `chars` span per token from `python_tokens`).
- **Motion toolkit** (2026-12-21). What a kinetic type study needed that buttery did not have, after building
  it on top of buttery with a custom rasterizer. Decisions:
  - *Easing*: more named curves (`in_cubic`, the `quint` and `expo` families, `in_out_sine`, `out_back`), a
    cubic bezier as `[x1, y1, x2, y2]`, and an optional third item on a key for the ease of the segment that
    arrives at it. Per-key eases exist because a pull and its release are one motion with two characters, and
    two tweens added together is a poor way to write that.
  - *`exp` and `pow`*: a damped oscillation needs a decay, and faking it with `(1 - p)^3` from an `out_cubic`
    tween works but is not something an agent would find. `ringing()` is Python sugar over plain ops, so the
    op vocabulary grows by two, not three.
  - *`delay`*: static, on every object, inherited by adding. It is applied in `CompiledScene.env` by setting
    `env["t"]` per node, so compiled closures are unchanged. A ref still reads the other object's value, not
    its time. Static on purpose: an animated delay is a time remap, which is a different feature.
  - *`polyline`*: as planned in the charts notes (points as expression pairs, `start`/`end` trim through
    skia's `TrimPathEffect`, `smooth` as Catmull-Rom cubics), plus `closed` and `fill` so it doubles as a
    polygon. `points` is the first list-valued property: kind `"points"`, one evaluator node returning nested
    lists, `iter_nodes` walks into lists so dependencies and validation come for free. Not referenceable.
  - *Group `skew`, `scale_x`, `scale_y`*: a canvas transform, so unlike the planned axes they do distort
    strokes. Order is scale, skew, rotate, translate.
  - *`slit_scan`*: a scene-level render effect, one clipped draw per band at `t - delay * distance`. It lives
    in `Rasterizer.draw`, which now delegates the actual drawing to `_draw_state(t)`; `state()` is untouched.
    Band thickness is in world units so previews at any scale look the same.
  - Left out: a general per-band warp (the study also bent letters by displacing each band in x), compound
    paths with holes, and refs into individual points.
