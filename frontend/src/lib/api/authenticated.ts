import { z } from "zod";
import {
  AuthenticationRequiredError,
  clearAuthSession,
  getAccessToken,
} from "@/lib/api/auth";
import {
  ApiRequestError,
  requestAuthorizedJsonWithSchema,
} from "@/lib/api/http";

export async function requestOperatorJsonWithSchema<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init: RequestInit = {}
): Promise<T> {
  const accessToken = await getAccessToken();
  if (accessToken === null) {
    throw new AuthenticationRequiredError();
  }
  try {
    return await requestAuthorizedJsonWithSchema(
      path,
      schema,
      accessToken,
      init
    );
  } catch (error) {
    if (error instanceof ApiRequestError && error.status === 401) {
      clearAuthSession();
    }
    throw error;
  }
}
