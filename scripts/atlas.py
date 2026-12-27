"""The only owners that can be named in the public map, in display order."""

# Lowercase keys match GitHub logins. Never derive labels from a private catalog.
OWNERS = {
    'dylantodd': ('Dylan Todd', 'Independent projects', '#ffbf72'),
    'hyphalfarms': ('Hyphal Farms', 'Computational biology', '#6ae5cf'),
    'farodigitalstudio': ('Faro Digital Studio', 'Web development', '#88b2ff'),
    'clewinvestigations': ('Clew Investigations', 'Civic data', '#cbb1ff'),
    'dotlao': ('DotLao', 'Software experiments', '#ff907e'),
    'ledgerandflow': ('Ledger & Flow', 'Financial tools', '#c9df73'),
}


def record(owners, login, has_source):
    """Accumulate one eligible public repository, without storing its name."""
    key = login.lower()
    if key in OWNERS:
        entry = owners.setdefault(key, {'scanned': 0, 'with_code': 0})
        entry['scanned'] += 1
        entry['with_code'] += int(has_source)


def description(owners):
    labels = []
    for key, (name, _, _) in OWNERS.items():
        if key in owners:
            item = owners[key]
            labels.append(f"{name} {item['scanned']} ({item['with_code']} with source)")
    return 'Public repositories by owner. ' + ', '.join(labels) + '.'
