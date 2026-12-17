"""Daily summary: a provider error body never crashes the run; facts are kept, the comment stays empty."""
import io
import json

from conftest import load

ds = load('daily-summary')


def test_error_reply_without_choices_falls_through(monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'test-placeholder')
    replies = iter([{'error': {'message': 'rate limited', 'code': 429}}] * len(ds.MODELS))
    monkeypatch.setattr(ds.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(json.dumps(next(replies)).encode()))
    assert ds.comment({'date': '2026-12-01'}) == (None, None)


def test_good_reply_is_used(monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY', 'test-placeholder')
    good = {'choices': [{'message': {'content': 'x' * 250}, 'finish_reason': 'stop'}], 'model': 'm', 'usage': {}}
    monkeypatch.setattr(ds.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(json.dumps(good).encode()))
    assert ds.comment({'date': '2026-12-01'}) == ('x' * 250, 'm')


def test_paid_deepseek_fallback_used_only_when_allowed(monkeypatch):
    """Free models first; when they fail (quota), the paid DeepSeek model is tried only if OPENROUTER_ALLOW_PAID is set."""
    monkeypatch.setenv('OPENROUTER_API_KEY', 'test-placeholder')
    tried = []

    def fake_urlopen(request, *a, **k):
        tried.append(json.loads(request.data)['model'])
        if tried[-1] in ds.MODELS:
            return io.BytesIO(json.dumps({'error': {'message': 'rate limited'}}).encode())
        return io.BytesIO(json.dumps({'choices': [{'message': {'content': 'y' * 250}, 'finish_reason': 'stop'}], 'model': ds.DEEPSEEK[0], 'usage': {'cost': 0.0001}}).encode())

    monkeypatch.setattr(ds.urllib.request, 'urlopen', fake_urlopen)
    assert ds.comment({'date': '2026-12-01'}) == (None, None)          # paid off: free models only
    monkeypatch.setenv('OPENROUTER_ALLOW_PAID', '1')
    tried.clear()
    assert ds.comment({'date': '2026-12-01'}) == ('y' * 250, ds.DEEPSEEK[0])
    assert tried == ds.MODELS + ds.DEEPSEEK
