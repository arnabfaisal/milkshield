import { apiClient } from "@/lib/api/client";
import { mockApiAdapter } from "@/lib/api/mockAdapter";
import { requestOperatorJsonWithSchema } from "@/lib/api/authenticated";
import { requestJsonWithSchema } from "@/lib/api/http";
import { assertLiveWritesEnabled } from "@/lib/api/mode";
import {
  LotPassportResponse,
  LotPassportResponseSchema,
  PassportIssueRequest,
  PassportIssueRequestSchema,
  PassportVerifyResponse,
  PassportVerifyResponseSchema,
} from "@/types/api";
export async function verifyLotPassport(
  lotId: string
): Promise<PassportVerifyResponse> {
  if (apiClient.isMockMode()) {
    return mockApiAdapter.verifyLotPassport(lotId);
  }
  return requestJsonWithSchema(
    `/api/v1/verify/${encodeURIComponent(lotId)}`,
    PassportVerifyResponseSchema
  );
}

export async function issueLotPassport(
  payload: PassportIssueRequest
): Promise<LotPassportResponse> {
  assertLiveWritesEnabled();
  const validatedPayload = PassportIssueRequestSchema.parse(payload);
  return requestOperatorJsonWithSchema(
    "/api/v1/verify/issue",
    LotPassportResponseSchema,
    {
      method: "POST",
      body: JSON.stringify(validatedPayload),
    }
  );
}
