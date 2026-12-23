# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""키의 상태를 보고 암호화 키를 바꾸는 명령. 이름, 상태, 개수만 출력한다.

앱은 자기 저장소를 만들어 넘긴다(``python -m app.provider_keys rotate``)::

    if __name__ == "__main__":
        raise SystemExit(main(build_provider_keys()))

| 명령 | 하는 일 | 끝값 |
|---|---|---|
| ``status`` | 상태와 출처를 본다(``이름=available source=db``) | 쓸 수 없는 키가 있으면 1 |
| ``rotate`` | 저장한 값을 첫 암호화 키로 다시 암호화한다 | 풀리지 않는 값이 있으면 그대로 두고 1 |
| ``rotate --check`` | 첫 키만으로 풀리지 않는 값이 남았는지 본다 | 남았으면 1 |
| ``clear <이름>`` | 저장한 값 하나를 지운다. 암호화 키가 없어도 된다 | 저장한 값이 없으면 1 |
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from typing import Any

from ..secrets import SecretKeyMissing
from ._rules import ProviderKeyError
from ._runtime import AsyncProviderKeys, ProviderKeys

__all__ = ["main"]


def main(
    keys: ProviderKeys | AsyncProviderKeys, argv: Sequence[str] | None = None, *,
    actor: str = "provider-keys-command",
) -> int:
    """명령을 실행하고 끝값을 돌려준다. 감사 기록의 사용자는 ``actor``다."""
    parser = argparse.ArgumentParser(prog="provider-keys")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="이름마다 상태와 출처를 본다")
    rotate = commands.add_parser("rotate", help="저장한 값을 첫 암호화 키로 다시 암호화한다")
    rotate.add_argument("--check", action="store_true", help="바꾸지 않고 남은 개수만 본다")
    commands.add_parser("clear", help="저장한 값 하나를 지운다").add_argument("name")
    args = parser.parse_args(argv)
    result: Any
    try:
        if isinstance(keys, AsyncProviderKeys):
            result = asyncio.run(_run_async(keys, args, actor))
        elif args.command == "status":
            result = keys.statuses()
        elif args.command == "clear":
            result = keys.clear_stored(args.name, actor=actor)
        else:
            result = keys.pending_rotation() if args.check else keys.rotate(actor=actor)
    except (ProviderKeyError, SecretKeyMissing) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    if args.command == "status":
        for item in result:
            print(f"{item.key.name}={keys.state(item.key.name)} source={item.source}")
        return int(bool(keys.blocked()))
    if args.command == "clear":
        print(f"cleared={int(result)} {args.name}" if result else "cleared=0")
        return int(not result)
    print(" ".join((f"{'pending' if args.check else 'rotated'}={len(result)}", *result)))
    return int(args.check and bool(result))


async def _run_async(keys: AsyncProviderKeys, args: argparse.Namespace, actor: str) -> Any:
    try:
        if args.command == "status":
            return await keys.statuses()
        if args.command == "clear":
            return await keys.clear_stored(args.name, actor=actor)
        return await (keys.pending_rotation() if args.check else keys.rotate(actor=actor))
    finally:
        await keys.engine.dispose()
