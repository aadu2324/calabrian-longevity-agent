# Reference verification record

Every citation added to `references.bib` for the Related Work rewrite was
checked against its primary source before being written into the file. This
record exists because a sibling project was desk-rejected for hallucinated
references; the rule for this paper is that no citation enters the bibliography
on recall alone.

Verified 2026-12-22. Fields below are quoted from the pages as they rendered
on that date.

## Sources used

- arXiv abstract pages (`arxiv.org/abs/<id>`) — title, author order, version
  dates, subject class, Comments line.
- `neurips.cc/virtual/2026/<id>` — the venue's own listing for the workshop
  poster.
- dblp's curated record, read in a browser — venue string, pages, DOI, entry
  type. Used because `dl.acm.org` returns HTTP 403 to automated clients and
  `dblp.org` serves an Anubis bot-protection page to them, so neither could be
  read by fetching.

## Entries

### `luo2025automate`
- **Title:** The More You Automate, the Less You See: Hidden Pitfalls of AI
  Scientist Systems
- **Authors, in order:** Ziming Luo; Atoosa Kasirzadeh; Nihar B. Shah
- **arXiv:** 2509.08713, primary class cs.AI (also cs.DL)
- **v1:** 10 Sep 2025. **Latest:** v2, 20 Dec 2025.
- **Comments line (verbatim):** `NeurIPS 2025 AI4Science (Spotlight)`
- No venue DOI or journal ref on the page; the only DOI shown is the
  arXiv-issued `10.48550/arXiv.2509.08713`.

### `paul2026reproducible`
- **Title:** Reproducible by Construction, Wrong by Construction: The Price of
  Catching an AI Scientist's Error
- **Authors, in order:** Kevin Paul; Elias Lumer; Sahil Sen
- **Venue (verbatim):** "Poster in Workshop: AI for Science: Verification in
  the Age of AI Scientists", NeurIPS 2026
- **Format:** Poster. **OpenReview:** `forum?id=l1ouXTlJ1I`
- OpenReview itself was bot-gated on both `/forum` and `api2.openreview.net`;
  the metadata above comes from the NeurIPS venue page, not OpenReview.

### `yang2022leakage`
- **Title:** Data Leakage in Notebooks: Static Detection and Better Processes
- **Authors, in order:** Chenyang Yang; Rachel A. Brower-Sinning; Grace A.
  Lewis; Christian Kästner
- **Venue (from dblp's BibTeX, verbatim):** `37th {IEEE/ACM} International
  Conference on Automated Software Engineering, {ASE} 2022, Rochester, MI,
  USA, October 10-14, 2022`
- **Pages:** 30:1--30:12. **Publisher:** ACM. **Year:** 2022.
- **DOI:** 10.1145/3551349.3556918 (confirmed in dblp's record; the ACM
  landing page itself refuses automated fetches)
- **Entry type:** `inproceedings`. Also exists as CoRR abs/2209.03345 (2022).

### `korkmaz2026bioleak`
- **Title:** bioLeak: Leakage-Aware Modeling and Diagnostics for Machine
  Learning in R
- **Author:** Selçuk Korkmaz (sole author)
- **arXiv:** 2604.10965, primary class stat.CO (also cs.LG, stat.AP, stat.ML)
- **v1:** 13 Apr 2026, v1 only. **Comments:** `35 pages, 4 figures`
- No venue named anywhere on the page.

### `vangala2025dependency`
- **Title:** AI-Generated Code Is Not Reproducible (Yet): An Empirical Study
  of Dependency Gaps in LLM-Based Coding Agents
- **Authors, in order:** Bhanu Prakash Vangala; Ali Adibifar; Ashish Gehani;
  Tanu Malik
- **arXiv:** 2512.22387, primary class cs.SE (also cs.AI, cs.MA)
- **v1:** 26 Dec 2025. **Latest:** v3, 23 Mar 2026.
- No Comments, journal ref, or venue DOI on the page.

## Claims corrected during verification

Two things recorded in working notes did not survive checking, and neither
reached the paper:

1. **A "~30% of notebooks" figure attributed to Yang et al.** The arXiv
   abstract states only: "Our evaluation shows that our analysis accurately
   detects data leakage and that such leakage is pervasive among over 100,000
   analyzed public notebooks." No fraction or percentage appears on the
   abstract page. The paper quotes the verbatim phrase and gives no
   percentage.
2. **"ASE 2022" asserted from the DOI.** The DOI redirects to an ACM page that
   returns 403, so the venue was unverified until dblp's record was read in a
   browser. The citation was not written until then.

## How to re-check

The arXiv and NeurIPS pages can be fetched directly. For the ASE entry, open
`https://dblp.org/rec/conf/kbse/YangBLK22.html?view=bibtex` in a browser —
automated fetching of that host returns a bot-protection page, not the record.
