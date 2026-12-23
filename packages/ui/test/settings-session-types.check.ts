// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// 형식 검사 전용(`npm run check:examples`): 역할 훅의 결과를 설정 화면의 세션 훅에 변환 없이 넘긴다. vitest가 아니라 tsc가 읽는다.
import { parseAdminRoles } from "../src/admin-identity";
import { useAdminRoles } from "../src/admin-roles-notice";
import { useAdminSettingsSession, type AdminSettingsSessionOptions } from "../src/settings";

type Rest = Omit<AdminSettingsSessionOptions, "roles">;
export const useFromHook = (body: unknown, rest: Rest) =>
  useAdminSettingsSession({ ...rest, roles: useAdminRoles(body, { pending: true }) });
export const useFromParser = (body: unknown, rest: Rest) => useAdminSettingsSession({ ...rest, roles: parseAdminRoles(body) });
// @ts-expect-error 응답 본문의 역할 배열은 받지 않는다. 형식 오류를 지나치게 된다.
export const useFromBody = (roles: string[], rest: Rest) => useAdminSettingsSession({ ...rest, roles });
