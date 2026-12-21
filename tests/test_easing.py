import json
import math

import pytest
from pydantic import ValidationError

from buttery import Circle, Scene, T, Tween, exp, keyframes, pow_, ringing, tween
from buttery.easing import EASE_NAMES, EASINGS, cubic_bezier, ease_fn
from buttery.parse import parse_expr


def value(expr, t):
    return Scene(duration=10, objects=[Circle("c", x=expr)]).state(t)["objects"][0]["x"]


def test_every_ease_runs_from_zero_to_one():
    assert set(EASE_NAMES) == set(EASINGS)
    for name, fn in EASINGS.items():
        assert fn(0.0) == pytest.approx(0.0, abs=1e-9), name
        assert fn(1.0) == pytest.approx(1.0, abs=1e-9), name


def test_new_ease_shapes():
    assert EASINGS["in_cubic"](0.5) == pytest.approx(0.125)
    assert EASINGS["out_quint"](0.5) == pytest.approx(1 - 0.5**5)
    assert EASINGS["in_out_quint"](0.5) == pytest.approx(0.5)
    assert EASINGS["in_out_expo"](0.5) == pytest.approx(0.5)
    assert EASINGS["in_out_sine"](0.25) == pytest.approx((1 - math.cos(math.pi / 4)) / 2)
    assert EASINGS["out_expo"](0.3) > EASINGS["out_quint"](0.3) > EASINGS["out_cubic"](0.3)  # ever sharper starts
    assert max(EASINGS["out_back"](p / 100) for p in range(101)) == pytest.approx(1.1, abs=0.005)  # one overshoot


def test_cubic_bezier_matches_known_curves():
    linear = cubic_bezier(0.25, 0.25, 0.75, 0.75)
    for p in (0.1, 0.37, 0.5, 0.9):
        assert linear(p) == pytest.approx(p, abs=1e-6)
    css_ease = cubic_bezier(0.25, 0.1, 0.25, 1.0)
    assert css_ease(0.5) == pytest.approx(0.8024, abs=1e-3)
    values = [css_ease(i / 50) for i in range(51)]
    assert values[0] == 0.0 and values[-1] == 1.0 and values == sorted(values)
    assert cubic_bezier(0.3, -0.5, 0.7, 1.5)(0.1) < 0  # control points outside 0..1 in y overshoot
    assert ease_fn([0.25, 0.1, 0.25, 1.0])(0.5) == pytest.approx(css_ease(0.5))


def test_tween_with_a_bezier_ease_round_trips():
    tw = tween(0, 10, at=1, dur=2, ease=(0.25, 0.1, 0.25, 1.0))
    assert value(tw, 2.0) == pytest.approx(8.024, abs=0.01)
    again = Tween.model_validate(json.loads(json.dumps(tw.model_dump(mode="json"))))
    assert again == tw
    with pytest.raises(ValidationError, match="between 0 and 1"):
        tween(0, 1, ease=(1.5, 0, 0.5, 1))
    with pytest.raises(ValidationError):
        tween(0, 1, ease="in_out_bounce")


def test_a_key_can_ease_its_own_segment():
    tw = keyframes([(0, 0), (1, 10, "in_quad"), (2, 20), (3, 30, (0.25, 0.25, 0.75, 0.75))], ease="out_quad")
    assert value(tw, 0.5) == pytest.approx(2.5)  # in_quad, from the key the segment arrives at
    assert value(tw, 1.5) == pytest.approx(17.5)  # the tween's own out_quad
    assert value(tw, 2.5) == pytest.approx(25.0, abs=1e-4)  # a linear bezier
    assert Tween.model_validate(tw.model_dump(mode="json")) == tw
    colors = keyframes([(0, "black"), (1, "white", "in_quad")])
    scene = Scene(duration=2, objects=[Circle("c", fill=colors)])
    assert scene.state(0.5)["objects"][0]["fill"] == "#404040"


def test_exp_and_pow():
    assert value(exp(T), 1.0) == pytest.approx(math.e)
    assert value(pow_(T, 2), 3.0) == pytest.approx(9.0)
    assert value(T**0.5, 9.0) == pytest.approx(3.0)
    assert value(2**T, 3.0) == pytest.approx(8.0)
    assert parse_expr("pow(2, 3) + exp(0)") == 9.0  # constants fold
    assert value("exp(-2*t) * pow(t, 2)", 1.0) == pytest.approx(math.exp(-2))


def test_ringing_is_a_damped_wave_that_starts_at_at():
    ring = ringing(at=1.0, hz=2.0, decay=3.0)
    assert value(ring, 0.5) == 0.0 and value(ring, 1.0) == 0.0  # nothing before it starts
    s = 0.125  # a quarter period: the first peak of the sine
    assert value(ring, 1.0 + s) == pytest.approx(math.exp(-3.0 * s))
    assert value(ring, 1.0 + 3 * s) == pytest.approx(-math.exp(-9.0 * s))
    assert abs(value(ring, 1.0 + 4 / 3.0 + s)) < 0.02  # about 2% left after 4 / decay seconds
    assert Scene(duration=1, objects=[Circle("c", x=ring)]).to_json().count('"exp"') == 1  # plain ops in the JSON
