# Project Site Overview

The Emergence Foundry project site holds the research and engineering documentation for the Foundry. It is built with **Quarto**, which converts `.qmd` files into a static website. `_quarto.yml` defines the navbar, theme, and output folder (`docs/`, which GitHub Pages serves).

## Pages

- **Home**: `index.qmd`
- **Research** menu (`research/`):
  - `direction.qmd`: guiding question, candidate research questions, assumptions, open issues
  - `architecture.qmd`: current architecture, lifecycles, target architecture, design decisions
  - `methodology.qmd`: experiment methodology, metrics, reproducibility, protocol template
  - `benchmarks/`: one page per benchmark definition (e.g. `rq1-deadline-allocation.qmd`)
  - `results.qmd`: log of recorded results (clean commit + manifest only)
  - `literature.qmd`: literature review plan and reviewed sources
  - `engineering-notes.qmd`: engineering observations and lessons learned
  - `roadmap.qmd`: phased roadmap with exit criteria
- **About**: `about.qmd`
- **Research Paper**: `paper.qmd`

## Where things go

| Material | Location |
|---|---|
| New benchmark or experimental protocol | `research/benchmarks/<name>.qmd` (use the template in `methodology.qmd`) |
| A recorded result | An entry in `research/results.qmd` |
| A design decision | A new DR entry at the end of `research/architecture.qmd` |
| A source you have read | `references.bib` plus a mention in `research/literature.qmd` |
| Lessons learned | `research/engineering-notes.qmd` |

## Other files and folders

- `images/`: images used by the site (e.g. `images/design/` for architecture diagrams)
- `references.bib`: shared bibliography. Only add sources you have read, and check the details against the publisher.
- `pdf-header.tex`: running header for the PDF build of the paper
- `docs/`: rendered site output (`quarto render`); committed and published by the GitHub workflow

## Working on the site

Install Quarto: <https://quarto.org/docs/get-started/>

```bash
quarto preview   # live local preview
quarto render    # render the whole site into docs/
```

## Publishing

`.github/workflows/gh-pages.yml` pushes the committed `project-site/docs/` folder to the `gh-pages` branch on every push to `main`. It does not build the site, so run `quarto render` before pushing.

Manual publish:

```bash
quarto publish gh-pages
```
