"""SMC merge at publish time: newer files win, deliberate rejections stay out, transient gaps keep the last analysis."""
import json

import smc_merge as m


def put(d, code, last):
    d.mkdir(parents=True, exist_ok=True)
    (d / f'{code}.json').write_text(json.dumps({'bars': {'d': [last - 1, last]}}))


def test_merge_rules(tmp_path):
    mine, pub = tmp_path / 'mine', tmp_path / 'pub'
    put(mine, 'NEW', 10); put(pub, 'NEW', 5)          # build is newer: stays
    put(mine, 'OLD', 5); put(pub, 'OLD', 10)          # published is newer: kept
    put(pub, 'GONE', 10)                              # rejected on purpose: stays out
    put(pub, 'BLIP', 10)                              # transient mismatch: last analysis kept
    kept, restored = m.merge(mine, pub, {'BLIP'})
    assert (kept, restored) == (1, 1)
    assert m.last_bar(mine / 'NEW.json') == 10 and m.last_bar(mine / 'OLD.json') == 10
    assert not (mine / 'GONE.json').exists() and (mine / 'BLIP.json').exists()


def test_hand_publish_without_rebuild_keeps_everything(tmp_path):
    mine, pub = tmp_path / 'mine', tmp_path / 'pub'
    put(pub, 'A', 3); put(pub, 'B', 3)
    assert m.merge(mine, pub) == (2, 0)


def test_transient_reasons_from_summary(tmp_path):
    s = tmp_path / 's.json'
    s.write_text(json.dumps({'companies': {'READ': {}}, 'gaps': {'X': 'Son günlük kapanış İş Yatırım ile tutmuyor', 'Y': 'Yeterli günlük veri yok'}}))
    assert m.not_rejected(s) == {'X', 'READ'}      # READ: in the summary, but not among an older local build's files (KLRHO)
    assert m.not_rejected(tmp_path / 'missing.json') == set()
