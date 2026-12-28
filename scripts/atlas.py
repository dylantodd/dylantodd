"""Display rules for the project map only. The inventory covers all eligible work."""
from typing import NamedTuple


class Owner(NamedTuple):
    name: str
    login: str
    color: str


# Insertion order defines the two columns around the personal account.
OWNERS = {owner.login.lower(): owner for owner in (
    Owner('Dylan', 'dylantodd', '#55e2df'),
    Owner('Hyphal', 'hyphalFarms', '#61a8ff'),
    Owner('Faro', 'faroDigitalStudio', '#ffa04b'),
    Owner('Clew', 'clewInvestigations', '#ff626c'),
    Owner('Dotlao', 'dotLao', '#be91ff'),
    Owner('Oddfield', 'oddfieldProductions', '#63e584'),
    Owner('Idle Prophets', 'idleProphets', '#f7f9ff'),
)}


def record(owners, login, has_source):
    """Keep the existing public scan format for older snapshots."""
    key = login.lower()
    if key in OWNERS:
        entry = owners.setdefault(key, {'scanned': 0, 'with_code': 0})
        entry['scanned'] += 1
        entry['with_code'] += int(has_source)


class Counts(NamedTuple):
    public: int
    private: int

    @property
    def total(self):
        return self.public + self.private


def nodes(groups):
    public = groups['public'].get('owners', {})
    private = groups['private'].get('map_counts', {})
    return {key: Counts(public.get(key, {}).get('scanned', 0), private.get(key, 0))
            for key in OWNERS if key in public or key in private}


def totals(groups):
    """Count just the plotted accounts. Do not show an unnamed remainder."""
    items = nodes(groups).values()
    return Counts(sum(item.public for item in items), sum(item.private for item in items))


def description(groups):
    total = totals(groups)
    mapped = 'map_counts' in groups['private']
    kind = 'repositories' if mapped else 'public repositories'
    parts = [f'{total.total} {kind} on the map.']
    for key, item in nodes(groups).items():
        counts = f'{item.public} public and {item.private} private' if mapped else str(item.public)
        parts.append(f'{OWNERS[key].name} {counts}.')
    return ' '.join(parts)
