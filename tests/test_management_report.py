import re

import pytest
from pydantic import ValidationError

from netix_render.charts import analysis_svg
from netix_render.management import management_pages
from netix_render.management_locale import management_labels
from netix_render.renderer import evidence_text, render_report
from netix_render.schema import AnalysisChart
from tests.support import multipage_document

pytestmark = pytest.mark.unit


def context():
    return {
        "metrics": [{"label": "Open critical", "value": "0", "note": "At collection"}],
        "coverage": "Incomplete work-order coverage",
        "comparison": {"complete": False},
    }


def test_management_layout_preserves_source_links_without_raw_identifiers():
    document = multipage_document()
    original = document.model_dump()
    html = render_report(
        document,
        layout="community",
        management=context(),
        source_links={"tag:3": [{"label": "Meter", "url": "https://example.org/assets/3?from=1&to=2"}]},
    )
    assert "Previous-period" not in html
    assert "previous-period comparison is unavailable" in html
    assert 'href="https://example.org/assets/3?from=1&amp;to=2"' in html
    assert 'data-source="tag:3"' in html
    assert "E001" not in html
    assert document.model_dump() == original
    assert any(page.title == "Supporting measurements" for page in management_pages(document))


def test_management_pages_route_hourly_evidence_to_plant_role():
    document = multipage_document()
    document.sections[-1].items[0].evidence[0].source = "data_query:hourly:tag:3"
    pages = management_pages(document)
    plant_pages = [page for page in pages if page.role == "plant"]
    assert len(plant_pages) == 1
    assert plant_pages[0].detail is not None and plant_pages[0].detail.headline_id == "H1"
    assert not any(page.role == "reliability" for page in pages)


def test_management_context_is_per_render_and_escaped():
    document = multipage_document()
    ctx = context()
    ctx["metrics"][0]["label"] = "<script>unsafe</script>"
    html = render_report(document, layout="community", management=ctx)
    assert "<script>unsafe" not in html
    assert "&lt;script&gt;unsafe" in html
    assert "management-metrics" not in render_report(document)


def test_management_context_bounds_metric_count():
    ctx = context()
    ctx["metrics"] *= 7
    with pytest.raises(ValidationError):
        render_report(multipage_document(), layout="community", management=ctx)


@pytest.mark.parametrize(
    ("language", "summary", "comparison", "priorities"),
    [
        ("en", "Executive summary", "What changed since last week", "Priorities for the coming week"),
        ("ar-AE", "الملخص التنفيذي", "ما الذي تغيّر منذ الأسبوع الماضي", "أولويات الأسبوع المقبل"),
        ("fr", "Synthèse de direction", "Évolution depuis la semaine dernière", "Priorités de la semaine à venir"),
        ("es", "Resumen ejecutivo", "Cambios desde la semana pasada", "Prioridades de la próxima semana"),
        ("nl", "Managementsamenvatting", "Verandering ten opzichte van vorige week", "Prioriteiten voor komende week"),
        ("de", "Management-Zusammenfassung", "Änderung zur Vorwoche", "Prioritäten für die kommende Woche"),
        ("ru-RU", "Сводка для руководства", "Что изменилось с прошлой недели", "Приоритеты на предстоящую неделю"),
    ],
)
def test_weekly_management_localizes_roles_and_renders_structured_comparison(language, summary, comparison, priorities):
    document = multipage_document()
    document.meta.language = language
    doc_before = document.model_dump()
    ctx = context()
    ctx["comparison"] = {
        "complete": True,
        "previous_count": 80,
        "change": -10,
        "change_pct": -12.5,
        "evidence": [{"observation": "Old summary from the provider"}],
        "rows": [{"label": "Tenant alarm A-12", "previous": 40, "current": 30, "change": -10}],
    }
    html = render_report(document, layout="community", management=ctx)
    assert f'aria-label="{summary}"' in html
    assert f"<h3>{comparison}</h3>" in html
    assert f'aria-label="{priorities}"' in html
    assert "Tenant alarm A-12" in html and "Old summary from the provider" not in html
    assert all(value in html for value in ("80", "70", "-10"))
    assert ("-12.5" if language in {"en", "ar-AE"} else "-12,5") in html
    assert ctx["comparison"]["evidence"][0]["observation"] == "Old summary from the provider"
    assert document.model_dump() == doc_before
    source = management_labels("en")
    labels = management_labels(language)
    assert labels.keys() == source.keys()
    for key, text in labels.items():
        assert sorted(re.findall(r"%\((\w+)\)s", text)) == sorted(re.findall(r"%\((\w+)\)s", source[key]))


