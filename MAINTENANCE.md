# Profile charts

## Install

Use the root of the public repository `dylantodd/dylantodd`. It stands on its own. No Pages deployment or domain is involved.

1. Review the charts and decide which of your other repositories will stay public. Source visibility can change the totals considerably.
2. If you want to keep the supplied aggregate counts out of Git history altogether, run `python3 -B scripts/start_clean.py` in a new, uncommitted extraction before copying it to your repository. The script clears the snapshot, removes the current charts and leaves a brief heading until the first successful refresh. Skip this step to keep the ready-to-display charts.
3. Copy the contents, including the hidden `.github` directory, and push to the default branch. Keep any custom README content outside the two activity comments. A push that adds or changes the workflow or Python scripts starts a refresh on a public repo. Omit the workflow for a static profile.
4. Check **Actions → Refresh public activity**. Use **Run workflow** on the default branch any time you need fresh public data. The regular schedule is Friday at 08:17 UTC. The workflow also listens for this repository going public. Changing personal profile settings or another repository's visibility does not start a run.

The workflow needs Actions enabled and permission to write repository contents. It uses the built-in GitHub token for API rate limits and the commit. No personal credentials are required. It writes only the README, the three SVGs and the aggregate JSON. A branch rule can block automated pushes. Keep your protections in place and publish locally if needed. The refresh does not automatically retry a blocked push.

## Metrics and visibility

- **Public activity** covers 84 complete UTC days ending yesterday. It counts distinct commit IDs from public default branches indexed by GitHub for the author account, including organizations. The profile repo is excluded. Dates and active days use the commit timestamp in UTC.
- **When I commit** groups those timestamps into two-hour blocks in America/Chicago, with daylight saving changes. Circle area tracks the count. This does not estimate hours worked.
- **Source mix** starts with the entire indexed public commit history, including the current UTC day. For every non-fork repository it finds, it checks public visibility and reads the current default branch's Git tree. Older and archived repositories may count. Only names, sizes and identifiers of files are needed during the scan. It does not fetch the source text. Repositories without matching files contribute zero bytes.
- Each identical source file is counted once across the set, using its Git object ID. The extension list in `scripts/sources.py` excludes common third-party, build, minified and audio assets. Whole files can include collaborators' work and template code. This is a custom inventory, so GitHub Linguist percentages can differ. See the table for all languages hidden under Other.
- A new run starts from scratch. Once GitHub has updated its public index, a newly private repository drops out of both calculations. An old aggregate may remain in earlier commits or caches. The profile repo never needs access to any private project. No file paths, individual commit IDs, repository lists or messages are written to the figures or the snapshot.
- The native contribution calendar is separate. It can show anonymous private counts according to account settings. It uses different rules.

## Development

Python 3.11 or newer with system time zones is sufficient. No package installation is needed on the Ubuntu runner.

- `python3 -B -m unittest discover -s tests -v` checks offline collection, totals, visibility changes and rendering.
- `python3 -B scripts/render.py` rebuilds from the current snapshot.
- `python3 -B scripts/render.py --refresh` performs a live inventory. For larger portfolios use the supplied workflow. The anonymous API quota is typically insufficient. For an authenticated local read, the collector accepts an existing GitHub token in the environment variable `PROFILE_API_TOKEN`. Keep credentials out of files and commits.

A search timeout, changed repository identity, truncated tree, access failure or API limit stops publication. The previous commit remains intact. Retry after GitHub has indexed changes. If the repository list grows substantially, revisit the request budget. Each candidate normally costs a metadata lookup and a tree lookup.
