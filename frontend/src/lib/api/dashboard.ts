import { apiClient } from "@/lib/api/client";
import { mockApiAdapter } from "@/lib/api/mockAdapter";
import { assertLiveWritesEnabled } from "@/lib/api/mode";
import { requestOperatorJsonWithSchema } from "@/lib/api/authenticated";
import {
  AlertDispatchRequest,
  AlertDispatchRequestSchema,
  AlertDispatchResponse,
  AlertDispatchResponseSchema,
  DashboardOverviewResponse,
  DashboardOverviewResponseSchema,
  LabCalibrationRecord,
  LabCalibrationRecordSchema,
  LabRecordCreateRequest,
  LabRecordCreateRequestSchema,
  LabRecalibrationRequest,
  LabRecalibrationRequestSchema,
  VillageRiskSummary,
  VillageRiskSummarySchema,
} from "@/types/api";

export async function getDashboardOverview(): Promise<DashboardOverviewResponse> {
  if (apiClient.isMockMode()) {
    return mockApiAdapter.getDashboardOverview();
  }
  return requestOperatorJsonWithSchema(
    "/api/v1/dashboard/overview",
    DashboardOverviewResponseSchema
  );
}

export async function createLabRecord(
  payload: LabRecordCreateRequest
): Promise<LabCalibrationRecord> {
  assertLiveWritesEnabled();
  const validatedPayload = LabRecordCreateRequestSchema.parse(payload);
  return requestOperatorJsonWithSchema(
    "/api/v1/dashboard/lab-records",
    LabCalibrationRecordSchema,
    {
      method: "POST",
      body: JSON.stringify(validatedPayload),
    }
  );
}

export async function recalibrateUnion(
  unionId: string,
  payload: LabRecalibrationRequest
): Promise<VillageRiskSummary> {
  assertLiveWritesEnabled();
  const validatedPayload = LabRecalibrationRequestSchema.parse(payload);
  return requestOperatorJsonWithSchema(
    `/api/v1/dashboard/unions/${encodeURIComponent(unionId)}/recalibrate`,
    VillageRiskSummarySchema,
    {
      method: "POST",
      body: JSON.stringify(validatedPayload),
    }
  );
}

export async function dispatchMonsoonAlerts(
  payload: AlertDispatchRequest
): Promise<AlertDispatchResponse> {
  assertLiveWritesEnabled();
  const validatedPayload = AlertDispatchRequestSchema.parse(payload);
  return requestOperatorJsonWithSchema(
    "/api/v1/dashboard/alerts",
    AlertDispatchResponseSchema,
    {
      method: "POST",
      body: JSON.stringify(validatedPayload),
    }
  );
}
