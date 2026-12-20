"""Read aggregate statistics for the profile. No Git pushes or API writes."""
import json
import os
import re
import subprocess
from datetime import datetime, timezone, date
from urllib.parse import urlencode, quote
from collect import USER, DAY, _scan, _trees, summarize_activity

SLOTS = tuple(f'READ_{i:02}' for i in range(1, 13))


def github(token=None):
    """Use gh's existing login locally. In CI, pass a single selected reader to gh."""
    env = {k:v for k,v in os.environ.items()
           if k not in (*SLOTS, 'PROFILE_API_TOKEN', 'GH_DEBUG', 'GH_HOST')}
    if token:
        env['GH_TOKEN'] = token
    env['GH_PROMPT_DISABLED'] = '1'

    def get(endpoint):
        try:
            p = subprocess.run(['gh', 'api', '--hostname', 'github.com', '--method', 'GET',
                                '-H', 'X-GitHub-Api-Version: 2026-03-10', endpoint],
                               env=env, capture_output=True, timeout=80, check=False)
        except (FileNotFoundError, subprocess.TimeoutExpired):
            raise RuntimeError('Install GitHub CLI or check the network, then retry.') from None
        if p.returncode:
            # Neither the request URL nor private API errors belong in Actions logs.
            if (b'HTTP 409' in p.stderr and b'git repository is empty' in (p.stdout+p.stderr).lower()
                    and '/commits?' in endpoint):
                return []
            raise RuntimeError('GitHub read failed. Check gh authentication, owner access and API limits.')
        return json.loads(p.stdout)
    return get


def pages(get, endpoint, **args):
    page = 1
    while True:
        result = get(endpoint + '?' + urlencode(dict(args, per_page=100, page=page)))
        if type(result) is not list or len(result) > 100:
            raise ValueError('Unexpected list response.')
        yield from result
        if len(result) < 100:
            break
        page += 1


def catalog(get, visibility):
    if get('user')['login'].lower() != USER:
        raise RuntimeError('Use the dylantodd account in GitHub CLI.')
    result = {}
    for item in pages(get, 'user/repos', visibility=visibility, sort='full_name',
                      direction='asc', affiliation='owner,collaborator,organization_member'):
        rid, scope = item['id'], item['visibility']
        if item['fork'] or scope == 'internal':
            continue
        if (type(rid) is not int or rid <= 0 or rid in result or
                scope not in ('public','private') or (visibility != 'all' and visibility != scope)
                or item['private'] is not (scope == 'private')):
            raise ValueError('Repository list changed or visibility is inconsistent.')
        name = item['full_name']
        if not re.fullmatch(r'[A-Za-z0-9-]+/[A-Za-z0-9._-]+',name) or name.split('/')[1] in ('.','..'):
            raise ValueError('Unexpected repository identifier.')
        result[rid] = (name, scope, item['default_branch'])
    return result


def scan_repo(get, rid, info, end, records, trees):
    name, scope, branch = info
    base = 'repos/' + name
    commits = base + '/commits'
    start = end - DAY * 83
    args = dict(sha=branch, author=USER, since=f'{start}T00:00:00Z', until=f'{end}T23:59:59Z')
    matched = False
    for item in pages(get, commits, **args):
        sha = item['sha'].lower()
        stamp = datetime.fromisoformat(item['commit']['committer']['date'].replace('Z','+00:00'))
        if (item['author']['login'].lower() != USER or not re.fullmatch('[0-9a-f]{40}',sha)
                or stamp.tzinfo is None or not start <= stamp.astimezone(timezone.utc).date() <= end):
            raise ValueError('Unexpected commit data.')
        matched = True
        when, ids = records.setdefault(sha, (stamp.astimezone(timezone.utc),set()))
        if rid in ids or stamp != when:
            raise ValueError('Repeated or inconsistent commit.')
        ids.add(rid)
    if not matched:
        older = get(commits + '?' + urlencode(dict(sha=branch,author=USER,per_page=1)))
        if type(older) is not list:
            raise ValueError('Missing contribution history.')
        if not older:
            return
        if len(older) != 1 or older[0]['author']['login'].lower() != USER:
            raise ValueError('Unexpected contribution history.')
    response = get(base + '/git/trees/' + quote(branch,safe='') + '?recursive=1')
    if response.get('truncated') is not False or type(response.get('tree')) is not list:
        raise RuntimeError('Incomplete file inventory. Previous totals retained.')
    trees.append([(f['path'], f['size'], f['sha']) for f in response['tree']
                  if f['type']=='blob' and f['mode'].startswith('100')])


def combined(end, public, private, public_trees, private_trees):
    """Same SHA in public and private counts on the public side only."""
    if not private_trees:
        raise RuntimeError('No private contributions visible. Check private access. Saved profile left alone.')
    private = {k:v for k,v in private.items() if k not in public}
    both = summarize_activity(end, {**public, **private})
    return dict(public=summarize_activity(end,public,public_trees),
                private=summarize_activity(end,private,private_trees),
                active_days=sum(w['days'] for w in both['weeks']))


def paired(end, *, readers=None):
    """Local session enumerates both scopes. Optional Actions readers see only private repos."""
    records = {'public':{}, 'private':{}}
    trees = {'public':[], 'private':[]}
    known = set()
    if readers is not None:
        names = {}
        _scan(date(1970,1,1),end+DAY,records['public'],names)
        if not names:
            raise RuntimeError('Public search returned no projects. Try again after indexing.')
        trees['public'] = list(_trees(names))
        known.update(names)
        sources = [(github(t), 'private') for t in readers]
    else:
        sources = [(github(), 'all')]
    for get, visibility in sources:
        repos = catalog(get,visibility)
        if not repos or known.intersection(repos):
            raise RuntimeError('No repositories visible to a reader, or duplicate coverage.')
        known.update(repos)
        for rid, info in repos.items():
            scope = info[1]
            scan_repo(get,rid,info,end,records[scope],trees[scope])
        if catalog(get,visibility) != repos:
            raise RuntimeError('Repository permissions, name, branch or visibility changed. Retry.')
    if not trees['public']:
        raise RuntimeError('No public coverage. Keep previous data.')
    return combined(end,records['public'],records['private'],trees['public'],trees['private'])


def scheduled(end, previous):
    """Default public job never silently replaces a paired snapshot."""
    from collect import collect
    readers = [os.environ[k].strip() for k in SLOTS if os.environ.get(k, '').strip()]
    if not readers:
        if 'private' in previous:
            print('Paired snapshot retained. Run the local refresh to update both sides.')
            return None
        current = collect(end, inventory=True)
        if not current['source']['scanned']:
            raise RuntimeError('No public projects found. Retaining the previous snapshot.')
        return current
    if any(not t.startswith('github_pat_') for t in readers):
        raise RuntimeError('Use only fine-grained, read-only GitHub credentials for private owners.')
    return paired(end,readers=readers)
