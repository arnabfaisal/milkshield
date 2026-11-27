import { NextResponse } from "next/server";

export async function GET(): Promise<NextResponse> {
  return NextResponse.json({
    status: "ok",
    service: "milkshield-frontend",
    mockMode: (process.env.NEXT_PUBLIC_USE_MOCK_API ?? "true").toLowerCase() === "true",
    timestampUtc: new Date().toISOString(),
  });
}
