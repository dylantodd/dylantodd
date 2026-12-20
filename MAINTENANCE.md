# Profile charts

The profile renders three local SVGs. The weekly line counts commits, the rings compare source file sizes by language, and the weekday grid shows when I commit in Central time. GitHub only needs the checked-in Markdown and images to display them.

## Update from a computer

Use Python 3.11 or newer. No Python packages are required. The combined refresh also uses the [GitHub CLI](https://cli.github.com/). Run these commands at the root of a trusted checkout of `dylantodd/dylantodd`.

| Command | Result |
| --- | --- |
| `python -B scripts/render.py` | Rebuild the README and SVGs from the saved totals, offline. |
| `python -B scripts/render.py --all` | Read public and private projects available to the current GitHub CLI account. |
| `python -B scripts/render.py --public` | Explicitly return to public-only charts, replacing any paired totals in the working tree. |
| `python -B scripts/render.py --refresh` | Run the weekly refresh logic. It preserves a paired snapshot when private readers are absent. |
| `python -B -m unittest discover -s tests -v` | Exercise the collectors, privacy checks and renderers offline. |

Use `py -3` on Windows or `python3` on macOS and Linux if needed. Before the first combined run, check `gh auth status --hostname github.com`. Sign in with `gh auth login --hostname github.com --web` if necessary. If a second account is active, use `gh auth switch --hostname github.com --user dylantodd`. The collector refuses a different login.

The local script issues GET requests through the CLI. It never commits or pushes. After collection, check the number of public and private repos and inspect the images. Review `git diff -- README.md snapshot.json` before publishing. The CLI must have access to the target organizations. A missing organization, unapproved third-party app or incomplete SSO authorization can reduce coverage without an API error. If there is no visible private work, the existing figures stay in place. If the private repo count falls, the local command asks before replacing the saved totals.

**Private totals become public when committed.** This includes aggregate counts for each week, the 7 × 24 hour histogram for each visibility group and language byte totals. Small groups can reveal work patterns. Raw API responses can contain names, messages and file paths. They are processed in memory. The saved snapshot contains no repository or organization names, paths, commit IDs, exact timestamps, email addresses or credentials. Removing a number later does not remove it from earlier commits. Keep personal text outside the two activity comments in README.md.

## Weekly GitHub Actions refresh

The normal public workflow runs on Fridays at 08:17 UTC. It also runs manually under **Actions → Refresh profile charts → Run workflow**, and after script or workflow changes on the default branch. It reads public GitHub data using the built-in token. No private repository credentials are needed for this mode. A pull request runs offline tests and a deterministic rebuild with read-only permissions. Only the default-branch refresh can push the five generated files. Existing protections may block the bot push. If so, use local updates through a pull request.

**Local comparison is the simplest setup.** After you commit the first paired result, future public-only runs leave it untouched. To keep both sides current, repeat the local command periodically or opt in to scheduled private reads below. The two sides always use the same date window.

<details>
<summary>Optional weekly private access for selected owners</summary>

1. Decide which private repos may contribute. Review who can change this repository's workflows and scripts. A person with write access may be able to use repository secrets. Keep using local collection if you prefer to keep private read access off this repo.
2. For each resource owner with eligible private work, create a separate [fine-grained personal access token](https://github.com/settings/personal-access-tokens/new). Select only the repositories intended for the comparison. Use read-only **Contents** and the automatically included read-only **Metadata** permission. Allow organization approval where required. A Contents reader can also read files, even though this script requests only metadata, commits and file trees.
3. In **Settings → Secrets and variables → Actions**, store each approved value as a separate **repository secret** named `PROFILE_READ_01`, `PROFILE_READ_02` and so on up to `PROFILE_READ_12`. Use one reader per owner, with no overlapping private repos. Never put a token in a file or a workflow input. The workflow rejects classic tokens. Choose limited expiration dates and renew when needed.
4. Trigger the default-branch workflow manually. Verify the resulting totals before relying on the schedule. If a reader sees no private repos, a request fails, the inventory changes mid-run or the private project count falls, the job stops before its commit. A first run cannot know whether you have omitted an owner. Review the totals against your own inventory.
5. To return to local updates, remove the optional readers. To switch back to public charts, also run `python -B scripts/render.py --public` and commit the five updated files. The local public-only command uses the anonymous REST quota by default. If your public portfolio grows beyond it, use a temporary public-only read token in `PROFILE_API_TOKEN` for the local process.

</details>

## What counts

- **Activity.** Twelve seven-day periods ending yesterday in UTC. The date under a point is the start of its week. Authored commits on default branches include the author's own profile changes. Bot refreshes have a different author. A mirrored commit counts once across the combined graph, with public taking precedence. A date active on both sides counts once in the headline.
- **Time.** Weekly totals use the UTC committer timestamp. The dot map converts those timestamps to America/Chicago, including daylight saving time. Each dot covers a two-hour block. The Windows fallback applies modern U.S. time rules when IANA data is unavailable. Commit times cannot measure hours worked.
- **Coverage.** The local comparison lists accessible personal, organization and collaborator repos, excluding forks and internal visibility. A default branch must include a commit attributed to this account. The scheduled public side uses GitHub's public commit index and skips forks for the file inventory. Indexing delay and public contributions outside the account's affiliations can make those totals differ from a local run. Current visibility determines the group, even for older commits. Older work on an archived default branch can contribute to the language inventory.
- **Languages.** Source bytes are a current inventory, separate from the activity window. Each file is classified by extension. Matching Git blobs count once per group. A file shared across public and private projects may appear in both rings. Tracked `dist/` content is eligible when the repo has `dist/index.html`. Nested builds, known vendors, minified files, audio folders and common dependency directories are ignored. Whole files may include third-party templates and other authors' work. Language percentages do not measure skill or authorship. The two rings share the same keys and colors. Extra languages are grouped under Other and listed separately in the table.
- **Data quality.** The hour and week totals must agree. Missing access, interrupted requests, invalid fields and truncated trees raise errors. The public collector splits date ranges if a search exceeds GitHub's 1,000-result limit.

## References

[Commit search](https://docs.github.com/en/search-github/searching-on-github/searching-commits) · [Repositories](https://docs.github.com/en/rest/repos/repos#list-repositories-for-the-authenticated-user) · [Commits](https://docs.github.com/en/rest/commits/commits#list-commits) · [File trees](https://docs.github.com/en/rest/git/trees#get-a-tree) · [GitHub CLI](https://cli.github.com/manual/gh_api) · [Token permissions](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
