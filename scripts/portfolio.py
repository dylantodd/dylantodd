"""Local opt-in language inventory via the active GitHub CLI login."""
from datetime import date
import json
import os
import re
import subprocess
from urllib.parse import quote, urlencode

from atlas import OWNERS, record
from collect import USER
from sources import source_files, summarize


def _get(endpoint, fields):
    """Keep only the requested fields. Never print raw GitHub output or URLs."""
    env = os.environ.copy()
    for name in ('GH_DEBUG', 'GH_FORCE_TTY', 'GH_TOKEN', 'GITHUB_TOKEN', 'GH_HOST'):
        env.pop(name, None)
    env['GH_PROMPT_DISABLED'] = '1'
    try:
        response = subprocess.run(
            ['gh', 'api', '--hostname', 'github.com', '--method', 'GET', '--include',
             '-H', 'X-GitHub-Api-Version: 2026-03-10', '--jq', fields, endpoint],
            env=env, capture_output=True, timeout=90, check=False,
        )
    except FileNotFoundError:
        raise RuntimeError('Install GitHub CLI and sign in with gh auth login.') from None
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeError('GitHub CLI could not finish the request. Check connectivity and retry.') from None
    if response.returncode:
        # Uninitialized repositories have no commit history, including for this author.
        diagnostic = (response.stdout + response.stderr).lower()
        if b'409' in diagnostic and b'git repository is empty' in diagnostic and '/commits?' in endpoint:
            return []
        raise RuntimeError('GitHub read failed. Check gh auth status, organization access and API limits.')
    parts = re.split(rb'\r?\n\r?\n', response.stdout, maxsplit=1)
    if len(parts) != 2 or not parts[0].startswith(b'HTTP/'):
        raise RuntimeError('Incomplete GitHub CLI response. Check your CLI version and try again.')
    if re.search(rb'(?im)^x-github-sso:\s*(required|partial-results)', parts[0]):
        raise RuntimeError('Partial GitHub access. Authorize GitHub CLI for your organizations and try again.')
    return json.loads(parts[1])


def _catalog():
    if _get('user', '{login}')['login'].lower() != USER:
        raise RuntimeError(f'Select the {USER} account in GitHub CLI before scanning.')
    repos = {}
    page = 1
    while True:
        query = urlencode(dict(visibility='all', affiliation='owner,collaborator,organization_member',
                               sort='full_name', direction='asc', per_page=100, page=page))
        items = _get('user/repos?' + query,
                     '[.[] | {id, full_name, fork, visibility, private, default_branch}]')
        if type(items) is not list or len(items) > 100:
            raise ValueError
        for item in items:
            rid, scope = item['id'], item['visibility']
            if item['fork'] is True or scope == 'internal':
                continue
            name, branch = item['full_name'], item['default_branch']
            if (type(rid) is not int or rid <= 0 or rid in repos or item['fork'] is not False
                    or scope not in ('public', 'private') or item['private'] is not (scope == 'private')
                    or not re.fullmatch(r'[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+', name)
                    or name.split('/')[1] in ('.', '..') or not isinstance(branch, str) or not branch):
                raise ValueError
            repos[rid] = (name, branch, scope)
        if len(items) < 100:
            return repos
        page += 1


def _trees(repos, visibility, owners):
    for name, branch, scope in repos.values():
        if scope != visibility:
            continue
        base = 'repos/' + name
        query = urlencode(dict(sha=branch, author=USER, per_page=1))
        # One matching author is sufficient. Keep no commit message, date or ID.
        authors = _get(base + '/commits?' + query, '[.[] | .author.login]')
        if authors == []:
            continue
        if type(authors) is not list or len(authors) != 1 or authors[0].lower() != USER:
            raise ValueError
        tree = _get(base + '/git/trees/' + quote(branch, safe='') + '?recursive=1',
                    '{truncated, tree: [.tree[] | select(.type=="blob") | {path, size, sha, mode}]}')
        if tree['truncated'] is not False or type(tree['tree']) is not list:
            raise RuntimeError('GitHub returned an incomplete source tree. No partial totals were generated.')
        files = [(f['path'], f['size'], f['sha']) for f in tree['tree'] if f['mode'] in ('100644','100755')]
        login = name.split('/')[0].lower()
        # Restrict the identity breakdown only. All eligible trees still
        # feed the aggregate language statistics, including unlisted owners.
        if login in OWNERS:
            if visibility == 'public':
                record(owners, login, any(source_files(files)))
            else:
                owners[login] = owners.get(login, 0) + 1
        yield files


def inventory(as_of: date) -> dict:
    """Aggregate current default branches. The supplied date labels the scan."""
    if os.environ.get('GITHUB_ACTIONS') == 'true':
        raise RuntimeError('Run the private language scan locally with your GitHub CLI login.')
    if type(as_of) is not date:
        raise ValueError('Expected a calendar date.')
    try:
        repos = _catalog()
        if not any(scope == 'private' for _, _, scope in repos.values()):
            raise RuntimeError('No private repositories visible. Check GitHub CLI and organization access.')
        result = {}
        for scope in ('public', 'private'):
            owners = {}
            group = summarize(_trees(repos, scope, owners))
            if scope == 'public' and owners:
                group['owners'] = dict(sorted(owners.items()))
            if scope == 'private':
                # Empty means the scan ran and no named owner qualified.
                group['map_counts'] = dict(sorted(owners.items()))
            if not group['scanned']:
                raise RuntimeError(f'No {scope} repositories with matching contributions. Check account access.')
            group['as_of'] = as_of.isoformat()
            result[scope] = group
        if repos != _catalog():
            raise RuntimeError('Repository access or visibility changed during the scan. Please retry.')
    except (KeyError, TypeError, ValueError, IndexError, AttributeError):
        raise RuntimeError('Incomplete or inconsistent GitHub metadata. Please retry the scan.') from None
    for scope, group in result.items():
        print(f"{scope.title()} repositories scanned: {group['scanned']:,}. "
              f"With source: {group['with_code']:,}. Unique source files: {group['files']:,}.")
    return result
