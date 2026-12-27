import re

import pytest

from netix_render.charts import analysis_svg, hbar_svg, ring_svg, sparkline_svg
from netix_render.schema import AnalysisChart, HBarRow, RingItem, TrendPoint

pytestmark = pytest.mark.unit

ENERGY_SERIES = [
    TrendPoint(label="Thu", value=2.0),
    TrendPoint(label="Fri", value=3.0),
    TrendPoint(label="Sat", value=4.0),
    TrendPoint(label="Sun", value=5.0),
    TrendPoint(label="Mon", value=6.0),
    TrendPoint(label="Tue", value=7.0),
    TrendPoint(label="Wed", value=8.0),
]


def test_sparkline_bars_scaling_and_last_bar_highlight():
    svg = sparkline_svg(ENERGY_SERIES)
    assert svg.startswith('<svg class="chart" width="100%" viewBox="0 0 330 126"')
    rects = [chunk for chunk in svg.split("<rect")[1:]]
    assert len(rects) == 7
    assert all('rx="3"' in rect for rect in rects)
    assert all('fill="#2e5bd7" opacity="0.55"' in rect for rect in rects[:-1])
    assert 'fill="#dd4257" opacity="1"' in rects[-1]
    heights = [int(re.search(r'height="(\d+)"', rect).group(1)) for rect in rects]
    assert heights == sorted(heights) and heights[-1] > heights[0] > 0
    for point in ENERGY_SERIES:
        assert f">{point.label}</text>" in svg
        assert f">{point.value:.2f}</text>" in svg


def test_sparkline_rejects_a_leftover_positional_unit():
    with pytest.raises(TypeError):
        sparkline_svg(ENERGY_SERIES, "MWh")


def test_sparkline_without_highlight_keeps_uniform_bars():
    svg = sparkline_svg(ENERGY_SERIES, highlight_last=False)
    assert svg.count('opacity="0.55"') == 7
    assert "#dd4257" not in svg


def test_sparkline_handles_nulls_all_null_and_single_point():
    svg = sparkline_svg(
        [TrendPoint(label="Mon", value=1.0), TrendPoint(label="Tue"), TrendPoint(label="Wed", value=2.0)]
    )
    assert svg.count("<rect") == 2 and ">N/A</text>" in svg and ">Tue</text>" in svg

    empty = sparkline_svg([TrendPoint(label="Mon"), TrendPoint(label="Tue")])
    assert empty.count("<rect") == 0 and empty.count(">N/A</text>") == 2

    single = sparkline_svg([TrendPoint(label="Mon", value=3.0)])
    assert single.count("<rect") == 1


def test_sparkline_wide_layout_decimals_and_escaping():
    svg = sparkline_svg(ENERGY_SERIES[:6], width=640, height=136, decimals=1)
    assert 'viewBox="0 0 640 136"' in svg and 'width="62"' in svg and ">2.0</text>" in svg

    escaped = sparkline_svg([TrendPoint(label="<b>Mon</b>", value=1.0)])
    assert "<b>" not in escaped and "&lt;b&gt;Mon&lt;/b&gt;" in escaped


def test_hbar_scaling_status_colors_and_zero_max():
    rows = [
        HBarRow(label="Example zone A", value=80, display="80%", status="ok"),
        HBarRow(label="Example zone B", value=60, display="60% ▼", status="warn"),
    ]
    svg = hbar_svg(rows, scale_max=100)
    assert 'viewBox="0 0 640 52"' in svg
    assert 'width="336" height="17" rx="4" fill="#16a571"' in svg
    assert 'width="252" height="17" rx="4" fill="#e0a512"' in svg
    assert ">80%</text>" in svg and ">60% ▼</text>" in svg

    auto = hbar_svg(
        [
            HBarRow(label="Example pump A", value=30, display="30 h (50%)", status="warn"),
            HBarRow(label="Example pump B", value=20, display="20 h (33%)"),
            HBarRow(label="Example pump C", value=10, display="10 h (17%)"),
        ]
    )
    assert 'width="420" height="17" rx="4" fill="#e0a512"' in auto
    assert 'width="280" height="17" rx="4" fill="#2e5bd7"' in auto
    assert 'width="140" height="17" rx="4" fill="#2e5bd7"' in auto

    assert 'width="0" height="17"' in hbar_svg([HBarRow(label="X", value=0, display="0")])


