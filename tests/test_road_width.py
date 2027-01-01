"""General Road Width: the stage's total width in metres, one decimal, overrides the measured edges; hand-drawn
edges win over it; the stage file keeps it."""

from pathlib import Path

import numpy as np
import pytest

from acr_map_generator.core.stage import (
    general_road_width_value,
    read_general_road_width,
    set_general_road_width,
)
from acr_map_generator.process.centreline import stage_edges

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "la_fauge" / "ss1" / "ss1.toml"


def test_general_road_width_is_one_decimal_within_range():
    assert general_road_width_value(None) is None
    assert general_road_width_value(2.74) == 2.7
    assert general_road_width_value(2.75) == 2.8
    assert general_road_width_value("5") == 5.0
    for bad in (0.9, 20.1, float("nan"), float("inf")):
        with pytest.raises(ValueError, match="general_road_width_m"):
            general_road_width_value(bad)


def test_general_road_width_round_trips_in_the_stage_file_and_keeps_the_route():
    text = FIXTURE.read_text(encoding="utf-8")
    assert read_general_road_width(text) is None
    new = set_general_road_width(text, 2.74)
    assert "general_road_width_m = 2.7" in new
    assert read_general_road_width(new) == 2.7
    assert 'roads = ["D 413", "D 13"]' in new and 'surface = "TarmacSmooth"' in new
    assert set_general_road_width(new, None) == text  # Auto takes the key out again
    assert read_general_road_width(set_general_road_width(new, None)) is None


def _stage(tmp_path, width):
    from types import SimpleNamespace

    return SimpleNamespace(
        path=tmp_path / "ss1.toml",
        area=SimpleNamespace(crs="EPSG:4326"),
        config=SimpleNamespace(
            export=SimpleNamespace(package=None),
            route=SimpleNamespace(general_road_width_m=width),
        ),
    )


def test_stage_edges_takes_the_general_road_width_over_the_measured_edges(tmp_path):
    feat = {
        "geometry": {"coordinates": [[0, 0, 0], [2, 0, 0], [4, 0, 0]]},
        "properties": {"left_m": [4.0, 4.0, 4.0], "right_m": [2.0, 2.0, 2.0]},
    }
    left, right = stage_edges(_stage(tmp_path, 5.0), feat)
    assert list(left) == list(right) == [2.5, 2.5, 2.5]
    left, right = stage_edges(_stage(tmp_path, None), feat)  # Auto: the measured edges
    assert list(left) == [4.0] * 3 and list(right) == [2.0] * 3


def test_a_drawn_edge_wins_over_the_general_road_width_on_its_side(tmp_path, monkeypatch):
    import acr_map_generator.core.road_edges as road_edges

    feat = {
        "geometry": {"coordinates": [[0, 0, 0], [2, 0, 0], [4, 0, 0]]},
        "properties": {"left_m": [4.0, 4.0, 4.0], "right_m": [2.0, 2.0, 2.0]},
    }
    # the line runs east (y = 0): left is north (+y). A left edge drawn at y = 1.5 (m, in this mock CRS)
    drawn = [{"side": "left", "coords": [[0.0, 1.5], [2.0, 1.5], [4.0, 1.5]]}]
    monkeypatch.setattr(road_edges, "read_edges", lambda path: drawn)
    left, right = stage_edges(_stage(tmp_path, 5.0), feat)
    assert np.allclose(left, 1.5, atol=0.05)
    assert list(right) == [2.5, 2.5, 2.5]  # the right side stays at the General Road Width


def test_route_block_writes_the_general_road_width_only_when_set():
    from acr_map_generator.process.route_import import route_block

    args = (["D 2"], "length_km = 10.0", "TarmacSmooth", "", [], [])
    assert "general_road_width_m" not in route_block(*args)
    assert "general_road_width_m = 2.7" in route_block(*args, general_road_width_m=2.7)
