# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""중복 키를 거부하는 YAML 로더."""

import pytest

yaml = pytest.importorskip("yaml")

from kortravelcommon.yaml_strict import (  # noqa: E402
    UniqueKeySafeLoader,
    load_strict,
    load_yaml_rejecting_duplicate_keys,
)


@pytest.mark.parametrize("tab", [False, True])
def test_parses_like_safe_load(tab):
    text = "a: 1\nb:\n  - x\n  - {c: 2}\n" + ("d: \"\t\"\n" if tab else "")
    assert load_strict(text) == yaml.safe_load(text)


@pytest.mark.parametrize("tab", [False, True])
def test_duplicate_top_level_key_rejected(tab):
    text = "a: 1\na: 2\n" + ("b: \"\t\"\n" if tab else "")
    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key 'a'"):
        load_strict(text)


def test_nested_duplicate_rejected():
    with pytest.raises(yaml.constructor.ConstructorError):
        load_strict("outer:\n  k: 1\n  k: 2\n")


def test_merge_key_override_counts_as_duplicate():
    text = "base: &b {k: 1}\nchild:\n  <<: *b\n  k: 2\n"
    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key 'k'"):
        load_strict(text)


def test_merge_without_override_is_fine():
    assert load_strict("base: &b {k: 1}\nchild:\n  <<: *b\n  j: 2\n")["child"] == {"k": 1, "j": 2}


def test_unhashable_key_rejected():
    with pytest.raises(yaml.constructor.ConstructorError, match="unhashable"):
        load_strict("? [1, 2]\n: v\n")


def test_unsafe_tags_rejected():
    with pytest.raises(yaml.constructor.ConstructorError):
        load_strict("!!python/object/apply:os.system ['true']\n")


def test_bytes_and_multiple_documents():
    assert load_strict(b"a: 1\n") == {"a": 1}
    with pytest.raises(yaml.composer.ComposerError):
        load_strict("a: 1\n---\nb: 2\n")


def test_alias_and_loader_class():
    assert load_yaml_rejecting_duplicate_keys is load_strict
    with pytest.raises(yaml.constructor.ConstructorError):
        yaml.load("a: 1\na: 1\n", Loader=UniqueKeySafeLoader)


def _merge_chain(levels):
    """단계마다 새 키를 하나 더해 앞 단계를 병합한다. 어느 PyYAML에서도 쌍이 levels²/2개로 는다."""
    lines = ["a0: &a0 {k0: 1}"]
    lines += [f"a{i}: &a{i} {{<<: *a{i - 1}, k{i}: 1}}" for i in range(1, levels)]
    return "\n".join(lines) + "\n"


def _merge_bomb(levels):
    inner = "&a0 {k: 1}"
    for i in range(1, levels):
        inner = f"&a{i} {{<<: [{inner}, *a{i - 1}]}}"
    return "x: " + inner + "\n"


@pytest.mark.parametrize("tab", [False, True])
def test_merge_expansion_is_bounded(tab):
    import time

    tail = "t: \"\t\"\n" if tab else ""
    started = time.monotonic()
    with pytest.raises(yaml.constructor.ConstructorError, match="merge keys expanded"):
        load_strict(_merge_chain(160) + tail)
    assert time.monotonic() - started < 2
    assert load_strict(_merge_chain(20) + tail)["a19"]["k0"] == 1
    # 같은 쌍을 두 배씩 겹치는 문서는 상한에서 멈추거나(6.0.3 이하) 한 번만 펼친다(6.0.4 이상).
    started = time.monotonic()
    try:
        assert load_strict(_merge_bomb(26) + tail)["x"] == {"k": 1}
    except yaml.constructor.ConstructorError as exc:
        assert "merge keys expanded" in str(exc) or "duplicate key" in str(exc)
    assert time.monotonic() - started < 2


def test_repeated_merge_key_is_rejected():
    text = "a: &a {x: 1}\nb: &b {y: 2}\nc:\n  <<: *a\n  <<: *b\n"
    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key"):
        load_strict(text)
    assert load_strict("a: &a {x: 1}\nb: &b {y: 2}\nc: {<<: [*a, *b]}\n")["c"] == {"x": 1, "y": 2}


def test_only_the_same_mapping_may_be_merged_again():
    assert load_strict("a: &a {x: 1}\nc: {<<: [*a, *a]}\n")["c"] == {"x": 1}
    for value in (1, 2):
        with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key"):
            load_strict(f"a: &a {{x: 1}}\nb: &b {{x: {value}}}\nc: {{<<: [*a, *b]}}\n")


def test_merge_can_be_disabled():
    text = "base: &b {k: 1}\nchild:\n  <<: *b\n  j: 2\n"
    with pytest.raises(yaml.constructor.ConstructorError, match="merge keys expanded"):
        load_strict(text, max_merged_pairs=0)
    with pytest.raises(ValueError):
        load_strict("a: 1\n", max_merged_pairs=-1)


@pytest.mark.parametrize("tab", [False, True])
def test_file_objects_are_read_once(tab):
    import io

    text = "a: 1\nb:\n  - x\n" + ("c: \"\t\"\n" if tab else "")
    expected = {"a": 1, "b": ["x"]} | ({"c": "\t"} if tab else {})
    assert load_strict(io.StringIO(text)) == expected
    assert load_strict(io.BytesIO(text.encode())) == expected
    with pytest.raises(yaml.constructor.ConstructorError):
        load_strict(io.StringIO("a: 1\na: 2\n" + ("# \t\n" if tab else "")))


def test_non_readable_source_rejected():
    with pytest.raises(TypeError):
        load_strict(123)  # type: ignore[arg-type]

    class Weird:
        def read(self):
            return 5

    with pytest.raises(TypeError):
        load_strict(Weird())  # type: ignore[arg-type]
