import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import test from "node:test";
import { NextRequest } from "next/server.js";

import {
  appendSetupPasswordParam,
  buildAuthErrorPath,
  resolveFragmentAuthAction,
} from "../src/lib/supabase/callback.ts";
import {
  isProtectedRoute,
  sanitizeRedirectPath,
  updateSupabaseSession,
} from "../src/lib/supabase/proxy.ts";
import { validatePublicEnv } from "../src/lib/validation/env.ts";

test("isProtectedRoute guards workspace and onboarding routes while keeping public/auth open", () => {
  assert.equal(isProtectedRoute("/workspaces"), true);
  assert.equal(isProtectedRoute("/workspaces/123/members"), true);
  assert.equal(isProtectedRoute("/onboarding"), true);
  assert.equal(isProtectedRoute("/settings"), true);
  assert.equal(isProtectedRoute("/profile"), true);

  assert.equal(isProtectedRoute("/"), false);
  assert.equal(isProtectedRoute("/auth/sign-in"), false);
  assert.equal(isProtectedRoute("/auth/callback"), false);
  assert.equal(isProtectedRoute("/invitations/accept"), false);
  assert.equal(isProtectedRoute("/forbidden"), false);
});

test("sanitizeRedirectPath blocks open redirects", () => {
  assert.equal(sanitizeRedirectPath("/workspaces/abc/members"), "/workspaces/abc/members");
  assert.equal(sanitizeRedirectPath("//evil.example"), "/workspaces");
  assert.equal(sanitizeRedirectPath("https://evil.example"), "/workspaces");
  assert.equal(sanitizeRedirectPath("/\\evil.example"), "/workspaces");
  assert.equal(sanitizeRedirectPath(""), "/workspaces");
});

test("updateSupabaseSession redirects unauthenticated protected route access to sign-in", async () => {
  const prevUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const prevKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  delete process.env.NEXT_PUBLIC_SUPABASE_URL;
  delete process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  try {
    const protectedReq = new NextRequest("http://localhost:3000/workspaces/ws-1/members?tab=all");
    const protectedRes = await updateSupabaseSession(protectedReq);
    assert.equal(protectedRes.status, 307);
    assert.equal(
      protectedRes.headers.get("location"),
      "http://localhost:3000/auth/sign-in?next=%2Fworkspaces%2Fws-1%2Fmembers%3Ftab%3Dall",
    );

    const publicReq = new NextRequest("http://localhost:3000/");
    const publicRes = await updateSupabaseSession(publicReq);
    assert.equal(publicRes.status, 200);
  } finally {
    if (prevUrl !== undefined) process.env.NEXT_PUBLIC_SUPABASE_URL = prevUrl;
    if (prevKey !== undefined) process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = prevKey;
  }
});

test("validatePublicEnv succeeds without Supabase secrets and rejects invalid API URLs", () => {
  const prevApi = process.env.NEXT_PUBLIC_API_BASE_URL;
  const prevUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const prevKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  delete process.env.NEXT_PUBLIC_API_BASE_URL;
  delete process.env.NEXT_PUBLIC_SUPABASE_URL;
  delete process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  try {
    const clean = validatePublicEnv();
    assert.equal(clean.valid, true);
    assert.equal(clean.supabaseConfigured, false);
    assert.equal(clean.apiBaseUrl, "http://localhost:8000");

    process.env.NEXT_PUBLIC_API_BASE_URL = "not-a-url";
    const invalid = validatePublicEnv();
    assert.equal(invalid.valid, false);
  } finally {
    if (prevApi !== undefined) process.env.NEXT_PUBLIC_API_BASE_URL = prevApi;
    else delete process.env.NEXT_PUBLIC_API_BASE_URL;
    if (prevUrl !== undefined) process.env.NEXT_PUBLIC_SUPABASE_URL = prevUrl;
    if (prevKey !== undefined) process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY = prevKey;
  }
});

test("frontend source never exposes server secrets via NEXT_PUBLIC_ or secret env lookups", () => {
  const srcRoot = path.resolve(import.meta.dirname, "..", "src");
  const forbiddenPatterns = [
    "NEXT_PUBLIC_SUPABASE_SECRET",
    "NEXT_PUBLIC_DATABASE_URL",
    "NEXT_PUBLIC_SUPABASE_JWT_SECRET",
    "SUPABASE_SECRET_KEY",
    "SUPABASE_SERVICE_ROLE_KEY",
  ];

  function walk(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const full = path.join(dir, entry.name);
      if (entry.isDirectory()) {
        walk(full);
      } else if (/\.(ts|tsx|js|mjs)$/.test(entry.name)) {
        const content = fs.readFileSync(full, "utf8");
        for (const pattern of forbiddenPatterns) {
          assert.equal(
            content.includes(pattern),
            false,
            `Forbidden secret identifier ${pattern} found in ${full}`,
          );
        }
      }
    }
  }

  walk(srcRoot);
});

test("resolveFragmentAuthAction handles otp_expired errors and invite/recovery hashes", () => {
  const expiredRes = resolveFragmentAuthAction({
    pathname: "/",
    hash: "#error=access_denied&error_code=otp_expired&error_description=Email+link+is+invalid+or+has+expired",
  });
  assert.equal(expiredRes.action, "error");
  assert.equal(expiredRes.errorCode, "otp_expired");
  assert.equal(
    expiredRes.targetPath,
    "/auth/error?reason=Email+link+is+invalid+or+has+expired&error_code=otp_expired",
  );

  const inviteOnHome = resolveFragmentAuthAction({
    pathname: "/",
    hash: "#access_token=abc&refresh_token=def&type=invite",
  });
  assert.deepEqual(inviteOnHome, {
    action: "redirect_after_session",
    type: "invite",
    targetPath: "/invitations/accept?setup=password",
  });

  const inviteOnAccept = resolveFragmentAuthAction({
    pathname: "/invitations/accept",
    search: "?token=raw-token-123",
    hash: "#access_token=abc&refresh_token=def&type=invite",
  });
  assert.equal(inviteOnAccept.action, "none");

  const recoveryOnHome = resolveFragmentAuthAction({
    pathname: "/",
    hash: "#access_token=abc&refresh_token=def&type=recovery",
  });
  assert.deepEqual(recoveryOnHome, {
    action: "redirect_after_session",
    type: "recovery",
    targetPath: "/auth/reset-password",
  });
});

test("appendSetupPasswordParam and buildAuthErrorPath preserve safe internal redirect paths", () => {
  assert.equal(
    appendSetupPasswordParam("/invitations/accept?token=tok123", "invite"),
    "/invitations/accept?token=tok123&setup=password",
  );
  assert.equal(appendSetupPasswordParam("/workspaces", "signup"), "/workspaces");
  assert.equal(
    buildAuthErrorPath({
      reason: "Email link is invalid or has expired",
      errorCode: "otp_expired",
      nextPath: "//evil.example",
    }),
    "/auth/error?reason=Email+link+is+invalid+or+has+expired&error_code=otp_expired",
  );
});
