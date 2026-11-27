import { apiClient } from "@/lib/api/client";

export class MockModeWriteDisabledError extends Error {
  constructor() {
    super("Live API actions are disabled while mock mode is enabled.");
    this.name = "MockModeWriteDisabledError";
  }
}

export function assertLiveWritesEnabled(): void {
  if (apiClient.isMockMode()) {
    throw new MockModeWriteDisabledError();
  }
}
