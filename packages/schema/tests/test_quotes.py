import pytest
from researchgraph_schema import FIELD_NAMES, ExtractedItem, PaperExtraction, QuoteProblem
from researchgraph_schema.quotes import check_extraction, check_item, check_quote

PAGES = [
    "We propose a simple network archi-\ntecture, the Transformer.\n"
    "It is a state-of-\nthe-art model.",
    "We trained on the WMT 2014 dataset.\nThe ﬁnal model reaches 28.4 BLEU.\n"
    "We call this model “GPT-\n3” for short. Our results are limited to",
    "two languages only.\nWe trained on ImageNet for 1-2 days.",
]


def item(quote: str, page: int = 1) -> ExtractedItem:
    return ExtractedItem(value="a value", quote=quote, page=page, section=None)


@pytest.mark.parametrize(
    ("quote", "page"),
    [
        ("We trained on the WMT 2014 dataset.", 2),
        ("We propose a simple network architecture, the Transformer.", 1),  # split word
        ("It is a state-of-the-art model.", 1),  # real hyphen at a line end
        ("The final model reaches 28.4 BLEU.", 2),  # ligature
        ('We call this model "GPT-3" for short.', 2),  # curly quotes, hyphen before a digit
        ("We  trained on\nthe WMT 2014 dataset.", 2),  # different spacing
        ('We call this model "GPT- 3" for short.', 2),  # line end copied as a space
        ("We propose a simple network archi- tecture, the Transformer.", 1),
    ],
)
def test_finds_real_quotes_despite_page_layout(quote, page):
    result = check_quote(quote, page, PAGES)
    assert (result.verified, result.page, result.problem) == (True, page, None)


@pytest.mark.parametrize(
    "quote",
    [
        "We trained on the COCO 2014 dataset.",  # invented
        "We trained using the WMT 2014 dataset.",  # one word changed
        "The final model reaches 28.5 BLEU.",  # number changed
        "The model reaches 28.4 BLEU.",  # word left out
        "We propose a simple ... the Transformer.",  # shortened
        "reaches 28.4 BLEU. We trained on the WMT",  # wrong order
        "We trained on Image",  # cuts a word in half
        "We trained on ImageNet for 12 days.",  # "1-2" is not "12"
    ],
)
def test_rejects_quotes_that_are_not_in_the_paper(quote):
    result = check_quote(quote, 2, PAGES)
    assert (result.verified, result.problem) == (False, QuoteProblem.NOT_FOUND)


def test_ignores_spacing_except_between_digits():
    pages = ["We follow earlier work [2, 19] with d model = 512 and scores 1 2 and 34."]
    assert check_quote("We follow earlier work [2,19] with dmodel = 512", 1, pages).verified
    assert not check_quote("dmodel = 512 and scores 12 and 34.", 1, pages).verified
    assert not check_quote("dmodel = 512 and scores 1 2 and 3 4.", 1, pages).verified


@pytest.mark.parametrize("quote", ["", "   ", "We trained on", "..."])
def test_rejects_quotes_too_short_to_prove_anything(quote):
    result = check_quote(quote, 2, PAGES)
    assert (result.verified, result.problem) == (False, QuoteProblem.TOO_SHORT)


def test_finds_a_quote_that_continues_on_the_next_page():
    assert check_quote("Our results are limited to two languages only.", 2, PAGES).page == 2


@pytest.mark.parametrize("claimed_page", [1, 3, 0, -5, 99])
def test_corrects_a_wrong_page(claimed_page):
    checked = check_item(item("We trained on the WMT 2014 dataset.", claimed_page), PAGES)
    assert (checked.verified, checked.page, checked.page_corrected) == (True, 2, True)


def test_keeps_the_claimed_page_when_the_quote_is_on_several():
    pages = ["The same sentence appears twice."] * 3
    checked = check_item(item("The same sentence appears twice.", 2), pages)
    assert (checked.page, checked.page_corrected) == (2, False)


def test_keeps_unverified_items_and_marks_them():
    real = item("We trained on the WMT 2014 dataset.", 2)
    invented = item("We trained on ten billion images.", 7)
    extraction = PaperExtraction(
        **{name: [] for name in FIELD_NAMES if name != "datasets"}, datasets=[real, invented]
    )
    first, second = check_extraction(extraction, PAGES).datasets
    assert (first.verified, first.problem) == (True, None)
    assert (second.verified, second.problem) == (False, QuoteProblem.NOT_FOUND)
    assert (second.page, second.page_corrected) == (7, False)


def test_locate_points_at_the_original_characters():
    from researchgraph_schema.quotes import locate

    page = "Intro.\nWe train a resid-\nual network on the ﬁrst  split of ImageNet. Then more."
    start, end = locate("We train a residual network on the first split of ImageNet.", page)
    assert page[start:end] == "We train a resid-\nual network on the ﬁrst  split of ImageNet."


def test_locate_says_none_when_the_quote_is_not_on_the_page():
    from researchgraph_schema.quotes import locate

    assert locate("a sentence from another page", "Only this text is here.") is None


def test_names_from_tables_are_found_as_whole_words():
    from researchgraph_schema.quotes import find_name

    page = "Table 2: Results\nMethod  Acc\nE5-small 81.2\nResNet-152 78.6"
    start, end = find_name("E5-small", page)
    assert page[start:end] == "E5-small"
    assert find_name("ResNet-15", page) is None  # not a whole word
    assert find_name("X", page) is None
    assert find_name("BERT", page) is None
