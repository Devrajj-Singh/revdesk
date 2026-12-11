import { createBrowserClient } from "@supabase/ssr";

import { getPublicEnv, isSupabaseConfigured } from "@/lib/validation/env";

export function hasSupabaseBrowserConfig(): boolean {
  try {
    return isSupabaseConfigured();
  } catch {
    return false;
  }
}

export function createBrowserSupabaseClient() {
  const env = getPublicEnv();
  if (!isSupabaseConfigured(env)) {
    throw new Error(
      "Supabase browser client requires NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY.",
    );
  }

  return createBrowserClient(env.NEXT_PUBLIC_SUPABASE_URL!, env.NEXT_PUBLIC_SUPABASE_ANON_KEY!, {
    auth: {
      flowType: "pkce",
      detectSessionInUrl: true,
      persistSession: true,
    },
  });
}
