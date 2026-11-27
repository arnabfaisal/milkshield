"use client";

import OperatorRouteGuard from "@/components/auth/OperatorRouteGuard";
import ProcessorDashboard from "@/components/processor/ProcessorDashboard";
import type { RoleEnum } from "@/types/api";

const DASHBOARD_ROLES: readonly RoleEnum[] = [
  "processor",
  "cooperative",
  "admin",
];

export default function DashboardPage() {
  return (
    <OperatorRouteGuard allowedRoles={DASHBOARD_ROLES}>
      <ProcessorDashboard />
    </OperatorRouteGuard>
  );
}
