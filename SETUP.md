# Profile README setup

This folder is a complete, ready-to-push profile README repository. It includes the README, all generated and source assets, scripts, dependencies, and both update workflows.

## Install it in your GitHub profile repository

1. Create or open the repository named exactly after your GitHub username, for example `TheManishCode/TheManishCode`.
2. Copy the contents of this folder into that repository's root. Keep `requirements.txt` and the `.github`, `assets`, and `scripts` directories in place.
3. Commit and push the files to the default branch (`main` or `master`).
4. In the repository, open **Settings → Actions → General** and allow GitHub Actions to write repository contents if that permission is disabled.
5. Open **Actions** and manually run **Refresh profile README graphics** and **Generate Snake** once.

All README images live in `assets/`, including both mixtape SVGs. The QR in the About artwork encodes `https://manishp.dev` and displays the GitHub profile avatar used at generation time.

## Files and jobs

- `README.md` is the profile page.
- `assets/workstation.gif` is the manually supplied hero animation. Keep it in `assets/`.
- `assets/*.svg` are the generated profile, project, language, and About graphics. They are committed with the README so GitHub can render them directly.
- `assets/mixtape.svg` and `assets/mixtape-light.svg` are generated from public GitHub repository and contribution data.
- `scripts/generate_mixtape.py` and `scripts/generate_readme_assets.py` fetch profile data and write the SVG assets.
- `scripts/templates/` contains the source artwork used by those generators.
- `.github/workflows/update-mixtape.yml` refreshes the generated SVGs and commits changes daily.
- `.github/workflows/snake.yml` generates light and dark contribution snake SVGs and publishes them to the `output` branch. The README loads the dark SVG from that branch.

The scheduled workflow uses the repository owner as the GitHub username by default. To generate another public profile, set the repository variable `MIXTAPE_USERNAME` to that username.

## Generate the data assets locally

Run these commands from the repository root with Python 3:

```sh
python -m pip install -r requirements.txt
GITHUB_USERNAME=TheManishCode python scripts/generate_mixtape.py
GITHUB_USERNAME=TheManishCode python scripts/generate_readme_assets.py
```

Set `GITHUB_TOKEN` to a GitHub token when running locally if you need higher API rate limits. The Actions workflow supplies its own token.

## Preview

Open `README.md` on GitHub after pushing. GitHub renders the Markdown and the relative SVG assets there; an SVG or HTML preview outside GitHub can differ slightly in fonts and animation support.
