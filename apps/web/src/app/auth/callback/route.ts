import type { EmailOtpType } from "@supabase/supabase-js";
import { NextResponse, type NextRequest } from "next/server";

import { appendSetupPasswordParam, buildAuthErrorPath } from "@/lib/supabase/callback";
import { sanitizeRedirectPath } from "@/lib/supabase/proxy";
import { createRouteHandlerSupabaseClient } from "@/lib/supabase/server";
import { isSupabaseConfigured } from "@/lib/validation/env";

export async function GET(request: NextRequest) {
  const { searchParams, origin } = request.nextUrl;
  const code = searchParams.get("code");
  const tokenHash = searchParams.get("token_hash");
  const type = searchParams.get("type") as EmailOtpType | null;
  const callbackError = searchParams.get("error");
  const errorCode = searchParams.get("error_code");
  const errorDescription = searchParams.get("error_description");
  const rawNext = searchParams.get("next");
  const nextPath = sanitizeRedirectPath(rawNext, "/workspaces");

  if (callbackError || errorCode || errorDescription) {
    return NextResponse.redirect(
      `${origin}${buildAuthErrorPath({
        reason: errorDescription || callbackError,
        errorCode,
        nextPath: rawNext ? nextPath : null,
      })}`,
    );
  }

  if (!isSupabaseConfigured()) {
    return NextResponse.redirect(`${origin}/auth/error?reason=unconfigured`);
  }

  const supabase = await createRouteHandlerSupabaseClient();

  if (code) {
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) {
      return NextResponse.redirect(`${origin}${appendSetupPasswordParam(nextPath, type)}`);
    }
    const inferredCode = error.message.toLowerCase().includes("expired") ? "otp_expired" : null;
    return NextResponse.redirect(
      `${origin}${buildAuthErrorPath({
        reason: error.message,
        errorCode: error.code ?? inferredCode,
        nextPath: rawNext ? nextPath : null,
      })}`,
    );
  }

  if (tokenHash && type) {
    const { error } = await supabase.auth.verifyOtp({
      type,
      token_hash: tokenHash,
    });
    if (!error) {
      return NextResponse.redirect(`${origin}${appendSetupPasswordParam(nextPath, type)}`);
    }
    const inferredCode = error.message.toLowerCase().includes("expired") ? "otp_expired" : null;
    return NextResponse.redirect(
      `${origin}${buildAuthErrorPath({
        reason: error.message,
        errorCode: error.code ?? inferredCode,
        nextPath: rawNext ? nextPath : null,
      })}`,
    );
  }

  return NextResponse.redirect(
    `${origin}${buildAuthErrorPath({
      reason: "missing_callback_parameters",
      nextPath: rawNext ? nextPath : null,
    })}`,
  );
}
