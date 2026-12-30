// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
import { accessSync, constants, lstatSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { DatabaseSync } from "node:sqlite";
import { hashAdminPassword, verifyAdminPassword } from "./admin-password.js";

type Options = { path: string | undefined; actor: string; bootstrapHash: string | undefined };
type Snapshot = { version: number; hash: string };
/** 비밀번호를 두는 자리. 기본은 `credential` 표다. */
type CredentialSource = {
  read(db: DatabaseSync): { version: unknown; hash: unknown } | undefined;
  /** 버전이 그대로일 때만 바꾸고, 바꾼 줄 수를 돌려준다. */
  write(db: DatabaseSync, hash: string, version: number): number | bigint;
};

function database<T>(path: string, action: (db: DatabaseSync) => T): T {
  const db = new DatabaseSync(path, { timeout: 500 });
  try {
    db.exec("PRAGMA synchronous=FULL");
    return action(db);
  } finally {
    db.close(); // 커밋되지 않은 트랜잭션은 자동 롤백
  }
}

/** 저장소 파일을 연다. 없거나, 비었거나, 다른 사용자가 읽을 수 있으면 예외다. `admin-accounts`가 함께 쓴다. */
export function openPasswordStore<T>(path: string | undefined, action: (db: DatabaseSync) => T): T {
  if (!path?.startsWith("/")) throw new Error("저장소 미설정");
  const stat = lstatSync(path);
  if (!stat.isFile() || !stat.size || stat.mode & 0o077) throw new Error("저장소 오류");
  return database(path, action);
}

/** 앱별 로컬 영속 볼륨의 전용 디렉터리(0700)에 배포 전에 한 번만 생성한다. */
export function initializePasswordStore(path: string, actor: string) {
  if (!path.startsWith("/") || !actor.trim()) throw new Error("설정 오류");
  writeFileSync(path, "", { flag: "wx", mode: 0o600 });
  database(path, (db) => {
    db.exec(`BEGIN IMMEDIATE;
      CREATE TABLE credential (
        id INTEGER PRIMARY KEY CHECK(id=1), actor TEXT NOT NULL,
        version INTEGER NOT NULL CHECK(version>=0), hash TEXT,
        CHECK((version=0)=(hash IS NULL))
      ) STRICT;
      CREATE TABLE audit (
        id INTEGER PRIMARY KEY, actor TEXT NOT NULL, version INTEGER NOT NULL,
        at INTEGER NOT NULL DEFAULT (unixepoch()), outcome TEXT NOT NULL
      ) STRICT;
      CREATE INDEX recent ON audit(at);`);
    db.prepare("INSERT INTO credential VALUES(1,?,0,NULL)").run(actor);
    db.exec("COMMIT");
  });
}

const encoder = new TextEncoder();
const AUDIT_NOISE_ROWS = 1000;

async function derive(password: string, previous: string) {
  const iterations = Math.max(600_000, Number(previous.split("$")[1]));
  const hash = await hashAdminPassword(password, iterations);
  if (!(await verifyAdminPassword(password, hash, 0xffff_ffff))) throw new Error("검증 실패");
  return hash;
}

async function payload(request: Request) {
  if (request.headers.get("content-type")?.split(";")[0]?.trim().toLowerCase() !== "application/json")
    return;
  const reader = request.body?.getReader();
  if (!reader) return;
  const bytes = new Uint8Array(16384);
  let size = 0;
  try {
    while (true) {
      const chunk = await reader.read();
      if (chunk.done) break;
      if (size + chunk.value.length > bytes.length) {
        await reader.cancel();
        return;
      }
      bytes.set(chunk.value, size);
      size += chunk.value.length;
    }
    const data = JSON.parse(new TextDecoder("utf8", { fatal: true }).decode(bytes.subarray(0, size)));
    if (
      data &&
      Object.keys(data).length === 3 &&
      typeof data.current_password === "string" &&
      typeof data.new_password === "string" &&
      Number.isSafeInteger(data.expected_version) &&
      data.expected_version >= 0
    ) {
      return {
        current: String(data.current_password),
        next: String(data.new_password),
        version: Number(data.expected_version),
      };
    }
  } catch {
    return;
  }
}

type Readiness = { version: number; state?: "read_only" } | { state: "unconfigured" };

function reply(status: number, value: Readiness | string) {
  return Response.json(typeof value === "string" ? { error: value } : value, {
    status,
    headers: { "Cache-Control": "no-store" },
  });
}

/** 저장소에 쓰지 않고 권한만 묻는다. SQLite는 같은 디렉터리에 저널을 만들어야 하므로 디렉터리도 본다. */
export function passwordStoreWritable(path: string) {
  try {
    accessSync(path, constants.W_OK);
    accessSync(dirname(path), constants.W_OK | constants.X_OK);
    return true;
  } catch {
    return false;
  }
}

/**
 * 관리자 계정 하나의 비밀번호. 계정이 여럿이면 `admin-accounts`가 계정마다 만든다(`source`). 호출 앱이 서버에서 세션 주체와 폐기 여부, POST Origin을 확인한다.
 *
 * `path`가 `undefined`면 변경 기능을 켜지 않은 것이다. 고장이 아니므로 조회는 200과 `state: "unconfigured"`로 답한다.
 * 켰던 앱의 배포 설정에서 경로가 빠진 고장도 같은 값이라 여기서는 구분할 수 없다. 켠 앱의 점검은 `version`이 있고 `state`가
 * 없는지로 판정한다. 빈 문자열이나 상대 경로는 잘못된 설정이라 고장(503 `UNAVAILABLE`)으로 본다.
 */
export function createPasswordRotation(
  { path, actor, bootstrapHash }: Options,
  source: CredentialSource = {
    read: (db) => db.prepare("SELECT version,hash FROM credential WHERE actor=?").get(actor) as ReturnType<CredentialSource["read"]>,
    write: (db, hash, version) => db
      .prepare("UPDATE credential SET hash=?,version=version+1 WHERE actor=? AND version=?")
      .run(hash, actor, version).changes,
  },
) {
  const store = <T>(action: (db: DatabaseSync) => T) => openPasswordStore(path, action);

  function read(db: DatabaseSync): Snapshot {
    const row = source.read(db);
    const hash = row?.version === 0 ? bootstrapHash : row?.hash;
    if (!row || typeof row.version !== "number" || typeof hash !== "string" || !hash) {
      throw new Error("관리자 설정 오류");
    }
    return { version: row.version, hash };
  }

  async function verify(password: string) {
    if (path === undefined)
      return !!bootstrapHash && verifyAdminPassword(password, bootstrapHash, 0xffff_ffff);
    const snapshot = store(read);
    return (
      (await verifyAdminPassword(password, snapshot.hash, 0xffff_ffff)) &&
      store(read).version === snapshot.version
    );
  }

  /**
   * 비밀번호를 마지막으로 바꾼 때의 다음 초. 이때부터 발급한 세션만 유효하다. 바꾼 그 초에 옛 비밀번호로 받은 세션도
   * 끝내려는 것이다. 바꾼 적이 없거나 변경 기능을 켜지 않았으면 null이다.
   */
  function changedAt(): number | null {
    if (path === undefined) return null;
    return store((db) => {
      // 초기 비밀번호면 변경 기록이 없다. 설정 검증은 생략하지 않는다.
      if (read(db).version === 0) return null;
      const row = db.prepare("SELECT at FROM audit WHERE outcome='changed' AND actor=? ORDER BY at DESC LIMIT 1").get(actor);
      return typeof row?.at === "number" ? row.at + 1 : null;
    });
  }

  async function handle(
    request: Request,
    authenticated: boolean,
    sameOrigin: boolean,
  ): Promise<Response> {
    if (!authenticated) return reply(401, "AUTH_REQUIRED");
    if (request.method === "POST" && !sameOrigin) return reply(403, "INVALID_ORIGIN");
    const reading = request.method === "GET";
    if (!reading && request.method !== "POST") return reply(405, "INVALID_REQUEST");
    if (path === undefined) return reading ? reply(200, { state: "unconfigured" }) : reply(503, "UNCONFIGURED");
    try {
      const { version: stored } = store((db) => {
        // 감사 표가 없으면 변경도 실패하므로 조회에서 함께 드러낸다.
        db.prepare("SELECT outcome FROM audit LIMIT 1").get();
        return read(db);
      });
      if (!passwordStoreWritable(path)) return reading ? reply(200, { version: stored, state: "read_only" }) : reply(503, "READ_ONLY");
      if (reading) return reply(200, { version: stored });
      const data = await payload(request);
      // 잠금 안에서 시도 슬롯만 선점한다. 느린 해시 계산 동안 DB 잠금을 유지하지 않는다.
      const attempt = store((db) => {
        db.exec("BEGIN IMMEDIATE");
        const snapshot = read(db);
        const record = (outcome: string) => {
          const id = db
            .prepare("INSERT INTO audit(actor,version,outcome) VALUES(?,?,?)")
            .run(actor, snapshot.version, outcome).lastInsertRowid;
          // 형식이 틀린 요청 등은 제한 없이 쌓일 수 있어 최근 것만 둔다. 실패(`denied`)와 변경 기록은 지우지 않는다.
          db.prepare("DELETE FROM audit WHERE id<=? AND outcome IN ('invalid','conflict','limited','policy')").run(Number(id) - AUDIT_NOISE_ROWS);
          db.exec("COMMIT");
          return id;
        };
        if (!data) {
          record("invalid");
          return reply(400, "INVALID_REQUEST");
        }
        if (snapshot.version !== data.version) {
          record("conflict");
          return reply(409, "VERSION_CONFLICT");
        }
        const recent = db
          .prepare(
            `SELECT count(*) AS n FROM audit WHERE at>unixepoch()-600
          AND outcome IN ('pending','denied') AND actor=?`,
          )
          .get(actor);
        if (Number(recent?.n) >= 5) {
          record("limited");
          return reply(429, "RATE_LIMITED");
        }
        return { ...snapshot, ...data, id: record("pending") };
      });
      if (attempt instanceof Response) return attempt;
      const { current, next, version, id } = attempt;
      function finish(db: DatabaseSync, outcome: string, response: Response) {
        // 바꾼 기록의 시각은 요청을 받은 때가 아니라 새 비밀번호를 저장한 때다(`changedAt`). 같은 초에 다시 바꿔도 커진다.
        if (
          db.prepare(`UPDATE audit SET outcome=?1, at=iif(?1='changed',max(unixepoch(),
              coalesce((SELECT max(at)+1 FROM audit WHERE outcome='changed' AND actor=?3),0)),at)
            WHERE id=?2 AND outcome='pending'`).run(outcome, id, actor).changes !== 1
        ) {
          throw new Error("감사 기록 실패");
        }
        return response;
      }
      if (!(await verifyAdminPassword(current, attempt.hash, 0xffff_ffff))) {
        return store((db) => finish(db, "denied", reply(403, "INVALID_CREDENTIALS")));
      }
      if (
        !next.trim() ||
        [...next].length < 12 ||
        encoder.encode(next).length > 1024 ||
        /[\r\n\0\uD800-\uDFFF]/u.test(next) ||
        new TextDecoder("utf-8", { ignoreBOM: true }).decode(encoder.encode(current)) === next
      ) {
        return store((db) => finish(db, "policy", reply(400, "PASSWORD_POLICY")));
      }
      const replacement = await derive(next, attempt.hash);
      return store((db) => {
        db.exec("BEGIN IMMEDIATE");
        const changed = source.write(db, replacement, version);
        const response = changed
          ? finish(db, "changed", reply(200, { version: version + 1 }))
          : finish(db, "conflict", reply(409, "VERSION_CONFLICT"));
        db.exec("COMMIT");
        return response;
      });
    } catch {
      return reply(503, "UNAVAILABLE");
    }
  }
  return { verify, handle, changedAt };
}
