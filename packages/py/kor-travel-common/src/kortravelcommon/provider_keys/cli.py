# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
"""암호화 키를 바꿀 때 쓰는 명령. 이름과 개수만 출력한다.

앱은 자기 저장소를 만들어 넘긴다(``python -m app.provider_keys rotate``)::

    if __name__ == "__main__":
        raise SystemExit(main(build_provider_keys()))

| 명령 | 하는 일 | 끝값 |
|---|---|---|
| ``rotate`` | 저장한 값을 첫 암호화 키로 다시 암호화한다 | 풀리지 않는 값이 있으면 그대로 두고 1 |
| ``rotate --check`` | 첫 키만으로 풀리지 않는 값이 남았는지 본다 | 남았으면 1 |
| ``clear <이름>`` | 저장한 값 하나를 지운다. 암호화 키가 없어도 된다 | 저장한 값이 없으면 1 |
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence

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
    rotate = commands.add_parser("rotate", help="저장한 값을 첫 암호화 키로 다시 암호화한다")
    rotate.add_argument("--check", action="store_true", help="바꾸지 않고 남은 개수만 본다")
    commands.add_parser("clear", help="저장한 값 하나를 지운다").add_argument("name")
    args = parser.parse_args(argv)
    check = args.command == "rotate" and args.check
    try:
        if isinstance(keys, AsyncProviderKeys):
            names = asyncio.run(_run_async(keys, args, check, actor))
        elif check:
            names = keys.pending_rotation()
        elif args.command == "rotate":
            names = keys.rotate(actor=actor)
        else:
            names = (args.name,) if keys.clear_stored(args.name, actor=actor) else ()
    except (ProviderKeyError, SecretKeyMissing) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    label = "pending" if check else "rotated" if args.command == "rotate" else "cleared"
    print(" ".join((f"{label}={len(names)}", *names)))
    return int(bool(names) if check else args.command == "clear" and not names)


async def _run_async(
    keys: AsyncProviderKeys, args: argparse.Namespace, check: bool, actor: str
) -> tuple[str, ...]:
    try:
        if check:
            return await keys.pending_rotation()
        if args.command == "rotate":
            return await keys.rotate(actor=actor)
        return (args.name,) if await keys.clear_stored(args.name, actor=actor) else ()
    finally:
        await keys.engine.dispose()
