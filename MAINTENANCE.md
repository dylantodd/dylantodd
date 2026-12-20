# Profile charts

[View the profile](https://github.com/dylantodd) · [Refresh runs](https://github.com/dylantodd/dylantodd/actions/workflows/activity.yml) · [GitHub contribution rules](https://docs.github.com/en/account-and-profile/reference/profile-contributions-reference)

## How the two charts work

The workflow reads the daily counts GitHub already shows signed-out visitors. Keep **Private contributions** enabled under **Contribution settings** on your GitHub profile. The calendar combines public work with anonymized private contributions. The chart follows that setting and cannot independently verify the visibility of each entry.

GitHub decides which work qualifies. The counts can include commits, issues, pull requests and reviews. A commit on an unmerged feature branch may be missing. Check account email attribution, the repository's default branch and GitHub's indexing delay if you notice a gap. Do not add the private activity feed to the calendar again. That would double-count work.

- The first chart uses 12 consecutive seven-day periods. Each date labels the first day of its week. The tallest week is amber. Dots represent contributions. In dense weeks the legend shows the sampling scale.
- The dial covers 52 seven-day periods. Start at the top and read clockwise. Each spoke represents a week. Longer strokes show busier weeks. The tiny inner dots mark days with activity. Amber marks the last 12 weeks.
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

## Optional public and private language donuts

The calendar has no file data. The two donuts appear together after a local scan. GitHub Desktop and GitHub CLI use separate logins. Install [GitHub CLI](https://cli.github.com/) and use the **dylantodd** account. Skip the login command if it is already active.

```powershell
gh auth login --hostname github.com --web
py -3 -B scripts/render.py --all
```

The scan uses the active local CLI account. It ignores environment token overrides. It reads repository metadata and file trees, never clones repositories or downloads source files. Check the counts printed in the terminal and confirm your organizations have granted CLI access. A repository entirely invisible to that login cannot be detected. A recognized partial SSO response, a truncated tree, no visible private projects or a drop in private project count stops the scan. Use `--all --accept-drop` only after checking an intentional coverage decrease.

The scan includes accessible personal, organization and collaborator repositories with an attributed commit on the default branch. It skips forks and internal repositories. It counts distinct recognized source bytes per visibility group and skips typical vendor and build outputs. Sites with `dist/index.html` are included. Templates and collaborators' code can contribute. Use these figures to describe repository contents. Individual authorship cannot be inferred.

Review the public and private aggregates in `snapshot.json` and the two charts before committing. No repository names, source paths, commit IDs, emails or times appear in the generated data. The language shares, counts and scan date will become public. Commit the updated README, snapshot and language SVG together. Scheduled calendar refreshes preserve that dated inventory. Repeat the local scan to refresh it. Run `py -3 -B scripts/render.py --no-languages` to remove it.

## Moving from the previous version

On a branch based on current main, replace the two folders `assets` and `scripts` with the versions in the ZIP. Copy the remaining files and folders over their counterparts, including `.github/workflows/activity.yml`. Leave `.git` in place. The old time chart, public-only language chart and first-run helper should be gone. If you layered the files instead, run the offline render command to remove the old SVGs and remove the obsolete `scripts/start_clean.py` file.

The current snapshot contains a calendar end date and 364 daily counts, plus the optional language inventory. Removing time-of-day displays does not change earlier Git history or the timestamps GitHub shows on public commits.
