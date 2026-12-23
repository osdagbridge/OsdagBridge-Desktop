"""Regression tests for the BridgePlanCanvas review fixes."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsLineItem,
    QGraphicsPolygonItem,
    QGraphicsTextItem,
)

from osdagbridge_desktop.ui.dialogs.additional_input.drawings.custom_load_canvas import (
    BridgePlanCanvas,
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication(["-platform", "offscreen"])


def _new_canvas(**geometry):
    canvas = BridgePlanCanvas()
    if geometry:
        canvas.update_geometry(**geometry)
    return canvas


def test_custom_load_canvas_name_is_preserved():
    from osdagbridge_desktop.ui.dialogs.additional_input.drawings.custom_load_diagram_canvas import (
        CustomLoadCanvas,
    )

    assert CustomLoadCanvas.__name__ == "CustomLoadCanvas"
    assert BridgePlanCanvas.__name__ == "BridgePlanCanvas"
    assert CustomLoadCanvas is not BridgePlanCanvas


@pytest.mark.parametrize(
    "footpath_mode, median_enabled",
    [
        ("NONE", False),
        ("SINGLE", False),
        ("BOTH", False),
        ("NONE", True),
        ("SINGLE", True),
        ("BOTH", True),
    ],
)
def test_crash_barrier_placement_and_line_color(app, footpath_mode, median_enabled):
    canvas = _new_canvas(
        span_length=20,
        top_footpath_width=1.5,
        bottom_footpath_width=1.5,
        carriageway_width=7,
        footpath_mode=footpath_mode,
        number_of_girders=4,
        girder_spacing=2,
        median_enabled=median_enabled,
        median_width=0.6 if median_enabled else 0,
        crash_barrier_width=0.3,
        crash_barrier_height=0.8,
    )

    effective_top_width = 0 if footpath_mode == "NONE" else 1.5
    effective_bottom_width = 1.5 if footpath_mode == "BOTH" else 0
    width_scale = 240 / (effective_top_width + 7 + effective_bottom_width)
    carriageway_top = 60 + effective_top_width * width_scale
    carriageway_bottom = carriageway_top + 7 * width_scale
    barrier_width = 0.3 * width_scale
    if median_enabled or footpath_mode == "NONE":
        expected_centers = [
            carriageway_top + barrier_width / 2,
            carriageway_bottom - barrier_width / 2,
        ]
    else:
        expected_centers = []
        if effective_top_width > 0:
            expected_centers.append(carriageway_top - barrier_width / 2)
        if effective_bottom_width > 0:
            expected_centers.append(carriageway_bottom + barrier_width / 2)

    expected_lines = sorted(
        center + offset * barrier_width / 2
        for center in expected_centers
        for offset in (-1, 1)
    )
    actual_lines = sorted(
        item.line().y1() for item in canvas.scene.items()
        if isinstance(item, QGraphicsLineItem)
        and abs(item.line().y1() - item.line().y2()) < 1e-6
        and item.pen().color().name() == "#65717d"
    )
    assert actual_lines == pytest.approx(expected_lines)


def _inside_or_on_convex_polygon(point, polygon, tolerance=1e-6):
    vertices = [polygon.at(index) for index in range(polygon.count())]
    crosses = [
        (end.x() - start.x()) * (point.y() - start.y())
        - (end.y() - start.y()) * (point.x() - start.x())
        for start, end in zip(vertices, vertices[1:] + vertices[:1])
    ]
    return min(crosses) >= -tolerance or max(crosses) <= tolerance


@pytest.mark.parametrize("skew_angle", [0, 30])
def test_skewed_fills_remain_inside_deck_outline(app, skew_angle):
    canvas = _new_canvas(
        span_length=20,
        top_footpath_width=1.5,
        bottom_footpath_width=1.5,
        carriageway_width=7,
        footpath_mode="BOTH",
        number_of_girders=4,
        girder_spacing=2,
        median_enabled=True,
        median_width=0.8,
        skew_angle=skew_angle,
    )
    polygons = [item for item in canvas.scene.items() if isinstance(item, QGraphicsPolygonItem)]
    deck_outline = next(item for item in polygons if item.pen().color().name() == "#596573")
    deck_polygon = deck_outline.mapToScene(deck_outline.polygon())
    fills = [
        item for item in polygons
        if item.toolTip() == "Median"
        or item.brush().color().name() in ("#e8e8e8", "#f5f5f5")
    ]

    assert len(fills) == 5
    for fill in fills:
        polygon = fill.mapToScene(fill.polygon())
        assert all(
            _inside_or_on_convex_polygon(polygon.at(index), deck_polygon)
            for index in range(polygon.count())
        )


def test_median_wider_than_carriageway_keeps_scene_drawn(app):
    canvas = _new_canvas(
        span_length=20,
        carriageway_width=7,
        footpath_mode="NONE",
        number_of_girders=4,
        girder_spacing=2,
        median_enabled=True,
        median_width=8,
    )

    assert any(
        isinstance(item, QGraphicsPolygonItem) and item.toolTip() == "Median"
        for item in canvas.scene.items()
    )


@pytest.mark.parametrize(
    "girder_spacing, warning_expected",
    [(2, False), (3, True)],
)
def test_girder_overflow_warns_without_changing_requested_values(
    app, girder_spacing, warning_expected
):
    canvas = _new_canvas(
        span_length=20,
        carriageway_width=7,
        footpath_mode="NONE",
        number_of_girders=4,
        girder_spacing=girder_spacing,
    )
    warning_present = any(
        isinstance(item, QGraphicsTextItem)
        and item.toPlainText().startswith("Warning: Girder spacing")
        for item in canvas.scene.items()
    )
    assert warning_present is warning_expected
    assert canvas.geometry["number_of_girders"] == 4
    assert canvas.geometry["girder_spacing"] == girder_spacing
