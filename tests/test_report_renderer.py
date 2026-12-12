import re
from datetime import datetime
from html import escape

import pytest

from netix_render import report_locale
from netix_render.pages import compose_pages
from netix_render.renderer import bold_markup, display_datetime, render_email, render_report
from netix_render.schema import ReportDocument
from tests.support import (
    FIXTURE_NAMES,
    assert_matches_snapshot,
    load_document,
    load_fixture_json,
    multipage_document,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("name", FIXTURE_NAMES)
def test_render_report_matches_snapshot(name):
    assert_matches_snapshot(f"{name}.html", render_report(load_document(name)))


def test_values_are_autoescaped():
    payload = load_fixture_json("synthetic_daily")
    payload["sections"][1]["items"][0]["value"] = "<script>alert(1)</script>"
    rendered = render_report(ReportDocument.model_validate(payload))
    assert "<script>" not in rendered
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in rendered


@pytest.mark.parametrize(
    ("locale", "explicit_direction", "direction"),
    [("ar", None, "rtl"), ("ar-AE", None, "rtl"), ("ar-AE", "ltr", "ltr"), ("fr", None, "ltr")],
)
def test_report_direction_uses_the_language_when_omitted(locale, explicit_direction, direction):
    payload = load_fixture_json("synthetic_daily")
    payload["meta"]["language"] = locale
    payload["meta"].pop("dir", None)
    if explicit_direction is not None:
        payload["meta"]["dir"] = explicit_direction

    document = ReportDocument.model_validate(payload)

    assert payload["meta"].get("dir") == explicit_direction
    assert document.meta.dir == direction
    for html in (render_report(document), render_email(document)):
        assert f'<html lang="{locale}" dir="{direction}">' in html


@pytest.mark.parametrize(
    ("locale", "direction", "report_id", "month", "cover", "state", "due"),
    [
        ("en", "ltr", "Report ID", "Jun", "Report cover", "State", "Due"),
        ("ar-AE", "rtl", "معرّف التقرير", "يونيو", "غلاف التقرير", "الحالة", "الموعد"),
        ("fr-FR", "ltr", "ID du rapport", "juin", "Couverture du rapport", "État", "Échéance"),
        ("es", "ltr", "ID del informe", "jun.", "Portada del informe", "Estado", "Plazo"),
        ("nl", "ltr", "Rapport-ID", "jun.", "Omslag van het rapport", "Status", "Uiterlijk"),
        ("de", "ltr", "Berichts-ID", "Juni", "Berichtsdeckblatt", "Status", "Frist"),
        ("ru-RU", "ltr", "ID отчёта", "июня", "Обложка отчёта", "Состояние", "Срок"),
    ],
)
def test_fixed_report_copy_and_table_labels_use_the_report_locale(
    locale, direction, report_id, month, cover, state, due
):
    payload = load_fixture_json("synthetic_daily")
    payload["meta"].update(language=locale, dir=direction, generated_at="2026-06-11T06:30:00+00:00")
    document = ReportDocument.model_validate(payload)

    web, email = render_report(document), render_email(document)
    for surface in (web, email):
        assert f'<html lang="{locale}" dir="{direction}">' in surface
        assert report_id in surface
        assert f">{state}</th>" in surface and f">{due}</th>" in surface
        text = surface.translate(str.maketrans("", "", "\u2066\u2068\u2069"))
        assert f"11 {month} 2026" in text
    assert f'data-label="{state}"' in web and f'data-label="{due}"' in web
    if direction == "rtl":
        assert "RTL overrides" in web and "margin-right: auto;" in web
    assert f'aria-label="{cover}"' in render_report(document, layout="community")


def test_report_locale_tables_have_complete_keys_and_matching_placeholders():
    english_labels = report_locale._LABELS["en"]
    english_components = report_locale._COMPONENT_LABELS["en"]
    assert set(report_locale._LABELS) == set(report_locale._COMPONENT_LABELS) == set(report_locale._MONTHS)
    for locale in report_locale._LABELS:
        assert len(report_locale._MONTHS[locale]) == 12
        for table, baseline in (
            (report_locale._LABELS[locale], english_labels),
            (report_locale._COMPONENT_LABELS[locale], english_components),
        ):
            assert table.keys() == baseline.keys(), locale
            for key, text in table.items():
                assert text.strip(), (locale, key)
                assert sorted(re.findall(r"%\((\w+)\)s", text)) == sorted(re.findall(r"%\((\w+)\)s", baseline[key]))


def test_rtl_isolates_numeric_values_in_kpis_and_authored_data_cells():
    payload = load_fixture_json("synthetic_daily")
    payload["meta"].update(language="ar-AE", dir="rtl")
    kpi = next(s for s in payload["sections"] if s["kind"] == "kpi_grid")
    kpi["items"][0]["value"] = "53 500 kWh"
    payload["sections"].append(
        {
            "kind": "data_table",
            "columns": ["مؤشر"],
            "rows": [[{"text": "18.2 °C"}], [{"text": "AHU-17"}]],
        }
    )
    document = ReportDocument.model_validate(payload)

    for html in (render_report(document), render_email(document)):
        for value in ("53 500 kWh", "18.2 °C", "AHU-17"):
            assert f"\u2068{value}\u2069" in html
    assert kpi["items"][0]["value"] == "53 500 kWh"


@pytest.mark.parametrize(
    ("language", "direction", "value_label", "unavailable"),
    [
        ("fr", "ltr", "12,50", "N/D"),
        ("ar-AE", "rtl", "\u206812.50\u2069", "غير متاح"),
    ],
)
def test_chart_gaps_and_decimals_use_the_report_locale(language, direction, value_label, unavailable):
    payload = load_fixture_json("synthetic_daily")
    payload["meta"].update(language=language, dir=direction)
    chart = next(s for s in payload["sections"] if s["kind"] == "trend_pair")["charts"][0]
    chart["series"][0]["value"] = 12.5
    chart["series"][1]["value"] = None
    document = ReportDocument.model_validate(payload)

    for html in (render_report(document), render_email(document)):
        assert f">{value_label}<" in html
        assert f">{unavailable}<" in html


def test_accent_gradient_and_logo_color_are_parameterized():
    payload = load_fixture_json("synthetic_daily")
    payload["meta"]["accent"] = {"gradient": ["#102030", "#203040", "#304050"], "logo_color": "#aabbcc"}
    rendered = render_report(ReportDocument.model_validate(payload))
    assert "linear-gradient(120deg, #102030, #203040 70%, #304050)" in rendered
    assert ".mast .logo span {\n        color: #aabbcc;" in rendered


@pytest.mark.parametrize("brand", [None, "", "Example Operations", "<b>Example & Company</b>"])
@pytest.mark.parametrize("paged", [False, True])
def test_report_branding_is_caller_supplied_on_every_surface(brand, paged):
    document = multipage_document() if paged else load_document("synthetic_daily")
    document.meta.logo_line = brand
    html = render_report(document)
    email = render_email(document)
    for output in (html, email):
        for forbidden in ("IFM", "NETIX", "©", "Platform → Reports → Verify"):
            assert forbidden not in output
        if brand:
            assert escape(brand) in output
            assert "<b>Example & Company</b>" not in output
        else:
            assert 'class="logo"' not in output
    if paged:
        kicker = f"{escape(brand)} · " if brand else ""
        expected = f'<div class="page-kicker">{kicker}{document.meta.asset.name}</div>'
        assert html.count(expected) == len(compose_pages(document))


def test_ai_insight_bold_markers_render_as_bold_and_escape_html():
    assert str(bold_markup("**a** and **b**\n**c**")) == "<b>a</b> and <b>b</b>\n<b>c</b>"
    assert str(bold_markup("<b>raw</b>")) == "&lt;b&gt;raw&lt;/b&gt;"
    payload = load_fixture_json("synthetic_daily")
    payload["sections"][5]["text"] = "Numbers are **grounded** & <i>safe</i>."
    rendered = render_report(ReportDocument.model_validate(payload))
    assert "Numbers are <b>grounded</b> &amp; &lt;i&gt;safe&lt;/i&gt;." in rendered


@pytest.mark.parametrize(
    ("dt", "locale", "direction", "tz", "expected"),
    [
        (datetime(2026, 6, 1, 7, 0), "en", "ltr", None, "01 Jun 2026 07:00"),
        (datetime(2026, 12, 31, 23, 59), "xx", "ltr", None, "31 Dec 2026 23:59"),
        (datetime(2026, 6, 1, 6, 30), "ar-AE", "rtl", "GST", "\u206601 \u2068يونيو\u2069 2026 06:30 GST\u2069"),
    ],
)
def test_display_datetime_formats_locale_and_direction(dt, locale, direction, tz, expected):
    assert display_datetime(dt, locale, direction, tz) == expected
