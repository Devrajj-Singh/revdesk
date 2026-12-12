"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect } from "react";

import { resolveFragmentAuthAction } from "@/lib/supabase/callback";
import { createBrowserSupabaseClient, hasSupabaseBrowserConfig } from "@/lib/supabase/client";

export function AuthUrlFragmentListener() {
  const pathname = usePathname();
  const router = useRouter();
  const searchParams = useSearchParams();

  useEffect(() => {
    if (typeof window === "undefined") {
      return;
    }

    const rawHash = window.location.hash;
    if (!rawHash || rawHash.length <= 1) {
      return;
    }

    const searchString = searchParams.toString();
    const resolution = resolveFragmentAuthAction({
      pathname,
      search: searchString ? `?${searchString}` : "",
      hash: rawHash,
    });

    if (resolution.action === "none") {
      return;
    }

    if (resolution.action === "error") {
      router.replace(resolution.targetPath);
      return;
    }

    if (!hasSupabaseBrowserConfig()) {
      return;
    }

    let cancelled = false;
    const supabase = createBrowserSupabaseClient();

    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((event, session) => {
      if (cancelled || !session) {
        return;
      }
      if (event === "SIGNED_IN" || event === "PASSWORD_RECOVERY" || event === "INITIAL_SESSION") {
        cancelled = true;
        subscription.unsubscribe();
        router.replace(resolution.targetPath);
        router.refresh();
      }
    });

    void supabase.auth.getSession().then(({ data }) => {
      if (cancelled) {
        return;
      }
      if (data.session) {
        cancelled = true;
        subscription.unsubscribe();
        router.replace(resolution.targetPath);
        router.refresh();
      }
    });

    return () => {
      cancelled = true;
      subscription.unsubscribe();
    };
  }, [pathname, router, searchParams]);

  return null;
}
