import pytest

from netix_render.renderer import render_email
from tests.support import assert_matches_snapshot, load_document

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("name", "expected_fragments"),
    [
        ("synthetic_daily", ("background: #0e1320", "Value (MWh)", ">2.00<", ">Wed<")),
        ("synthetic_weekly", ("80%", "30 h (50%)")),
        ("synthetic_monthly", ("3 / 4 samples",)),
    ],
)
def test_email_variant_is_safe_inlined_and_matches_snapshot(name, expected_fragments):
    email = render_email(load_document(name))
    assert "<svg" not in email
    assert "<style" not in email
    assert "display: flex" not in email
    assert 'style="' in email
    for fragment in expected_fragments:
        assert fragment in email
    assert_matches_snapshot(f"{name}_email.html", email)
