import numpy as np
import pytest

from buttery import Circle, Code, Group, Rect, Scene, Span, T, tween
from buttery.render import Rasterizer


def by_id(scene, t):
    out = {}

    def visit(objs):
        for o in objs:
            out[o["id"]] = o
            visit(o.get("children", []) + o.get("spans", []))

    visit(scene.state(t)["objects"])
    return out


def test_delay_shifts_an_objects_time():
    move = tween(0, 10, at=1, dur=1)
    scene = Scene(duration=5, objects=[Circle("a", x=move), Circle("b", x=move, delay=0.5), Circle("c", x=T, delay=-1)])
    st = by_id(scene, 1.5)
    assert st["a"]["x"] == pytest.approx(5.0)
    assert st["b"]["x"] == pytest.approx(0.0)  # half a second behind
    assert st["c"]["x"] == pytest.approx(2.5)  # a negative delay runs ahead
    assert by_id(scene, 2.0)["b"]["x"] == pytest.approx(5.0)
    assert scene.state(1.5)["t"] == 1.5 and "delay" not in st["b"]


def test_delay_adds_through_groups_and_code_spans():
    row = Group("row", delay=0.2, x=T, children=[Circle("dot", x=T, delay=0.3), Circle("plain", x=T)])
    code = Code("code", content="x = 1", delay=1.0, spans=[Span("s", line=1, opacity=T, delay=0.5)])
    st = by_id(Scene(duration=5, objects=[row, code]), 2.0)
    assert st["row"]["x"] == pytest.approx(1.8)
    assert st["dot"]["x"] == pytest.approx(1.5)
    assert st["plain"]["x"] == pytest.approx(1.8)
    assert st["s"]["opacity"] == pytest.approx(0.5)


def test_refs_read_the_delayed_value():
    lead = Circle("lead", x=T, delay=1.0)
    follow = Circle("follow", x=lead.ref.x + T)  # lead.x as it is now (t - 1), plus this object's own time
    st = by_id(Scene(duration=5, objects=[follow, lead]), 3.0)
    assert st["lead"]["x"] == pytest.approx(2.0)
    assert st["follow"]["x"] == pytest.approx(5.0)


def test_delay_round_trips_and_state_stays_pure():
    scene = Scene(duration=5, objects=[Circle("a", x=T, delay=0.25)])
    again = Scene.from_json(scene.to_json())
    assert again == scene and again.find("a").delay == 0.25
    compiled = scene.compile()
    assert compiled.state(1.0) == compiled.state(1.0)
    assert compiled.env(1.0)["t"] == 1.0


def ink(scene):
    arr = Rasterizer(scene.compile(), 320, 180).frame(0, motion_blur=False)
    ys, xs = np.where(arr[..., 0] > 128)
    return xs, ys


def boxed(**group):
    box = Rect("box", w=1, h=1, fill="white", stroke=None)
    return Scene(duration=1, size=(320, 180), background="black", objects=[Group("g", children=[box], **group)])


def test_group_scales_each_axis():
    xs, ys = ink(boxed(scale=2, scale_x=1.5, scale_y=0.5))  # 3 x 1 units, 40 px per unit
    assert xs.max() - xs.min() == pytest.approx(120, abs=2)
    assert ys.max() - ys.min() == pytest.approx(40, abs=2)


def test_group_skew_leans_right():
    xs, ys = ink(boxed(skew=45))  # a 1 x 1 box becomes a parallelogram: the top edge moves right by half a unit
    top, bottom = xs[ys == ys.min() + 1], xs[ys == ys.max() - 1]
    assert top.mean() - 160 == pytest.approx(20, abs=2)
    assert bottom.mean() - 160 == pytest.approx(-20, abs=2)
    assert ys.max() - ys.min() == pytest.approx(40, abs=2)  # height is unchanged
