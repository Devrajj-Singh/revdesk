import { z } from "zod";

const SUPABASE_URL_PLACEHOLDER = "https://YOUR_PROJECT.supabase.co";
const SUPABASE_KEY_PLACEHOLDER = "YOUR_SUPABASE_PUBLISHABLE_KEY";

const optionalTrimmedString = z
  .string()
  .optional()
  .transform((value) => {
    const trimmed = value?.trim();
    return trimmed && trimmed.length > 0 ? trimmed : undefined;
  });

const httpUrlSchema = z
  .string()
  .url("Must be a valid URL")
  .refine((value) => {
    try {
      const protocol = new URL(value).protocol;
      return protocol === "http:" || protocol === "https:";
    } catch {
      return false;
    }
  }, "URL must use http:// or https://")
  .transform((value) => value.replace(/\/+$/, ""));

export const publicEnvSchema = z.object({
  NEXT_PUBLIC_API_BASE_URL: optionalTrimmedString
    .pipe(httpUrlSchema.optional())
    .transform((value) => value ?? "http://localhost:8000"),
  NEXT_PUBLIC_SUPABASE_URL: optionalTrimmedString.pipe(httpUrlSchema.optional()),
  NEXT_PUBLIC_SUPABASE_ANON_KEY: optionalTrimmedString,
});

export type PublicEnv = z.infer<typeof publicEnvSchema>;

export interface EnvValidationSummary {
  valid: boolean;
  apiBaseUrl: string;
  supabaseConfigured: boolean;
  issues: string[];
  missingForM1: string[];
}

function readRawPublicEnv(): Record<string, string | undefined> {
  return {
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_ANON_KEY: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
  };
}

export function getPublicEnv(): PublicEnv {
  const parsed = publicEnvSchema.safeParse(readRawPublicEnv());
  if (!parsed.success) {
    const issues = parsed.error.issues.map(
      (issue) => `${issue.path.join(".") || "env"}: ${issue.message}`,
    );
    throw new Error(`Invalid public environment configuration: ${issues.join("; ")}`);
  }
  return parsed.data;
}

export function isSupabaseConfigured(env: PublicEnv = getPublicEnv()): boolean {
  const url = env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (!url || !anonKey) {
    return false;
  }

  return url !== SUPABASE_URL_PLACEHOLDER && anonKey !== SUPABASE_KEY_PLACEHOLDER;
}

export function validatePublicEnv(): EnvValidationSummary {
  const parsed = publicEnvSchema.safeParse(readRawPublicEnv());
  if (!parsed.success) {
    return {
      valid: false,
      apiBaseUrl: "http://localhost:8000",
      supabaseConfigured: false,
      issues: parsed.error.issues.map(
        (issue) => `${issue.path.join(".") || "env"}: ${issue.message}`,
      ),
      missingForM1: ["NEXT_PUBLIC_SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_ANON_KEY"],
    };
  }

  const missingForM1: string[] = [];
  if (
    !parsed.data.NEXT_PUBLIC_SUPABASE_URL ||
    parsed.data.NEXT_PUBLIC_SUPABASE_URL === SUPABASE_URL_PLACEHOLDER
  ) {
    missingForM1.push("NEXT_PUBLIC_SUPABASE_URL");
  }
  if (
    !parsed.data.NEXT_PUBLIC_SUPABASE_ANON_KEY ||
    parsed.data.NEXT_PUBLIC_SUPABASE_ANON_KEY === SUPABASE_KEY_PLACEHOLDER
  ) {
    missingForM1.push("NEXT_PUBLIC_SUPABASE_ANON_KEY");
  }

  return {
    valid: true,
    apiBaseUrl: parsed.data.NEXT_PUBLIC_API_BASE_URL,
    supabaseConfigured: missingForM1.length === 0,
    issues: [],
    missingForM1,
  };
}