def test_ring_dash_matches_percentage():
    svg = ring_svg(
        RingItem(pct=75, value_label="75%", label="Comfort", sublabel="3 of 4 synthetic sensors", status="ok")
    )
    assert 'stroke-dasharray="160 214"' in svg and 'stroke="#16a571"' in svg
    assert ">75%</text>" in svg and ">Comfort</text>" in svg and ">3 of 4 synthetic sensors</text>" in svg

    full = ring_svg(RingItem(pct=100, value_label="100%", label="Safety", sublabel="LPG", status="info"))
    assert 'stroke-dasharray="214 214"' in full and 'stroke="#2e5bd7"' in full


def test_analysis_line_keeps_missing_hours_as_gaps_and_escapes_labels():
    chart = AnalysisChart(
        kind="line",
        title="Hourly <power>",
        unit="kW",
        labels=["Mon", "Tue", "Wed"],
        series=[{"name": "Pump <A>", "values": [12, None, 9], "color": "#196796"}],
        note="",
    )
    svg = analysis_svg(chart)
    assert "<path " not in svg
    assert svg.count("<circle ") == 2
    assert "&lt;power&gt;" in svg


def test_analysis_ranked_renders_bars_missing_values_and_escapes():
    chart = AnalysisChart(
        kind="ranked",
        title="Top <alarms>",
        unit="events",
        labels=["AHU <1>", "Chiller 2"],
        series=[{"name": "Events", "values": [40, None], "color": "#196796"}],
        note="",
    )
    svg = analysis_svg(chart)
    assert 'aria-label="Top &lt;alarms&gt;"' in svg
    assert ">AHU &lt;1&gt;</text>" in svg
    assert 'width="300.0" height="13" fill="#196796"' in svg
    assert 'width="0.0" height="13" fill="#196796"' in svg
    assert ">40</text>" in svg and ">N/A</text>" in svg


def test_analysis_stacked_skips_null_cells_and_thins_wide_axis_labels():
    labels = [f"H{hour:02d}" for hour in range(14)]
    values = [None if hour == 3 else hour + 1 for hour in range(14)]
    chart = AnalysisChart(
        kind="stacked",
        title="Hourly events",
        unit="events",
        labels=labels,
        series=[{"name": "Info", "values": values, "color": "#196796"}],
        note="",
    )
    svg = analysis_svg(chart, wide=True)
    assert 'viewBox="0 0 640 175"' in svg
    assert svg.count("<rect ") == 13
    assert ">H00</text>" in svg and ">H01</text>" not in svg and ">H02</text>" in svg


def test_analysis_chart_rejects_mismatched_axis_lengths():
    chart = AnalysisChart(
        kind="stacked",
        title="Alarms",
        unit="events",
        labels=["Mon"],
        series=[{"name": "Info", "values": [1, 2], "color": "#196796"}],
        note="",
    )
    with pytest.raises(ValueError, match="equal lengths"):
        analysis_svg(chart)


@pytest.mark.parametrize(
    ("values", "labels"), [([0, 0], ["0", "1"]), ([0, 1], ["0", "1"]), ([42, 2], ["0", "20", "40", "60"])]
)
def test_count_axis_uses_unique_whole_number_ticks(values, labels):
    chart = AnalysisChart(
        kind="stacked",
        title="Alarms",
        unit="Events",
        labels=["Mon", "Tue"],
        series=[{"name": "Info", "values": values, "color": "#196796"}],
        note="",
    )
    assert re.findall(r'text-anchor="end"[^>]*>([^<]+)</text>', analysis_svg(chart, count_axis=True)) == labels


def test_analysis_measurement_axis_keeps_its_existing_scale():
    chart = AnalysisChart(
        kind="line",
        title="Power",
        unit="kW",
        labels=["Mon", "Tue"],
        series=[{"name": "Pump A", "values": [47, 5], "color": "#196796"}],
        note="",
    )
    assert re.findall(r'text-anchor="end"[^>]*>([^<]+)</text>', analysis_svg(chart)) == ["0", "13", "26", "39", "52"]
