import pytest

from donor_compass.widget import PLACEHOLDER, as_global, call_list_html, versioned_uri


def test_as_global_rewrites_the_export_list() -> None:
    bundle = "const a=1,b=2;export{a as App,b};\n"
    assert as_global(bundle) == "const a=1,b=2;globalThis.ExtApps={App:a,b:b};"


def test_as_global_needs_an_export_list() -> None:
    with pytest.raises(ValueError, match="no trailing export list"):
        as_global("const a = 1;")


def test_call_list_html_inlines_the_runtime() -> None:
    page = call_list_html()
    assert PLACEHOLDER not in page
    assert "globalThis.ExtApps={" in page
    assert "callServerTool" in page


def test_uri_changes_whenever_the_page_changes() -> None:
    first = versioned_uri("<p>one</p>")
    assert first.startswith("ui://donor-compass/call-list.")
    assert first == versioned_uri("<p>one</p>")
    assert first != versioned_uri("<p>two</p>")
