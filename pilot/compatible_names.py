"""Conservative name evidence for the incremental pilot, independent of account matching."""
from functools import lru_cache
import re
import unicodedata

from .evidence import norm


def tokens(name, *, fold_marks=False):
    text = norm(name)
    if fold_marks:
        text = ''.join(c for c in unicodedata.normalize('NFD', text)
                       if not unicodedata.category(c).startswith('M'))
    return tuple(re.findall(r'[^\W\d_]+', text))


def edit_distance(left, right):
    previous = list(range(len(right) + 1))
    for index, a in enumerate(left, 1):
        current = [index]
        for j, b in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[j] + 1, previous[j - 1] + (a != b)))
        previous = current
    return previous[-1]


def remove_shared(left, right):
    remaining = list(right)
    unmatched, shared = [], []
    for token in left:
        if token in remaining:
            remaining.remove(token)
            shared.append(token)
        else:
            unmatched.append(token)
    return unmatched, remaining, shared


def aligns(shorter, longer):
    """Match initial expansions after cancelling exact tokens."""
    left, right, shared = remove_shared(shorter, longer)
    if sum(len(token) >= 2 for token in shared) < 2:
        return False
    for initial in left:
        if len(initial) != 1:
            return False
        for index, token in enumerate(right):
            if token.startswith(initial) and len(token) > 1:
                del right[index]
                break
        else:
            return False
    return True


def scripts(parts):
    return {unicodedata.name(char, '').split(' ', 1)[0] for part in parts for char in part if char.isalpha()}


@lru_cache(maxsize=131072)
def compare(left, right):
    """Return a reviewable verdict and the text operation supporting it."""
    a, b = tokens(left), tokens(right)
    if not a or not b:
        return 'unknown', 'missing_name'
    if a == b and len([t for t in a if len(t) >= 2]) >= 2:
        return 'compatible', 'normalized_name' if norm(left) == norm(right) else 'punctuation'
    fa, fb = tokens(left, fold_marks=True), tokens(right, fold_marks=True)
    if fa == fb and len([t for t in fa if len(t) >= 2]) >= 2:
        return 'compatible', 'diacritics'
    if sorted(fa) == sorted(fb) and len([t for t in fa if len(t) >= 2]) >= 2:
        return 'compatible', 'token_order'
    if aligns(fa, fb) or aligns(fb, fa):
        return 'compatible', 'initials_or_omitted_tokens'
    changed_a, changed_b, shared = remove_shared(fa, fb)
    if len(changed_a) == len(changed_b) == 1 and any(len(t) >= 2 for t in shared):
        x, y = changed_a[0], changed_b[0]
        if min(len(x), len(y)) >= 5 and edit_distance(x, y) == 1:
            return 'unknown', 'one_token_edit_requires_review'
    if (not shared and all(sum(len(t) >= 2 for t in parts) >= 2 for parts in (fa, fb))
            and scripts(fa) == scripts(fb) and all(len(t) >= 2 for t in fa + fb)):
        return 'conflict', 'incompatible_full_names'
    return 'unknown', 'insufficient_name_alignment'
