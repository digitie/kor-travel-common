// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 브라우저 소비자에 Node 전역 타입을 요구하지 않는 빌드 내부 선언.
declare module "node:sqlite" {
  export class DatabaseSync {
    constructor(path: string, options: { timeout: number });
    exec(sql: string): void;
    close(): void;
    prepare(sql: string): {
      get(...params: (string | number)[]): Record<string, unknown> | undefined;
      run(...params: (string | number)[]): { changes: number; lastInsertRowid: number };
    };
  }
}
declare module "node:fs" {
  export function writeFileSync(path: string, data: string, options: { flag: "wx"; mode: number }): void;
  export function lstatSync(path: string): { isFile(): boolean; mode: number; size: number };
}
