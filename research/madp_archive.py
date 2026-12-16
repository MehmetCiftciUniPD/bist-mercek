"""Reproduce the two-market research sample. No raw CSV is committed."""
from pathlib import Path
from urllib.request import urlopen
import argparse
from madp import ARCHIVE, PEGASUS, BIST, US


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',type=Path)
    folder=parser.parse_args().directory
    folder.mkdir(exist_ok=True,parents=True)
    for code in BIST+US:
        if code in ('TCELL','AVGO'):
            continue
        path = folder / (code+'.csv')
        url=PEGASUS if code=='PGSUS' else ARCHIVE+code+('.IS' if code in BIST else '')+'.csv'
        url=url.replace('github.com/','raw.githubusercontent.com/').replace('/blob/','/')
        with urlopen(url,timeout=40) as response:
            data=response.read()
        if b'Close,High,Low,Open,Volume' not in data[:100]:
            raise ValueError('unexpected format for '+code)
        path.write_bytes(data)


if __name__ == '__main__':
    main()
