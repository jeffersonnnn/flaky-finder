from github_annotations import Annotation, escape_data, escape_property


def test_escape_data_encodes_percent_first():
    assert escape_data("100%\n") == "100%25%0A"
    assert escape_data("%0A") == "%250A"


def test_escape_data_leaves_colons_and_commas():
    assert escape_data("a:b,c") == "a:b,c"


def test_escape_property_encodes_separators():
    assert escape_property("a:b,c\r") == "a%3Ab%2Cc%0D"


def test_render_escapes_title_and_message():
    ann = Annotation(message="line1\nline2", title="x,y:z")
    assert ann.render() == "::warning title=x%2Cy%3Az::line1%0Aline2"


def test_non_string_values_are_coerced():
    assert escape_data(42) == "42"
