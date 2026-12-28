"""The broker's name in a Foreks report title (foreks-reports.py title_broker)."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research'))
spec = importlib.util.spec_from_file_location('foreks_reports', ROOT / 'research' / 'foreks-reports.py')
FR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FR)
NAMES = {'Yapı Kredi Yatırım', 'Yatırım', 'İş Yatırım'}


def test_name_in_brackets():
    assert FR.title_broker('ANALİZ- Teknik Bülten (Şeker Yatırım)', NAMES) == 'Şeker Yatırım'


def test_missing_opening_bracket_uses_the_longest_known_name():
    assert FR.title_broker('ANALİZ- Hisse Senedi Önerisi -TUPRS "AL" Yapı Kredi Yatırım)', NAMES) == 'Yapı Kredi Yatırım'


def test_unknown_or_missing_name_stays_empty():
    assert FR.title_broker('ANALİZ- Günlük Bülten Bilinmeyen Menkul)', NAMES) is None
    assert FR.title_broker('ANALİZ- Günlük Bülten İş Yatırım', NAMES) is None
