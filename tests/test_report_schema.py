import pytest
from pydantic import ValidationError

from netix_render.schema import AnalysisChart, ReportDocument, RingItem
from tests.support import FIXTURE_NAMES, load_document, load_fixture_json

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_fixture_parses_and_round_trips(name):
    document = load_document(name)
    assert document.meta.report_id.startswith("EXAMPLE-")
    assert document.meta.asset.name == "Example Research Hub"
    assert document.sections[0].kind == "banner"
    assert document.sections[-1].kind == "footer"
    assert ReportDocument.model_validate(document.model_dump()) == document


@pytest.mark.parametrize(
    ("mutate", "match"),
    [
        (lambda p: p["meta"].__setitem__("hallucinated", "value"), "hallucinated"),
        (lambda p: p["sections"][0].__setitem__("markup", "<b>nope</b>"), "markup"),
        (lambda p: p["sections"].append({"kind": "raw_html", "html": "<script></script>"}), "raw_html"),
        (lambda p: p["meta"]["accent"].__setitem__("gradient", ["#0e1320", "#173d33"]), "gradient"),
        (lambda p: p["meta"]["accent"].__setitem__("gradient", ["#0e1320", "#173d33", "not-a-color"]), "gradient"),
        (lambda p: p["sections"][0].__setitem__("level", "purple"), "level"),
        (lambda p: p["sections"].append({"kind": "trend_pair", "charts": []}), "charts"),
        (lambda p: p["sections"].append({"kind": "headline_details", "items": [{}] * 4}), "items"),
    ],
)
def test_invalid_report_document_is_rejected(mutate, match):
    payload = load_fixture_json("synthetic_daily")
    mutate(payload)
    with pytest.raises(ValidationError, match=match):
        ReportDocument.model_validate(payload)


@pytest.mark.parametrize("pct", [-0.1, 100.1])
def test_ring_item_rejects_out_of_range_percentage(pct):
    with pytest.raises(ValidationError, match="pct"):
        RingItem(pct=pct, value_label="x", label="L", sublabel="S")


def test_analysis_chart_enforces_series_and_focus_bounds():
    with pytest.raises(ValidationError, match="series"):
        AnalysisChart(kind="line", title="T", unit="kW", labels=["A"], series=[], note="")
    with pytest.raises(ValidationError, match="focus_index"):
        AnalysisChart(
            kind="line",
            title="T",
            unit="kW",
            labels=["A"],
            series=[{"name": "S", "values": [1], "color": "#196796"}],
            note="",
            focus_index=-1,
        )
