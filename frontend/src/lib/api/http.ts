import { z } from "zod";
import { API_BASE_URL } from "@/lib/api/client";

export class ApiRequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly path: string,
    readonly errorCode: string | null = null
  ) {
    super(message);
    this.name = "ApiRequestError";
  }
}

function getErrorDetails(
  body: unknown
): { message: string | null; errorCode: string | null } {
  const parsed = z
    .object({
      detail: z.string().optional(),
      error_code: z.string().optional(),
    })
    .safeParse(body);
  if (!parsed.success) return { message: null, errorCode: null };
  return {
    message: parsed.data.detail ?? null,
    errorCode: parsed.data.error_code ?? null,
  };
}

export async function requestJsonWithSchema<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init: RequestInit = {}
): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  if (!response.ok) {
    let details: { message: string | null; errorCode: string | null } = {
      message: null,
      errorCode: null,
    };
    const body = await response.json().catch(() => null);
    details = getErrorDetails(body);
    throw new ApiRequestError(
      details.message ?? `API request failed (${response.status})`,
      response.status,
      path,
      details.errorCode
    );
  }

  const body: unknown = await response.json();
  return schema.parse(body);
}

export function requestAuthorizedJsonWithSchema<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  accessToken: string,
  init: RequestInit = {}
): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Authorization", `Bearer ${accessToken}`);
  return requestJsonWithSchema(path, schema, { ...init, headers });
}
