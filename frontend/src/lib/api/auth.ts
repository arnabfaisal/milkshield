import { z } from "zod";
import {
  LoginRequestSchema,
  RefreshRequestSchema,
  AuthenticatedUser,
  GoogleLoginRequestSchema,
  RoleEnum,
  TokenPairSchema,
} from "@/types/api";
import {
  ApiRequestError,
  requestJsonWithSchema,
} from "@/lib/api/http";

export const AUTH_SESSION_STORAGE_KEY = "milkshield_operator_session";
export const AUTH_STATE_CHANGE_EVENT = "milkshield:auth-state-change";

const StoredAuthSessionSchema = TokenPairSchema.extend({
  expires_at_ms: z.number().int().positive(),
});
export type StoredAuthSession = z.infer<typeof StoredAuthSessionSchema>;

export class AuthenticationRequiredError extends Error {
  constructor() {
    super("An operator session is required.");
    this.name = "AuthenticationRequiredError";
  }
}

export function isRoleAllowed(
  role: RoleEnum,
  allowedRoles: readonly RoleEnum[]
): boolean {
  return allowedRoles.includes(role);
}

function storeSession(
  pair: z.infer<typeof TokenPairSchema>
): StoredAuthSession {
  const session = StoredAuthSessionSchema.parse({
    ...pair,
    expires_at_ms: Date.now() + pair.expires_in * 1000,
  });
  window.sessionStorage.setItem(AUTH_SESSION_STORAGE_KEY, JSON.stringify(session));
  window.dispatchEvent(new Event(AUTH_STATE_CHANGE_EVENT));
  return session;
}

export function clearAuthSession(): void {
  if (typeof window !== "undefined") {
    window.sessionStorage.removeItem(AUTH_SESSION_STORAGE_KEY);
    window.dispatchEvent(new Event(AUTH_STATE_CHANGE_EVENT));
  }
}

export function readAuthSession(): StoredAuthSession | null {
  if (typeof window === "undefined") {
    return null;
  }
  const serialized = window.sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY);
  if (serialized === null) {
    return null;
  }
  let value: unknown;
  try {
    value = JSON.parse(serialized);
  } catch {
    clearAuthSession();
    return null;
  }
  const parsed = StoredAuthSessionSchema.safeParse(value);
  if (!parsed.success) {
    clearAuthSession();
    return null;
  }
  return parsed.data;
}

export async function loginOperator(
  identifier: string,
  password: string
): Promise<StoredAuthSession> {
  const payload = LoginRequestSchema.parse({ identifier, password });
  const pair = await requestJsonWithSchema(
    "/api/v1/auth/login",
    TokenPairSchema,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
  return storeSession(pair);
}

export async function loginOperatorWithGoogle(
  idToken: string
): Promise<StoredAuthSession> {
  const payload = GoogleLoginRequestSchema.parse({ id_token: idToken });
  const pair = await requestJsonWithSchema(
    "/api/v1/auth/google",
    TokenPairSchema,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
  return storeSession(pair);
}

export async function getAccessToken(): Promise<string | null> {
  const session = readAuthSession();
  if (session === null) {
    return null;
  }
  if (session.expires_at_ms > Date.now() + 30_000) {
    return session.access_token;
  }

  try {
    const payload = RefreshRequestSchema.parse({
      refresh_token: session.refresh_token,
    });
    const pair = await requestJsonWithSchema(
      "/api/v1/auth/refresh",
      TokenPairSchema,
      {
        method: "POST",
        body: JSON.stringify(payload),
      }
    );
    return storeSession(pair).access_token;
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 401) {
      clearAuthSession();
    }
    throw error;
  }
}

export function getSessionUser(): AuthenticatedUser | null {
  return readAuthSession()?.user ?? null;
}
