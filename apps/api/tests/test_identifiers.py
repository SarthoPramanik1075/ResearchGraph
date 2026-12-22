"""Reading pasted DOIs, arXiv IDs and OpenAlex IDs."""

import pytest
from researchgraph_api.identifiers import Identifier, parse_identifier


@pytest.mark.parametrize(
    "text",
    [
        "10.1109/CVPR.2016.90",
        " 10.1109/cvpr.2016.90 ",
        "doi:10.1109/cvpr.2016.90",
        "DOI: 10.1109/cvpr.2016.90",
        "https://doi.org/10.1109/cvpr.2016.90",
        "http://dx.doi.org/10.1109/cvpr.2016.90",
        "doi.org/10.1109%2Fcvpr.2016.90",
    ],
)
def test_dois(text):
    assert parse_identifier(text) == Identifier("doi", "10.1109/cvpr.2016.90")


@pytest.mark.parametrize(
    "text",
    [
        "1512.03385",
        "1512.03385v2",
        "arXiv:1512.03385",
        "arxiv: 1512.03385v1",
        "https://arxiv.org/abs/1512.03385",
        "https://arxiv.org/pdf/1512.03385v3",
        "https://arxiv.org/pdf/1512.03385.pdf",
        "http://export.arxiv.org/abs/1512.03385",
    ],
)
def test_new_style_arxiv_ids(text):
    assert parse_identifier(text) == Identifier("arxiv", "1512.03385")


def test_old_style_and_five_digit_arxiv_ids():
    assert parse_identifier("hep-th/9711200v3") == Identifier("arxiv", "hep-th/9711200")
    assert parse_identifier("math.GT/0309136") == Identifier("arxiv", "math.GT/0309136")
    assert parse_identifier("2401.12345") == Identifier("arxiv", "2401.12345")
    assert parse_identifier("0704.0001") == Identifier("arxiv", "0704.0001")
    assert parse_identifier("1412.6980") == Identifier("arxiv", "1412.6980")  # Adam


def test_arxiv_dois_stay_dois():
    # OpenAlex knows these as DOIs; the record also carries the arXiv ID.
    assert parse_identifier("10.48550/arXiv.1512.03385") == Identifier(
        "doi", "10.48550/arxiv.1512.03385"
    )


@pytest.mark.parametrize("text", ["W2949650786", "w2949650786", "https://openalex.org/W2949650786"])
def test_openalex_ids(text):
    assert parse_identifier(text) == Identifier("openalex", "W2949650786")


@pytest.mark.parametrize(
    "text",
    [
        "",
        "resnet",
        "10.1109",
        "1512.0338",
        "1412.69800",
        "0612.1234",
        "12345.67890",
        "W",
        "../works/W1",
        "11.1/x",
    ],
)
def test_other_text_is_not_an_identifier(text):
    assert parse_identifier(text) is None
