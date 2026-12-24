# Git history rewrite, 2026-12-24

This repository's history was rewritten before it was made public. This note
records what changed, so that the commit identifiers cited elsewhere in the
repository remain interpretable.

## What was removed

Three files, present in history from commit `289fdb7` and untracked again by
`07f4bee` and `43809c8`, were removed from every commit:

```
calabrian-longevity-agent/outputs/abstract/abstract.tex
calabrian-longevity-agent/outputs/abstract/abstract.pdf
calabrian-longevity-agent/outputs/abstract/acm_enhanced_metadata_draft.csv
```

They were the ACM BCB 2026 submission sources and the conference metadata form.
Each carried the individual email addresses of all five co-authors, and the
metadata form additionally carried a per-author city and state. Four of the five
co-authors were secondary-school students at the time of submission. That
contact information was collected for conference administration, not for
publication, so it is not distributed with the public repository.

## What was deliberately not removed

The manuscript's own author block — five author names, two institutional
affiliations, and one corresponding-author address (`asivaraman@imsa.edu`) —
remains in `paper/main.tex`, `paper/agenticls/arxiv_front.tex`, the built PDFs,
and the poster. That is the paper's authorship as it is published, and removing
it would anonymise the work in its own repository. The distinction drawn here is
between published authorship and private contact details, not between public and
non-public names.

## No tracked content changed

The rewrite removed only those three paths. Every branch's HEAD tree hash is
unchanged, which is the strongest available statement that no other file in any
branch was altered:

| Branch | HEAD tree before | HEAD tree after |
| --- | --- | --- |
| `master` | `32c0ed6a4ba79cc758ffd8175ff4183b83609d99` | `32c0ed6a4ba79cc758ffd8175ff4183b83609d99` |
| `paper/scripted-self-audit-reframe` | `a0e2b177abd527c415cca8cca7425146753df7c8` | `a0e2b177abd527c415cca8cca7425146753df7c8` |
| `neurips26-agenticls` | `7d47e55325337bee18258f6252f8e6b9f7f6b339` | `7d47e55325337bee18258f6252f8e6b9f7f6b339` |

Commit count is unchanged at 26. The three commits preceding `289fdb7` predate
the removed files and retain their original identifiers.

## Commit identifiers cited in experiment provenance

Each file in `paper/agenticls/experiments/results/` records the `git_commit` at
which it was produced. Those identifiers refer to the pre-rewrite history and no
longer resolve. The mapping is:

| Recorded in results | Current commit | Subject |
| --- | --- | --- |
| `bc3711693f8d88faba472c6051028bd81b084ffe` | `24e94d7a3ea88d3cc484bb0dacc7e9da749291d1` | stop the tectonic build from silently replacing the pdflatex-verified tarball |
| `af49af5de56b0d5041ce54bdf610d5b9f3d95392` | `8ee0f4721496b8a31490936b9eacfbc5dc2c389d` | resync the arXiv metadata, and keep the abstract inside the limit |
| `6a4ee51c6a3dbcaccb09e86c59dc623684a34d19` | `e9410c9491fb54559f32397c1152bc88ec52b2a1` | make the AgenticLS arXiv build verifiable with pdflatex, and fix two refs |
| `4f2f1ff484d16a719a6a5d72fe25d0aa17f4ab50` | `1ecd67a1193e366a38d393ca7887fcb1e9de8fa5` | make the artifact index resolve, and stop promising supplementary material |
| `d457fc5d05c22421893e036f821a1d8524917697` | `5f7dda0b8128bdc7deeec0afe7a1c3952640c212` | E6 scores E3 on patterns it was not written against |

The recorded values were not edited. They state the commit at which each
experiment actually ran, which is a fact about the run, and rewriting them to
the new identifiers would misreport provenance rather than preserve it. This
table is the correction instead.

## Verification performed

Every blob in the rewritten object store (162 blobs, reachable and unreachable)
was scanned for the four non-corresponding author addresses, including inside
inflated PDF streams, after `git gc --prune=now`. No match remained. The three
removed paths are touched by zero commits on any branch.
