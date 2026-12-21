import numpy as np
import pytest

from buttery import Rect, Scene, SlitScan, T
from buttery import tools
from buttery.render import Rasterizer


def columns(scene, t, row):
    """Min and max lit column of one pixel row."""
    arr = Rasterizer(scene.compile(), 320, 180).frame(t, motion_blur=False)[..., 0]
    cols = np.where(arr[row] > 128)[0]
    return cols.min(), cols.max()


def moving_bar(**slit):
    bar = Rect("bar", x=T, w=0.5, h=4, fill="white", stroke=None)  # one unit per second, 40 px per unit
    return Scene(duration=4, size=(320, 180), background="black", objects=[bar], slit_scan=SlitScan(**slit))


def center(scene, t, row):
    lo, hi = columns(scene, t, row)
    return (lo + hi) / 2


def test_each_band_is_drawn_at_its_own_time():
    scene = moving_bar(delay=0.5, band=0.05)  # half a second of lag per unit upwards
    # the row at y = +1 shows t - 0.5, the row at y = -1 shows t + 0.5: the bar leans left at the top
    assert center(scene, 1.0, 50) == pytest.approx(160 + 0.5 * 40, abs=2)
    assert center(scene, 1.0, 90) == pytest.approx(160 + 1.0 * 40, abs=2)
    assert center(scene, 1.0, 130) == pytest.approx(160 + 1.5 * 40, abs=2)
    assert center(moving_bar(delay=-0.5), 1.0, 50) == pytest.approx(160 + 1.5 * 40, abs=2)  # negative: the top leads


def test_origin_and_mirror():
    scene = moving_bar(delay=0.5, origin=1.0)
    assert center(scene, 1.0, 50) == pytest.approx(160 + 1.0 * 40, abs=2)  # the band at y = 1 is drawn at t
    scene = moving_bar(delay=0.5, mirror=True)
    assert center(scene, 2.0, 90) == pytest.approx(160 + 2.0 * 40, abs=2)  # the middle leads
    assert center(scene, 2.0, 50) == pytest.approx(center(scene, 2.0, 130), abs=1)  # both sides trail the same
    assert center(scene, 2.0, 50) == pytest.approx(160 + 1.5 * 40, abs=2)


def test_x_axis_bands_are_vertical():
    bar = Rect("bar", y=T, w=8, h=0.5, fill="white", stroke=None)
    scene = Scene(duration=4, size=(320, 180), background="black", objects=[bar], slit_scan=SlitScan(delay=0.5, axis="x"))
    arr = Rasterizer(scene.compile(), 320, 180).frame(0.0, motion_blur=False)[..., 0]
    left, right = np.where(arr[:, 120] > 128)[0].mean(), np.where(arr[:, 200] > 128)[0].mean()
    assert left == pytest.approx(90 - 0.5 * 40, abs=2)  # x = -1 runs half a second ahead, so it is higher up
    assert right == pytest.approx(90 + 0.5 * 40, abs=2)


def test_still_objects_and_state_are_untouched():
    still = Scene(duration=1, size=(320, 180), background="black", objects=[Rect("r", w=2, h=2, fill="white")])
    plain = Rasterizer(still.compile(), 320, 180).frame(0.5, motion_blur=False)
    still.slit_scan = SlitScan(delay=0.4, band=0.1)
    assert np.array_equal(Rasterizer(still.compile(), 320, 180).frame(0.5, motion_blur=False), plain)
    scene = moving_bar(delay=0.5)
    assert scene.state(1.0)["objects"][0]["x"] == 1.0
    assert Scene.from_json(scene.to_json()) == scene
    assert Scene.from_json(Scene(duration=1).to_json()).slit_scan is None


def test_slit_scan_through_the_tools():
    js = '{"duration": 1, "size": [320, 180], "slit_scan": {"delay": 0.2, "band": 0.1}, "objects": [{"id": "r", "type": "rect", "x": "t"}]}'
    assert tools.validate(js)["ok"] and tools.preview(js, 0.5, 0.5)["ok"]
    bad = tools.validate('{"duration": 1, "slit_scan": {"delay": 0.2, "band": 0}}')
    assert not bad["ok"] and bad["errors"][0]["path"] == "slit_scan.band"
