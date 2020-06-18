"""Writes constitution/constitution/notes.json: the official notes of the Nepal Law Commission's English edition
of the Constitution of Nepal (cover list of amendments, and the amendment footnotes).

    python -X utf8 tools/constitution/notes.py --repo DIR [--text FILE]

--text: a plain-text dump of the edition's PDF (e.g. `pdftotext -layout`), pages separated by form feeds. When
given, every note is checked against it (the note text must occur on the stated page) and "N/N match" is printed.
The edition marks its footnotes with symbols that do not survive text extraction, so each footnote is recorded
against the provisions printed on its page. Standard library only.
"""
import argparse
import json
import os
import re

SOURCE = "https://giwmscdnone.gov.np/media/files/Constitution%20of%20Nepal%20(2nd%20amd.%20English)_xf33zb3.pdf"
PAGE_URL = "https://lawcommission.gov.np/content/13437/nepal-s-constitution/"
SHA256 = "13e93bd7caf254c49229b09bf8b3a9ca8f7d4d8a2c5cc1c077150f553cab2176"
# (page of the PDF, provision, official note text)
NOTES = [
    (1, "Constitution (cover)", "Date of Publication in Nepal Gazette September 20, 2015"),
    (1, "Constitution (cover)", "The Constitution of Nepal (First Amendment), 2016 February 28, 2016"),
    (1, "Constitution (cover)", "The Constitution of Nepal (Second Amendment), 2020 June 18, 2020"),
    (19, "Articles 41-42 (footnote on the page that prints them)", "Amended by the First Amendment."),
    (46, "Articles 83-84 (footnote on the page that prints them)", "Amended by the First Amendment."),
    (168, "Article 286 (footnote on the page that prints it)", "Amended by the First Amendment."),
    (168, "Article 286 (footnote on the page that prints it)", "Inserted by the First Amendment."),
    (189, "Schedule-3 (footnote on the page that prints it)", "Amended by the Second Amendment."),
]


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--text")
    a = ap.parse_args()
    if a.text:
        pages = open(a.text, encoding="utf-8").read().split("\f")
        ok = sum(norm(t) in norm(pages[p - 1]) for p, _, t in NOTES)
        print("%d/%d match" % (ok, len(NOTES)))
        if ok != len(NOTES):
            raise SystemExit("mismatch")
    data = {
        "source": {"publisher": "Nepal Law Commission (lawcommission.gov.np)", "url": SOURCE, "page": PAGE_URL,
                   "sha256": SHA256},
        "status": [],
        "notes": [{"provision": prov, "note": text, "source": "%s#page=%d" % (SOURCE, p)} for p, prov, text in NOTES],
    }
    out = os.path.join(a.repo, "constitution", "constitution", "notes.json")
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
