"""Optional local-only step before the very first commit. Keeps no old counts."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
from render import ROOT, START, STOP, check_source, validate


def prepare(root=ROOT):
    if (root / '.git').exists():
        raise SystemExit('Run in a freshly extracted copy before copying it into the profile repository.')
    readme = root / 'README.md'
    old = readme.read_text(encoding='utf-8')
    if old.count(START) != 1 or old.count(STOP) != 1 or old.index(START) > old.index(STOP):
        raise ValueError('Cannot find the generated block.')
    now = datetime.now(timezone.utc).date()
    empty = dict(end=(now - timedelta(days=1)).isoformat(),
                 weeks=[dict(commits=0, days=0, repos=0) for _ in range(12)],
                 repos=0, hours=[[0]*24 for _ in range(7)],
                 source=dict(scanned=0, with_code=0, files=0, bytes={}, as_of=now.isoformat()))
    validate(empty)
    check_source(empty['source'])
    (root/'snapshot.json').write_text(json.dumps(empty, indent=2)+'\n',encoding='utf-8')
    readme.write_text(old.split(START)[0]+START+'\nPublic GitHub activity and languages\n'+STOP+old.split(STOP)[1],encoding='utf-8')
    for chart in ['hours','languages','activity']:
        (root/'assets'/(chart+'.svg')).unlink(missing_ok=True)
    print('Ready for first commit. Run scripts/render.py --all or scripts/render.py --public before opening a pull request.')


if __name__ == '__main__':
    prepare()
