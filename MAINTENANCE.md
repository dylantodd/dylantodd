# Profile charts

[View the profile](https://github.com/dylantodd) · [Refresh runs](https://github.com/dylantodd/dylantodd/actions/workflows/activity.yml) · [GitHub contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)

## Refresh locally

Run these commands in the profile folder with Python 3.10+ and GitHub CLI signed in as **dylantodd**.

```powershell
py -3 -B scripts/render.py --update
py -3 -B -m unittest discover -s tests
```

The first command refreshes both the contribution calendar and the repository scan. It writes local files only. Use `--all` for a repository scan alone or `--refresh` for the calendar alone. Running without flags reproduces the current graphics offline.

## Public project map

Each circle counts public repositories under one owner. An orbiting dot represents one repository. Filled dots identify repositories with matching source files, and outlined dots represent the rest. Above 24 repositories, an arc shows the share with source. The map measures project counts, independent of contribution volume. Motion is decorative.

Only public owners listed in [scripts/atlas.py](scripts/atlas.py) appear, and only when they have a qualifying public repository. No private repository adds a dot or reveals an owner. An unlisted owner can still contribute to the language figures. The map and the language charts share a scan date.

## Contribution charts

The workflow reads the daily counts GitHub already shows signed-out visitors. Keep **Private contributions** enabled under **Contribution settings** on your GitHub profile. The calendar combines public work with anonymized private contributions. The chart follows that setting and cannot independently verify the visibility of each entry.

GitHub decides which work qualifies. The counts can include commits, issues, pull requests and reviews. A commit on an unmerged feature branch may be missing. Check account email attribution, the repository's default branch and GitHub's indexing delay if you notice a gap. Do not add the private activity feed to the calendar again. That would double-count work.

- The first chart uses 12 consecutive seven-day periods. Each date labels the first day of its week. The tallest week is amber. Dots represent contributions. In dense weeks the legend shows the sampling scale.
- Expand **Explore 52 weeks of contributions** to see the annual graphic when the map is present. The dial covers 52 seven-day periods. Start at the top and read clockwise. Each spoke represents a week. Longer strokes show busier weeks. The tiny inner dots mark days with activity. Amber marks the last 12 weeks.
- The cumulative line adds the same 52 weeks from left to right. The percentage measures how much of that total came in the last 12 weeks.
- The final date is yesterday in UTC at refresh. The figures use GitHub's own day assignments and omit the current partial day. GitHub's rolling annual heading can cover different dates.
- The SVGs use CSS animation. Static viewers and reduced-motion settings retain the complete plots. No scripts, external fonts, embedded analytics or third-party chart services are required.

## Updating the profile

The daily workflow runs at 08:17 UTC. It also runs on demand and after changes to the scripts or workflow reach the default branch. Pull requests only run offline checks. The default branch job can write its own generated files. Calendar collection uses no credentials.

The public calendar HTML is an undocumented interface. If GitHub changes the format or omits a day, the update stops and leaves the previous published charts intact. A drop over 10% on overlapping dates also stops the update. Check the signed-out profile and private sharing first. If the change is correct, run `py -3 -B scripts/render.py --refresh --accept-drop` locally and review the diff.

To run locally, use Python 3.10 or later in the repository root. On macOS or Linux, replace `py -3` with `python3`.

```powershell
py -3 -B -m unittest discover -s tests
py -3 -B scripts/render.py
```

The second command reproduces the current snapshot offline. Add `--refresh` to fetch a new calendar. Keep personal README edits outside the two activity markers.

## Public and private languages

The calendar has no file data. The two donuts appear together after a local scan. GitHub Desktop and GitHub CLI use separate logins. Install [GitHub CLI](https://cli.github.com/) and use the **dylantodd** account. Skip the login command if it is already active.

```powershell
gh auth login --hostname github.com --web
py -3 -B scripts/render.py --all
```

The scan uses the active local CLI account. It ignores environment token overrides. It reads repository metadata and file trees, never clones repositories or downloads source files. Check the counts printed in the terminal and confirm your organizations have granted CLI access. A repository entirely invisible to that login cannot be detected. A recognized partial SSO response, a truncated tree, no visible private projects or a drop in private project count stops the scan. Use `--all --accept-drop` only after checking an intentional coverage decrease.

The scan includes accessible personal, organization and collaborator repositories with an attributed commit on the default branch. It skips forks and internal repositories. It counts distinct recognized source bytes per visibility group and skips typical vendor and build outputs. Sites with `dist/index.html` are included. Templates and collaborators' code can contribute. Use these figures to describe repository contents. Individual authorship cannot be inferred.

The center of each ring counts repositories with recognized source. The arcs measure distinct file bytes. The Repos column counts each language once per repository, even if a file occurs in several projects. Counts can overlap because a repository can use multiple languages. For longer lists, Other combines smaller byte shares and omits the overlapping repository counts. Older scans omit the Repos column until the next local scan.

Review the aggregates in `snapshot.json` and the generated files before publishing. The snapshot contains public owner counts, language summaries, dates and daily totals. It omits private owner names, repository names, paths, commit IDs, email addresses and times of day. Keep the README, snapshot and generated SVGs together. The daily workflow preserves the local scan and requires no private credentials. Use `py -3 -B scripts/render.py --no-languages` to remove the inventory and the map together.

When updating an existing checkout, copy the files over the repository root. Keep the local `.git` directory. If your local snapshot is newer, keep it and rerun the local update. Put introductory text and links before the opening activity marker so they survive future refreshes.
