// SPDX-License-Identifier: GPL-3.0-or-later
// SPDX-FileCopyrightText: 2026 Youn-sok Choi (digitie)
// Run the workspace client against pytest's ASGI transport over stdio.
import assert from "node:assert/strict";
import { createInterface } from "node:readline";
import { createMapAuthClient, createWebProof } from "../../../ui/src/login-client.ts";

const [, , app, api, flag] = process.argv;
const remember = flag === "true";
const native = app === "fuel-android";
setTimeout(() => process.exit(1), 30000).unref();
const input = createInterface({ input: process.stdin });
const replies = input[Symbol.asyncIterator]();

async function send(message) {
  process.stdout.write(JSON.stringify(message) + "\n");
  return JSON.parse((await replies.next()).value);
}

async function transport(url, { method, headers, body, credentials }) {
  assert.equal(credentials, native ? "omit" : "same-origin");
  assert.ok(url.startsWith((native ? api : "") + "/map-auth/" + app + "/"));
  const response = await send({ url, method, headers, body });
  return { status: response.status, json: async () => response.data };
}

try {
  const client = createMapAuthClient(app, {
    fetch: transport,
    ...(native && { origin: api }),
  });
  const { verifier, challenge } = await createWebProof();
  const authorize = await client.start(challenge, remember);
  const { code } = await send({ authorize });
  const session = await client.exchange(code, verifier);
  const args = native ? [session.token] : [];
  const expected = { authenticated: true, remember_me: remember };
  assert.deepEqual(await client.session(...args), expected);
  await client.logout(...args);
  assert.equal(await client.session(...args), null);
} finally {
  input.close();
}
