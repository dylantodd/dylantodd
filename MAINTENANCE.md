# Profile charts

[View the profile](https://github.com/dylantodd) · [Check refresh runs](https://github.com/dylantodd/dylantodd/actions/workflows/activity.yml)

## Refresh locally

Copy the update into the existing profile folder, including `.github`. Preserve your local README, snapshot, assets and Git history. Run these commands in PowerShell from the folder containing `README.md`. Use Python 3.10 or later and GitHub CLI signed in as **dylantodd**.

```powershell
gh auth status
py -3 -B scripts/render.py --update
py -3 -B -m unittest discover -s tests
```

Wait for **Profile ready** and **OK**. Review the repository counts, the four SVGs, `README.md` and `snapshot.json` together. The local commands only read from GitHub and write to this folder. Put introductory text and links outside the two activity markers in the README.

The first `--update` replaces any earlier commit-only series with GitHub contributions and rebuilds the inventory. The previous local exclusion file is ignored. No setup prompt is needed. GitHub Desktop and the CLI keep separate logins. To sign in, run `gh auth login --hostname github.com --web`. To select an existing login, use `gh auth switch --hostname github.com --user dylantodd`.

| Run with `py -3 -B scripts/render.py` | Result |
| --- | --- |
| `--update` | Refresh the contribution calendar, language charts and project map. |
| `--refresh` | Refresh only the calendar. Keep the saved inventory and its date. |
| `--all` | Rescan the language inventory and map. Keep the calendar. |
| No options | Rebuild the charts from the saved snapshot offline. |
| `--no-languages` | Remove the inventory, language charts and map. Keep the contribution charts. |

## What the charts count

**Project map.** The heading counts every eligible public and private repository in the latest scan, including projects without recognized source files. The featured account count includes only accounts shown on the map. Dylan, Hyphal, Faro, Clew, Dotlao, Oddfield and Idle Prophets each appear when they have at least one eligible repository. Repositories from other accounts contribute to the total without identifying those accounts.

Each orbit shows one featured account's repository count. The README alt text and SVG description give the combined subtotal for the featured accounts. Filled dots mark public repositories and hollow dots mark private ones. Above 24 repositories, a solid arc shows the public share and a dotted track shows the balance.

**Source languages.** Both rings cover eligible work across the account, including organizations outside the map. The local scan reads repository metadata and file trees accessible to the active GitHub CLI account. It includes personal, organization and collaborator repositories with at least one commit attributed to Dylan on the default branch. Forks and internal repositories are skipped. It does not download source contents. Repository contents can include work by other contributors.

The center of each ring counts repositories containing recognized source. Arcs measure the share of source bytes after counting identical files once per visibility group. Typical generated and vendor files are skipped. Static sites with `dist/index.html` are included. The Repos column counts each language once per repository. A repository can use several languages, so these counts overlap. Other groups small byte shares when the list exceeds eight entries.

**Weekly activity and 52 weeks.** Both charts use the same 364 complete days from the GitHub contribution calendar visible to signed-out visitors, ending yesterday in UTC. Keep **Private contributions** enabled in GitHub's contribution settings so the shared calendar includes anonymized private activity. GitHub determines which commits, issues, reviews and pull requests qualify. The map selection has no effect on this calendar.

Each weekly label marks the first day of a seven-day period. The highest week is amber. The dot key adjusts for busy weeks. Expand **Explore 52 weeks of contributions** to see the weekly dial, active-day dots and cumulative curve. Amber marks the latest 12 weeks. The percentage is their share of the annual total. Static viewers and reduced-motion settings retain the complete plots.

## Privacy and refreshes

- The approved accounts live in [scripts/atlas.py](scripts/atlas.py). Changes to that list require a local `--update`. Other accounts contribute to the aggregate charts without their names appearing in generated data.
- Publishing the snapshot reveals daily totals, dates, language aggregates and **repository counts by visibility for mapped accounts**. The generated data omits repository names, file paths, commit IDs, commit times and email addresses. Personal links outside the activity markers are preserved.
- The original GitHub Actions workflow checks pull requests offline. On the default branch it can automatically commit changed calendar figures daily at 08:17 UTC, on a manual run or after a push changing the workflow or scripts. The calendar job preserves the locally scanned map and language data. It needs no private-repository credentials.
- The scanner cannot detect repositories entirely hidden from the active CLI login. Check the terminal counts against expected coverage. A detected partial authorization, truncated tree or changed catalog stops the scan. A decrease in private repository coverage or a drop of more than 10% on overlapping calendar dates also stops a normal refresh. Check access, private contribution sharing and indexing before using `--update --accept-drop` for a confirmed decrease.
