from hypothesis import given, settings
from hypothesis import strategies as st

from aiofetch.transport import retry_after


@settings(max_examples=200, derandomize=True, deadline=None)
@given(st.text(st.characters(categories=["N", "Zs"])))  # number characters and spaces
def test_a_retry_after_header_is_a_wait_or_nothing_and_never_a_crash(value):
    wait = retry_after(value)
    assert wait is None or wait >= 0
