"""netread.read_all and share-history.run_all: a slow or cut answer ends as a normal error, never as an endless wait."""
import socket
import threading
import time
from urllib.request import urlopen

import pytest


@pytest.fixture
def server():
    """A server that sends the head, then each (pause, bytes) of `parts`, then closes."""
    listeners = []

    def start(length, parts):
        s = socket.create_server(('127.0.0.1', 0))
        listeners.append(s)

        def serve():
            try:
                conn, _ = s.accept()
                conn.recv(4096)
                conn.sendall(f'HTTP/1.1 200 OK\r\nContent-Length: {length}\r\nConnection: close\r\n\r\n'.encode())
                for pause, data in parts:
                    time.sleep(pause)
                    conn.sendall(data)
                conn.close()
            except OSError:
                pass
        threading.Thread(target=serve, daemon=True).start()
        return f'http://127.0.0.1:{s.getsockname()[1]}/'
    yield start
    for s in listeners:
        s.close()


def test_a_whole_answer_is_read(research, server):
    with urlopen(server(6, [(0, b'abc'), (0.05, b'def')]), timeout=5) as r:
        assert research('netread').read_all(r, 5) == b'abcdef'


def test_a_trickling_answer_ends_in_time(research, server):
    started = time.monotonic()
    with urlopen(server(1000, [(0.1, b'x')] * 100), timeout=5) as r, pytest.raises(TimeoutError):
        research('netread').read_all(r, 0.5)
    assert time.monotonic() - started < 3


def test_a_cut_answer_is_an_os_error_and_is_retried(research, server, monkeypatch):
    with urlopen(server(10, [(0, b'abc')]), timeout=5) as r, pytest.raises(ConnectionError):
        research('netread').read_all(r, 5)
    reports, urls = research('broker-reports'), [server(10, [(0, b'abc')]), server(3, [(0, b'abc')])]
    monkeypatch.setattr(reports.time, 'sleep', lambda s: None)
    monkeypatch.setattr(reports, 'urlopen', lambda request, timeout: urlopen(urls.pop(0), timeout=5))
    assert reports.get('http://example.test/') == 'abc'


def test_a_compressed_answer_is_unpacked_and_a_cut_one_is_an_error(research, server):
    import gzip
    read, body = research('netread').read_all, gzip.compress(b'tablo' * 100)
    with urlopen(server(len(body), [(0, body)]), timeout=5) as r:
        assert read(r, 5) == b'tablo' * 100
    with urlopen(server(len(body) - 6, [(0, body[:-6])]), timeout=5) as r, pytest.raises(ConnectionError):
        read(r, 5)


def test_a_download_that_never_ends_costs_only_its_own_share(research):
    share, free = research('share-history'), threading.Event()
    guard = share.Guard(0.001)
    got = share.run_all(lambda c: free.wait(20) if c == 'STUCK' else c.lower(), ['AAA', 'STUCK', 'BBB'], guard, 3, grace=0.3)
    free.set()
    assert got == [('AAA', 'aaa'), ('STUCK', None), ('BBB', 'bbb')] and guard.hung == 1


def test_a_note_that_does_not_load_is_asked_for_once(research, monkeypatch):
    reports, calls = research('broker-reports'), []

    def fail(request, timeout):
        calls.append(1)
        raise TimeoutError
    monkeypatch.setattr(reports, 'urlopen', fail)
    assert reports.isy_note('AAA') is None and len(calls) == 1
