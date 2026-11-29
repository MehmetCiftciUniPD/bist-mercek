"""Shared helpers: the research scripts have hyphenated names, so load them by path."""
import importlib.util
import sys
from pathlib import Path

import pytest

RESEARCH = Path(__file__).resolve().parents[1] / 'research'
sys.path.insert(0, str(RESEARCH))   # scripts import insiders.py etc. by plain name


def load(name):
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), RESEARCH / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope='session')
def research():
    return load
