"""Generate offline browser inputs in a temporary directory, never in the published site."""
from pathlib import Path
import sys
from test_madp import bars

if __name__ == '__main__':
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    for code in ('THYAO','NVDA'):
        df = bars(1050).rename(columns=dict(c='Close',l='Low',o='Open',h='High',v='Volume'))
        df.to_csv(folder / (code+'.csv'),index_label='Date')
