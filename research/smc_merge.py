"""Merge the published Smart Money (SMC) files into a new build (called by publish-site.sh).

data/smc is rebuilt by CI and not committed. Rules, per published file:
- the build has the share and its last bar is older: keep the published (newer) file;
- the build has no SMC files at all (a hand publish without a rebuild): keep every published file;
- the build ran but this share is missing:
  - the summary has its reading: the build's files are another day's (a hand publish; KLRHO, 2027-01-01): keep the published file;
  - rejected on purpose (e.g. too little daily data): leave it out, do not bring an analysis back;
  - rejected for a transient reason (TRANSIENT: Yahoo's last daily close did not match the
    official close, which happens when a run falls into market hours, or Yahoo has no bar for the
    session yet): keep the last published
    analysis, whose bars end earlier but were consistent when it was made.
Usage: python research/smc_merge.py <build smc dir> <published smc dir> [smc-summary.json]
"""
import json
import shutil
import sys
from pathlib import Path

TRANSIENT = ('tutmuyor', 'çubuğu yok')   # smc.py: 'Son günlük kapanış İş Yatırım ile tutmuyor', smc.STALE


def last_bar(p):
    try:
        return json.loads(Path(p).read_text())['bars']['d'][-1]
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return -1


def not_rejected(summary_path):
    """The shares the summary has a reading of, or left out for a transient reason only."""
    try:
        summary = json.loads(Path(summary_path).read_text())
        gaps, read = summary.get('gaps') or {}, summary.get('companies') or {}
    except (OSError, ValueError, AttributeError):
        return set()
    return set(read) | {code for code, reason in gaps.items() if any(t in (reason or '') for t in TRANSIENT)}


def merge(mine, published, keep=frozenset()):
    """Copy published files into `mine` by the rules above; returns (kept newer, restored missing)."""
    mine, published = Path(mine), Path(published)
    mine.mkdir(parents=True, exist_ok=True)
    local = any(mine.glob('*.json'))
    kept = restored = 0
    for path in published.glob('*.json'):
        target = mine / path.name
        if target.exists() or not local:
            if last_bar(path) > last_bar(target):
                shutil.copy(path, target)
                kept += 1
        elif path.stem in keep:
            shutil.copy(path, target)
            restored += 1
    return kept, restored


def main(argv):
    kept, restored = merge(argv[1], argv[2], not_rejected(argv[3]) if len(argv) > 3 else set())
    if kept:
        print(f'smc: {kept} dosyada yayındaki daha yeni sürüm korundu')
    if restored:
        print(f'smc: {restored} hisse bu derlemede yok ama bilerek çıkarılmadı; son yayımlanan analiz kaldı')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
