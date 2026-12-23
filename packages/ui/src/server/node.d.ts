// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 브라우저 소비자에 Node 전역 타입을 요구하지 않는 빌드 내부 선언.
declare module "node:sqlite" {
  export class DatabaseSync {
    constructor(path: string, options: { timeout: number });
    exec(sql: string): void;
    close(): void;
    prepare(sql: string): {
      all(...params: (string | number)[]): Record<string, unknown>[];
      get(...params: (string | number)[]): Record<string, unknown> | undefined;
      run(...params: (string | number | null)[]): { changes: number; lastInsertRowid: number };
    };
  }
}
declare module "node:crypto" {
  export function pbkdf2(
    password: string, salt: string, iterations: number, keylen: number, digest: string, callback: (error: Error | null) => void,
  ): void;
  export function randomBytes(size: number): { toString(encoding: "base64url"): string };
  export function randomInt(max: number): number;
  export function randomUUID(): string;
}
declare module "node:fs" {
  export function writeFileSync(path: string, data: string, options: { flag: "wx"; mode: number }): void;
  export function lstatSync(path: string): { isFile(): boolean; mode: number; size: number };
  export function accessSync(path: string, mode: number): void;
  export const constants: { W_OK: number; X_OK: number };
}
declare module "node:path" {
  export function dirname(path: string): string;
}
