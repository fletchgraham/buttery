import json

import numpy as np
import pytest

from buttery import Circle, Group, Polyline, Scene, SceneValidationError, T, tween
from buttery import tools
from buttery.render import Rasterizer, polyline_path


def frame(*objects, t=0.0):
    scene = Scene(duration=2, size=(320, 180), background="black", objects=list(objects))
    return Rasterizer(scene.compile(), 320, 180).frame(t, motion_blur=False)[..., 0]


def test_points_are_expressions_and_resolve_to_plain_lists():
    dot = Circle("dot", x=tween(0, 2, at=0, dur=1), y=1)
    line = Polyline("pl", points=[(-1, 0), (dot.ref.x, dot.ref.y), ("2 * t", T * T)])
    scene = Scene(duration=2, objects=[line, dot])
    st = scene.state(0.5)["objects"][0]
    assert st["points"] == [[-1.0, 0.0], [1.0, 1.0], [1.0, 0.25]]
    assert (st["closed"], st["smooth"], st["start"], st["end"]) == (False, False, 0.0, 1.0)
    json.dumps(st)
    again = Scene.from_json(scene.to_json())
    assert again == scene and again.state(0.5) == scene.state(0.5)
    assert scene.compile().order.index("dot.x") < scene.compile().order.index("pl.points")


def test_points_validation():
    with pytest.raises(SceneValidationError) as exc:
        Scene.from_json({"duration": 1, "objects": [{"id": "pl", "type": "polyline", "points": [[0, 0], ["nope.x", 1]]}]})
    err = exc.value.errors[0]
    assert (err.path, err.object, err.property) == ("objects[0].points", "pl", "points") and "nope" in err.message
    bad = tools.validate('{"duration": 1, "objects": [{"id": "pl", "type": "polyline", "points": [[0, 0]]}]}')
    assert not bad["ok"] and bad["errors"][0]["path"] == "objects[0].points"
    pl = Polyline("pl", points=[(0, 0), (1, 1)])
    with pytest.raises(AttributeError, match="only numeric"):
        pl.ref.points
    errors = Scene.model_construct(duration=1, objects=[pl, Circle("c", x="pl.points")]).check()
    assert "only numeric properties can be referenced" in errors[0].message
    colors = Scene.model_construct(duration=1, objects=[Polyline("p2", points=[(0, 0), (tween("red", "blue"), 1)])])
    assert "numeric keys" in colors.check()[0].message


def test_closed_fill_is_a_polygon():
    tri = Polyline("tri", points=[(-2, -1), (2, -1), (0, 1)], closed=True, fill="white", stroke=None)
    arr = frame(tri)
    assert arr[100, 160] == 255  # inside
    assert arr[60, 100] == 0 and arr[60, 220] == 0  # outside the slanted sides
    assert arr[135, 160] == 0  # below the base
    assert (arr > 128).sum() == pytest.approx(0.5 * 160 * 80, rel=0.03)


def test_stroke_only_by_default_and_trim_draws_on():
    flat = Polyline("pl", points=[(-3, 0), (3, 0)], stroke_width=0.1)
    cols = np.where(frame(flat)[90] > 128)[0]
    assert cols.min() == pytest.approx(40, abs=3) and cols.max() == pytest.approx(280, abs=3)
    drawn = Polyline("pl", points=[(-3, 0), (3, 0)], stroke_width=0.1, end=tween(0, 1, at=0, dur=1), start=0.25)
    assert frame(drawn, t=0.2).max() == 0  # end has not passed start yet
    cols = np.where(frame(drawn, t=0.75)[90] > 128)[0]  # from a quarter to three quarters of the length
    assert cols.min() == pytest.approx(100, abs=4) and cols.max() == pytest.approx(220, abs=4)


def test_smooth_passes_through_the_points_and_rounds_the_corners():
    pts = [[-3, -1], [-1, 1], [1, -1], [3, 1]]
    sharp = frame(Polyline("pl", points=pts, stroke_width=0.06))
    smooth = frame(Polyline("pl", points=pts, stroke_width=0.06, smooth=True))
    for x, y in pts:  # world -> pixels: 40 px per unit, y up
        assert smooth[round(90 - y * 40), round(160 + x * 40)] > 128
    assert not np.array_equal(sharp, smooth)
    row = 90 - 40  # at the corner (-1, 1) the curve is flat on top, so it covers more of the row than the sharp tip
    assert (smooth[row, 60:180] > 128).sum() > 2 * (sharp[row, 60:180] > 128).sum()
    closed = polyline_path([[0, 0], [1, 0], [1, 1], [0, 1]], closed=True, smooth=True)
    assert closed.computeTightBounds().width() > 1.0  # a rounded blob that bulges past the square


def test_polyline_inside_a_group_follows_it():
    tri = Polyline("tri", points=[(-0.5, -0.5), (0.5, -0.5), (0, 0.5)], closed=True, fill="white", stroke=None)
    arr = frame(Group("g", x=2, children=[tri]))
    ys, xs = np.where(arr > 128)
    assert xs.mean() == pytest.approx(240, abs=2)