@pytest.mark.parametrize(
    ("comparison", "expected"),
    [
        ({"complete": True, "evidence": [{"observation": "Custom <baseline>"}]}, ("Custom &lt;baseline&gt;",)),
        (
            {"complete": True, "previous_count": 0, "change": 6, "change_pct": None},
            ("6 this week, 0 last week, change +6.", "The previous baseline is zero."),
        ),
        ({"complete": True, "evidence": []}, ("previous-period comparison is unavailable",)),
    ],
)
def test_complete_comparison_fallbacks_and_zero_baseline(comparison, expected):
    ctx = context()
    ctx["comparison"] = comparison
    html = render_report(multipage_document(), layout="community", management=ctx)
    for fragment in expected:
        assert fragment in html


def test_rtl_comparison_keeps_signed_changes_in_reading_order():
    document = multipage_document()
    document.meta.language = "ar-AE"
    document.meta.dir = "rtl"
    ctx = context()
    ctx["comparison"] = {
        "complete": True,
        "previous_count": 1,
        "change": 3,
        "change_pct": 300,
        "rows": [{"label": "AHU-3", "previous": 1, "current": 4, "change": 3}],
    }
    html = render_report(document, layout="community", management=ctx)
    assert "\u2066+3 (+300.0%)\u2069" in html
    assert "\u2066+3\u2069" in html


def test_action_without_model_source_resolves_exact_collected_asset():
    document = multipage_document()
    actions = next(s for s in document.sections if s.kind == "actions")
    actions.rows[0].action = "Check Pump A and document pressure."
    actions.rows[0].source = None
    html = render_report(
        document,
        layout="community",
        management=context(),
        source_links={
            "alarm:1": [{"label": "Pump A", "url": "https://example.org/assets/12?from=1&to=2"}],
            "alarm:2": [{"label": "Pump AB", "url": "https://example.org/assets/13"}],
        },
    )
    assert 'href="https://example.org/assets/12?from=1&amp;to=2"' in html
    assert 'href="https://example.org/assets/13"' not in html


def test_daily_cycle_chart_highlights_validated_focus_index():
    chart = AnalysisChart(
        kind="line",
        title="Measured profile",
        unit="kW",
        labels=["00:00", "01:00"],
        series=[{"name": "Pump", "values": [10, 20], "color": "#196796"}],
        note="Observed means",
        focus_index=1,
    )
    assert 'stroke-dasharray="3 3"' in analysis_svg(chart)
    chart.focus_index = 2
    with pytest.raises(ValueError, match="existing label"):
        analysis_svg(chart)


def test_management_chart_wraps_legends_and_omits_legend_for_ranked():
    stacked = AnalysisChart(
        kind="stacked",
        title="События за неделю",
        unit="Аварии",
        labels=["Пн", "Вт"],
        series=[{"name": "Критические < A-12", "values": [10, 20], "color": "#196796"}],
        note="Показания",
    )
    html = render_report(multipage_document(), layout="community", management=context(), analysis_charts=[stacked])
    assert 'class="analysis-legend"' in html
    assert "<bdi>Критические &lt; A-12</bdi>" in html
    assert 'style="background-color:#196796"' in html
    svg = re.search(r'<svg class="chart" role="img" aria-label="События за неделю".*?</svg>', html)
    assert svg is not None
    assert re.findall(r'text-anchor="end"[^>]*>([^<]+)</text>', svg[0]) == ["0", "5", "10", "15", "20"]
    assert "Критические &lt; A-12" in analysis_svg(stacked)
    assert "Критические &lt; A-12" not in analysis_svg(stacked, show_legend=False)

    ranked = AnalysisChart(
        kind="ranked",
        title="Top sources",
        unit="events",
        labels=["AHU-1"],
        series=[{"name": "Events", "values": [12], "color": "#196796"}],
        note="Ranked",
    )
    ranked_html = render_report(multipage_document(), layout="community", analysis_charts=[ranked])
    assert 'aria-label="Top sources"' in ranked_html
    assert 'class="analysis-legend"' not in ranked_html


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("-1.5295 Kilowatt · quality ok", "-1.53 kW"),
        ("−2.3456 Degrees Celsius", "-2.35 °C"),
        ("2026-10-04T17:18:31.337325Z", "2026-10-04T17:18:31.337325Z"),
        (
            "Room: Hourly mean readings: minimum 21.00, maximum 26.00, mean 24.00 Degrees Celsius. "
            "Setpoint: Hourly mean readings: minimum 22.00, maximum 22.00, mean 22.00 Degrees Celsius.",
            "Room: mean 24.00 °C. Setpoint: mean 22.00 °C.",
        ),
    ],
)
def test_evidence_text_formats_precision_units_and_composite_means(raw, expected):
    assert evidence_text(raw) == expected


@pytest.mark.parametrize("separator", [", ", " \u2014 "])
def test_community_heading_strips_current_and_historical_asset_prefix(separator):
    document = multipage_document()
    document.meta.title = document.meta.asset.name + separator + "Daily Brief"
    html = render_report(document, layout="community", management=context())
    assert "<h1>Daily Brief</h1>" in html
