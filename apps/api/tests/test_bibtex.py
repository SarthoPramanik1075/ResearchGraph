"""Reading and writing BibTeX, and getting the same papers back after a round trip."""

from researchgraph_api.bibtex import parse_bibtex, to_bibtex

ZOTERO = r"""
@inproceedings{he_deep_2016,
	address = {Las Vegas, NV, USA},
	title = {Deep {Residual} {Learning} for {Image} {Recognition}},
	doi = {10.1109/CVPR.2016.90},
	booktitle = {2016 {IEEE} {Conference} on {Computer} {Vision} and {Pattern}
		{Recognition} ({CVPR})},
	author = {He, Kaiming and Zhang, Xiangyu and Ren, Shaoqing and Sun, Jian},
	month = jun,
	year = {2016},
	keywords = {vision; baseline},
}
"""

SCHOLAR = r"""
@article{vaswani2017attention,
  title={Attention is all you need},
  author={Vaswani, Ashish and Shazeer, Noam and Parmar, Niki},
  journal={arXiv preprint arXiv:1706.03762},
  year={2017}
}
@article{vaswani2017attention,
  title={Attention is all you need (copy)},
  author={Vaswani, Ashish},
  year={2017}
}
"""

DBLP = r"""
@article{DBLP:journals/corr/HeZRS15,
  author       = {Kaiming He and
                  Xiangyu Zhang},
  title        = {Deep Residual Learning for Image Recognition},
  journal      = {CoRR},
  volume       = {abs/1512.03385},
  year         = {2015},
  eprinttype    = {arXiv},
  eprint       = {1512.03385},
  url          = {http://arxiv.org/abs/1512.03385},
}
"""


def test_zotero_export():
    (entry,), problems = parse_bibtex(ZOTERO)
    assert problems == []
    assert entry.title == "Deep Residual Learning for Image Recognition"
    assert entry.authors == ["Kaiming He", "Xiangyu Zhang", "Shaoqing Ren", "Jian Sun"]
    assert entry.year == 2016
    assert entry.venue == "2016 IEEE Conference on Computer Vision and Pattern Recognition (CVPR)"
    assert entry.type == "conference-paper"
    assert entry.doi == "10.1109/cvpr.2016.90"
    assert entry.tags == ["vision", "baseline"]


def test_google_scholar_export_with_a_repeated_key():
    entries, problems = parse_bibtex(SCHOLAR)
    assert problems == []
    assert [e.title for e in entries] == [
        "Attention is all you need",
        "Attention is all you need (copy)",
    ]
    assert entries[0].arxiv_id == "1706.03762"
    assert entries[0].venue == "arXiv preprint arXiv:1706.03762"


def test_dblp_export():
    (entry,), _ = parse_bibtex(DBLP)
    assert entry.authors == ["Kaiming He", "Xiangyu Zhang"]
    assert entry.arxiv_id == "1512.03385"
    assert entry.venue == "CoRR"


def test_names_in_every_form():
    (entry,), _ = parse_bibtex(
        r"@misc{x, title={T}, author={{Google Research} and von Neumann, John and "
        r"King, Jr, Martin Luther and Jean-Luc Picard and M{\"u}ller, J{\"o}rg and "
        r"{Smith, Barney and Co.}}}"
    )
    assert entry.authors == [
        "Google Research",
        "John von Neumann",
        "Martin Luther King Jr",
        "Jean-Luc Picard",
        "Jörg Müller",
        "Smith, Barney and Co.",
    ]


def test_broken_entries_are_reported_and_the_rest_imported():
    entries, problems = parse_bibtex(
        "@misc{a, title={One}}\n@article{bad, title = {Unclosed\n@misc{c, title={Three}}"
    )
    assert [e.title for e in entries] == ["One", "Three"]
    assert len(problems) == 1
    assert problems[0].entry == "line 2"


def test_other_text_is_ignored():
    entries, problems = parse_bibtex("Just some notes.\n% a comment\n@comment{hello}")
    assert entries == [] and problems == []


def test_odd_fields():
    (entry,), _ = parse_bibtex(
        r"@misc{x, title={  Spaces   and" + "\n" + r"  lines }, year={circa 2019a}, "
        r"doi={https://doi.org/10.1000/a\_b}, keywords={, nlp, NLP, x}, openalex={W123}}"
    )
    assert entry.title == "Spaces and lines"
    assert entry.year == 2019
    assert entry.doi == "10.1000/a_b"
    assert entry.tags == ["nlp", "x"]
    assert entry.openalex_id == "W123"
    assert entry.type is None


def paper(**fields):
    base = {
        "openalex_id": None,
        "doi": None,
        "arxiv_id": None,
        "title": "A title",
        "authors": [],
        "year": None,
        "venue": None,
        "type": None,
        "abstract": None,
        "tags": [],
    }
    return base | fields


TRICKY = [
    paper(
        openalex_id="W2949650786",
        doi="10.48550/arxiv.1512.03385",
        arxiv_id="1512.03385",
        title="Deep Residual Learning for Image Recognition",
        authors=["Kaiming He", "Xiangyu Zhang"],
        year=2015,
        venue="arXiv",
        type="preprint",
        abstract="Deeper neural networks are more difficult to train.",
        tags=["vision", "baseline"],
    ),
    paper(
        title=r"50% of {braces}, a_b & c#d $x^2$ ~ back\slash -- en --- em",
        authors=["Jörg Müller", "Google, Inc.", "Smith and Wesson", "Ludwig van Beethoven"],
        year=2020,
        venue="Proc. A & B",
        type="conference-paper",
        doi="10.1023/a:1026654312961",
        tags=["c++", "q&a"],
    ),
    paper(title="Thesis", type="dissertation", venue="MIT"),
    paper(title="A chapter", type="book-chapter", venue="Handbook", authors=["Ann Lee"]),
    paper(title="Old style", arxiv_id="hep-th/9711200", type="article", venue="Adv. Theor."),
]


def test_export_then_import_gives_the_same_papers():
    entries, problems = parse_bibtex(to_bibtex(TRICKY))
    assert problems == []
    assert len(entries) == len(TRICKY)
    for original, entry in zip(TRICKY, entries, strict=True):
        got = {name: getattr(entry, name) for name in original}
        assert got == original


def test_keys_are_readable_and_unique():
    text = to_bibtex([TRICKY[0], TRICKY[0], paper(title="The art", authors=["Émile Zola"])])
    keys = [line.split("{", 1)[1].rstrip(",") for line in text.splitlines() if line.startswith("@")]
    assert keys == ["he2015deep", "he2015deepa", "zolaart"]


def test_export_of_nothing_is_empty():
    assert to_bibtex([]) == ""
