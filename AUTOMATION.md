# Cosmic engineering portfolio system

The profile uses original, repository-owned SVG artwork under `assets/`. `assets/design-system.yml` defines the shared palette, typography, texture, and card rules. The geometric M identity set lives under `assets/logos/`; `avatar-ready.svg` is only an export candidate, and the account avatar is left alone.

## Gallery controls

Edit `config/projects.yml`:

- `featured_repositories` controls the curated cards and their order.
- `excluded_repositories` hides specific repositories.
- `recent_limit`, `mission_log_limit`, and `constellation_limit` bound generated sections.
- `category_overrides` corrects automatic classifications.
- `description_overrides`, `homepage_overrides`, and `preview_image_overrides` provide reviewed presentation details.
- `status_overrides` sets lifecycle labels. An absent status is displayed as `Not set`.
- `research_projects` contains manual research cards. Each entry requires a title and research question; findings appear only when supplied by the owner.
- `quality_report_limit` controls the number of repositories shown in the full audit report and README summary.

Featured projects stay curated. The recent gallery prioritizes eligible non-featured public repositories, then fills open slots with the newest featured projects. It can include empty public repositories; private repositories, forks, archived repositories, and configured exclusions are skipped. Empty repositories also appear in the readiness audit.

## Generated features

- **Project constellation:** textured SVG grouped into six engineering and computing domains. Every visible node has a matching repository link listed below the map. Additional projects remain in the repository archive.
- **Mission log:** chronological creation-date timeline with domain, configured status, summary, repository, and demo link when available.
- **Project DNA:** repository cards show metadata from GitHub, including category, language, topics, creation/update dates, stars, forks, status, and demo link when available.
- **Readiness audit:** checks README, description, topics, relevant preview/demo, `.gitignore`, configured status, empty state, and relative README links. It writes `reports/portfolio-quality.md` and a compact README summary. External URLs are not probed, and unavailable API checks are labelled unavailable.
- **Research division:** cards come only from manually maintained configuration; the updater does not invent results, datasets, methods, or publications.
- **Logo exports:** `scripts/export_logo_png.py` creates a transparent primary PNG and a square avatar-ready PNG from local vector geometry, with only Python's standard library.

When a suitable README image is found in the same public repository, the updater copies it to `assets/previews/`. External-hosted README images are ignored; category artwork remains the fallback.

## Workflow and safety

`.github/workflows/update-portfolio.yml` runs every six hours at minute 17 UTC, on relevant repository changes, and by manual dispatch. It uses the built-in `GITHUB_TOKEN` with `contents: write`; it does not need a personal token. The workflow fetches and rebases onto the latest `main` before pushing generated files, so concurrent manual commits do not cause avoidable push rejections. Third-party actions use versioned upstream releases. A bot-actor guard prevents the generated commit from re-triggering the workflow.

The updater changes only the README sections between `AUTO-*` marker pairs. It fetches and validates required repository data before writing. API failures stop the run without changing the README or artwork; exhausted rate limits are reported explicitly. External links are left unverified rather than called broken.

Run checks locally with `python -m unittest discover -s tests -v`. Generate the PNG logos with `python scripts/export_logo_png.py`. For offline preview data, use `python scripts/update-project-gallery.py --repositories-file fixture.json`.
