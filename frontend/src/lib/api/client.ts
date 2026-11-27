import { z } from "zod";
import {
  AdvisoryRegistryResponse,
  AdvisoryRegistryResponseSchema,
  DashboardOverviewResponse,
  DashboardOverviewResponseSchema,
  PassportVerifyResponse,
  PassportVerifyResponseSchema,
  ScanCreateRequest,
  ScanResponse,
  ScanResponseSchema,
} from "@/types/api";
import { mockApiAdapter } from "@/lib/api/mockAdapter";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const USE_MOCK_API =
  (process.env.NEXT_PUBLIC_USE_MOCK_API ?? "true").toLowerCase() === "true";

async function fetchJsonWithSchema<T>(
  path: string,
  schema: z.ZodType<T, z.ZodTypeDef, unknown>,
  init?: RequestInit
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    throw new Error(`API error ${response.status} on ${path}`);
  }

  const raw: unknown = await response.json();
  return schema.parse(raw);
}

export const apiClient = {
  isMockMode(): boolean {
    return USE_MOCK_API;
  },

  async getAdvisoryRegistry(): Promise<AdvisoryRegistryResponse> {
    if (USE_MOCK_API) {
      return mockApiAdapter.getAdvisoryRegistry();
    }
    return fetchJsonWithSchema(
      "/api/v1/advisories/registry",
      AdvisoryRegistryResponseSchema
    );
  },

  async submitScan(payload: ScanCreateRequest): Promise<ScanResponse> {
    if (USE_MOCK_API) {
      return mockApiAdapter.submitScan(payload);
    }
    return fetchJsonWithSchema("/api/v1/scans", ScanResponseSchema, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  async getDashboardOverview(
    accessToken: string
  ): Promise<DashboardOverviewResponse> {
    if (USE_MOCK_API) {
      return mockApiAdapter.getDashboardOverview();
    }
    return fetchJsonWithSchema(
      "/api/v1/dashboard/overview",
      DashboardOverviewResponseSchema,
      {
        headers: {
          Authorization: `Bearer ${accessToken}`,
        },
      }
    );
  },

  async verifyLotPassport(lotId: string): Promise<PassportVerifyResponse> {
    if (USE_MOCK_API) {
      return mockApiAdapter.verifyLotPassport(lotId);
    }
    return fetchJsonWithSchema(
      `/api/v1/verify/${encodeURIComponent(lotId)}`,
      PassportVerifyResponseSchema
    );
  },
};
