# Portfolio gallery automation

The profile repository owns its banner, texture strips, dividers, telemetry card, and generated project art under `assets/`. No README image depends on a badge or stats host. When a selected project's README contains a usable image in that same public repository, the updater copies one small image into `assets/previews/` and points the gallery at the local copy. Images hosted elsewhere are skipped.

## Curating the gallery

Edit `config/projects.yml`:

- Put repository names in `featured_repositories` to keep them in the large, curated section. Order in this list controls display order.
- Put names in `excluded_repositories` to hide them.
- Set `recent_limit` to control the recent-project count.
- Use `category_overrides` when automatic classification needs correction.
- Use `description_overrides`, `homepage_overrides`, and `preview_image_overrides` for manual copy, demo links, or an image already stored under `assets/`.
- Add `featured_details` for featured-card categories and technology labels.

The updater fetches only public repositories, and filters forks, archived projects, empty repositories, and configured exclusions. New repositories appear in the recent gallery after the daily check; they do not displace the curated list. The profile links to the complete repository archive.

## Workflow behavior

`.github/workflows/update-portfolio.yml` runs daily at 00:17 UTC, on configuration/code pushes, and by manual dispatch. It uses GitHub's public repository API and the built-in `GITHUB_TOKEN`; no personal token or paid image service is needed. It writes only between the two generated README marker pairs and replaces deterministic artwork under `assets/`. It commits only when the generated output changes.

If the repository-list API or README markers fail validation, the updater stops before writing README or artwork. README-image lookup is optional: non-image, oversized, external, or unavailable previews fall back to a local category graphic.

Run checks with `python -m unittest discover -s tests -v`. For an offline preview, pass a JSON repository fixture with `python scripts/update-project-gallery.py --repositories-file fixture.json`.
