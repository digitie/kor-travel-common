# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
# ruff: noqa: E501
# Origin: kor-travel-docker-manager@917126a backend/src/kor_travel_docker_manager/services/yaml_strict.py
# Derived-From: UniqueKeySafeLoader, load_yaml_rejecting_duplicate_keys
# Modified: 2026-12-17 — 앱 설명을 걷어내고 bytes 입력과 공개 이름(`load_strict`)을 더했다.
"""중복 키를 거부하는 YAML 로더(extra `yaml`).

PyYAML의 `safe_load`는 매핑에 같은 키가 두 번 있으면 조용히 뒤엣것으로 덮어쓴다. 사람이 손으로
고치는 설정 파일(배포 대상 목록·원천 manifest)에서 중복 키는 실수의 신호이고, 조용한 덮어쓰기는
diff를 읽기 전에는 보이지 않는다. 이 로더는 중복 키와 hash할 수 없는 키를 `ConstructorError`로
거부한다(fail-closed). 병합 키(`<<`)는 `flatten_mapping`이 먼저 펼치므로 병합으로 들어온 키와
직접 쓴 키가 겹쳐도 중복이다.

가능하면 C 파서(`CSafeLoader`)를 쓴다. 다만 literal TAB이 든 문서는 두 파서의 허용 범위가 달라
순수 Python 파서로 읽는다. 파싱 오류를 다른 로더로 다시 시도하지 않는다.
"""

from __future__ import annotations

from typing import Any

import yaml

__all__ = ["UniqueKeySafeLoader", "load_strict", "load_yaml_rejecting_duplicate_keys"]


class UniqueKeySafeLoader(yaml.SafeLoader):
    """`yaml.SafeLoader` + 중복 매핑 키 거부. `yaml.load(text, Loader=...)`에 직접 줄 수 있다."""


class _UniqueKeyFastSafeLoader(getattr(yaml, "CSafeLoader", yaml.SafeLoader)):  # type: ignore[misc]
    pass


def _construct_unique_mapping(
    loader: yaml.SafeLoader, node: yaml.MappingNode, deep: bool = False
) -> dict[Any, Any]:
    loader.flatten_mapping(node)
    mapping: dict[Any, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            duplicate = key in mapping
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "found an unhashable mapping key",
                key_node.start_mark,
            ) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


for _loader in (UniqueKeySafeLoader, _UniqueKeyFastSafeLoader):
    _loader.add_constructor(
        yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_unique_mapping
    )


def load_strict(source: str | bytes) -> Any:
    """YAML 문서 하나를 읽되 중복 매핑 키를 거부한다. 문서가 둘 이상이면 `ComposerError`다."""
    text_has_tab = b"\t" in source if isinstance(source, bytes) else "\t" in source
    loader_class = UniqueKeySafeLoader if text_has_tab else _UniqueKeyFastSafeLoader
    loader = loader_class(source)
    try:
        return loader.get_single_data()
    finally:
        loader.dispose()


#: Manager 원천의 이름. 이관하는 호출부가 이름을 바꾸지 않아도 되게 남긴다.
load_yaml_rejecting_duplicate_keys = load_strict
