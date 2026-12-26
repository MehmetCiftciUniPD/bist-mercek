"""catch-up.sh: a release during a scheduled run (offline, real git repositories, stand-in calculation scripts)."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = {'validate-sources': ['validation-report.json', 'data-confidence.json'], 'scorecard': ['scorecard.json'], 'price_checks': ['price-anomalies.json'], 'quant': ['quant.json'],
           'screens': ['screens.json'], 'event-study': ['event-study.json', 'event-study-events.csv', 'event-study-codebook.json'],
           'panel': ['panel.json', 'panel-observations.csv'], 'macro-lp': ['macro-lp.json']}


def git(cwd, *args):
    return subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def script(name, version, fail=False):
    writes = ''.join(f"open('data/{f}', 'w').write('{version}')\n" for f in OUTPUTS[name])
    return writes + ('raise SystemExit(1)\n' if fail else '')


@pytest.fixture
def repos(tmp_path, monkeypatch):
    """(the release's clone, the run's shallow clone) of one repository."""
    (tmp_path / 'daily').write_text('')
    monkeypatch.setenv('MERCEK_DAILY', str(tmp_path / 'daily'))
    for who in ('AUTHOR', 'COMMITTER'):
        monkeypatch.setenv(f'GIT_{who}_NAME', 't')
        monkeypatch.setenv(f'GIT_{who}_EMAIL', 't@example.com')
    dev = tmp_path / 'dev'
    (dev / 'research').mkdir(parents=True)
    (dev / 'data').mkdir()
    (dev / 'research' / 'catch-up.sh').write_text((ROOT / 'research' / 'catch-up.sh').read_text())
    (dev / 'research' / 'stats.py').write_text('')
    (dev / 'page.html').write_text('1')
    for s, files in OUTPUTS.items():
        (dev / 'research' / f'{s}.py').write_text(script(s, 'old'))
        for f in files:
            (dev / 'data' / f).write_text('start')
    origin = (tmp_path / 'origin.git').as_uri()
    git(tmp_path, 'init', '-q', '--bare', '-b', 'main', 'origin.git')
    git(dev, 'init', '-q', '-b', 'main')
    git(dev, 'remote', 'add', 'origin', origin)
    git(dev, 'add', '-A')
    git(dev, 'commit', '-qm', 'first')
    git(dev, 'push', '-q', 'origin', 'main')
    git(tmp_path, 'clone', '-q', '--depth', '1', origin, 'run')
    return dev, tmp_path / 'run'


def release(dev, files):
    git(dev, 'pull', '-q', '--ff-only', 'origin', 'main')
    for name, text in files.items():
        (dev / name).write_text(text)
    git(dev, 'commit', '-qam', 'release')
    git(dev, 'push', '-q', 'origin', 'main')


def catch_up(run, *args):
    out = subprocess.run(['bash', 'research/catch-up.sh', *args], cwd=run, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout


def on_main(run, name):
    git(run, 'fetch', '-q', 'origin', 'main')
    return git(run, 'show', f'FETCH_HEAD:data/{name}')


def test_nothing_is_redone_without_a_changed_calculation(repos):
    dev, run = repos
    assert 'has not moved' in catch_up(run, '--publish')
    release(dev, {'page.html': '2'})
    assert 'no calculation changed' in catch_up(run, '--publish')
    assert (run / 'page.html').read_text() == '2' and on_main(run, 'scorecard.json') == 'start'


def test_a_release_while_the_tests_ran_is_redone_and_stored(repos):
    dev, run = repos
    release(dev, {'research/scorecard.py': script('scorecard', 'new')})
    catch_up(run, '--publish')
    assert on_main(run, 'scorecard.json') == 'new' and on_main(run, 'quant.json') == 'old'
    assert git(run, 'rev-parse', 'HEAD') == git(run, 'rev-parse', 'FETCH_HEAD') and git(run, 'status', '--porcelain') == ''


def test_the_data_commit_replayed_on_a_release_is_redone(repos):
    dev, run = repos
    start = git(run, 'rev-parse', 'HEAD')
    (run / 'data' / 'scorecard.json').write_text('old')                       # the run's own result, old code
    release(dev, {'research/scorecard.py': script('scorecard', 'new'), 'data/scorecard.json': 'new, older prices'})
    git(run, 'commit', '-qam', 'Update market data')
    git(run, 'pull', '-q', '--rebase', '-X', 'theirs', 'origin', 'main')
    assert (run / 'data' / 'scorecard.json').read_text() == 'old'
    catch_up(run, start)
    assert git(run, 'show', 'HEAD:data/scorecard.json') == 'new'


def test_a_shared_module_counts_and_a_failure_keeps_the_committed_file(repos):
    dev, run = repos
    release(dev, {'research/stats.py': 'x = 1\n', 'research/quant.py': script('quant', 'half', fail=True)})
    out = catch_up(run, '--publish')
    assert '::warning::catch-up: quant failed' in out
    assert on_main(run, 'quant.json') == 'start' and on_main(run, 'screens.json') == 'old'


def test_without_the_daily_cache_the_market_studies_keep_their_files(repos, monkeypatch):
    dev, run = repos
    monkeypatch.setenv('MERCEK_DAILY', str(run / 'none'))
    release(dev, {'research/stats.py': 'x = 1\n'})
    assert 'no daily cache' in catch_up(run, '--publish')
    assert on_main(run, 'quant.json') == 'start' and on_main(run, 'scorecard.json') == 'old'


def test_a_second_release_while_the_first_is_redone(repos):
    dev, run = repos
    # The first release's scorecard.py makes the second release itself while it runs, as another agent would.
    second = f"import subprocess\nif not open({str(dev / 'done')!r}, 'a').tell():\n    open({str(dev / 'done')!r}, 'w').write('1')\n    subprocess.run(['bash', {str(dev / 'second.sh')!r}], check=True)\n"
    (dev / 'second.sh').write_text(f"cd {dev} && printf %s \"$(cat newest)\" > research/scorecard.py && git commit -qam second && git push -q origin main\n")
    (dev / 'newest').write_text(script('scorecard', 'newest'))
    release(dev, {'research/scorecard.py': script('scorecard', 'new') + second})
    catch_up(run, '--publish')
    assert on_main(run, 'scorecard.json') == 'newest' and git(run, 'rev-parse', 'HEAD') == git(run, 'rev-parse', 'FETCH_HEAD')


def test_the_workflow_and_the_scripts_match_the_list():
    text = (ROOT / '.github' / 'workflows' / 'analyses.yml').read_text()
    first, second = text.index('catch-up.sh "$start"'), text.index('catch-up.sh --publish')
    assert text.index('git pull -q --rebase -X theirs') < first < text.index('git push origin HEAD:main') < second < text.index('publish-site.sh', second)
    listed = (ROOT / 'research' / 'catch-up.sh').read_text()
    for s, files in OUTPUTS.items():
        assert f"redo {s} {' '.join(files)}" in listed
        source = (ROOT / 'research' / f'{s}.py').read_text()
        assert all(f in source and f'data/{f}' in text for f in files)
