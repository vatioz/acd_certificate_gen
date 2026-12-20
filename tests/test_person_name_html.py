from data_utils import format_person_name_html


def test_name_with_html_is_escaped():
    html = format_person_name_html("<img src=x onerror=alert(1)>", "female", True)

    assert "<img" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_name_cannot_break_out_of_span_attributes():
    html = format_person_name_html("x' onmouseover='alert(1)", "male", True)

    assert "onmouseover='" not in html
    assert "x&#x27; onmouseover=&#x27;alert(1)" in html


def test_plain_name_rendered_with_gender_colour_and_warning():
    assert format_person_name_html("Jan Novák", "male", False) == (
        "⚠️ 🔵 <span style='color: #1976D2; font-weight: 500;'>Jan Novák</span>"
    )
    assert format_person_name_html("Marie Dvořáková", "female", True) == (
        "🔴 <span style='color: #C2185B; font-weight: 500;'>Marie Dvořáková</span>"
    )
