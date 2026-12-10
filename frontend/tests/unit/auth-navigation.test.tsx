// @vitest-environment jsdom

import { act, createElement } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "@/components/auth/AuthProvider";
import OperatorNavigation from "@/components/layout/OperatorNavigation";
import {
  AUTH_SESSION_STORAGE_KEY,
  loginOperator,
} from "@/lib/api/auth";
import type { TokenPair } from "@/types/api";

const router = vi.hoisted(() => ({ replace: vi.fn() }));

vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/farmer",
}));

vi.mock("next/link", async () => {
  const React = await import("react");
  return {
    default: (props: {
      href: string;
      className?: string;
      children: import("react").ReactNode;
    }) =>
      React.createElement(
        "a",
        { href: props.href, className: props.className },
        props.children
      ),
  };
});

const processorUser = {
  user_id: "29e56a7c-6e8f-4f66-9c2c-b51d501c0d0a",
  identifier: "processor@milkshield.bd",
  role: "processor" as const,
  union_id: "shahjadpur",
  org_id: "39064df7-8fd0-4119-9433-9edb7ac4ad44",
  scoped_union_ids: ["shahjadpur"],
};

const tokenPair: TokenPair = {
  access_token: "test-access-token",
  refresh_token: "test-refresh-token",
  token_type: "bearer",
  expires_in: 1800,
  user: processorUser,
};

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("operator navigation auth state", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(async () => {
    vi.stubGlobal("IS_REACT_ACT_ENVIRONMENT", true);
    window.sessionStorage.clear();
    router.replace.mockReset();
    container = document.createElement("div");
    document.body.append(container);
    root = createRoot(container);
    await act(async () => {
      root.render(
        createElement(
          AuthProvider,
          null,
          createElement(OperatorNavigation)
        )
      );
    });
  });

  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
    vi.unstubAllGlobals();
  });

  it("switches immediately from Sign In to the user badge and back on sign out", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/login")) {
        return jsonResponse(tokenPair);
      }
      if (url.endsWith("/api/v1/auth/me")) {
        return jsonResponse(processorUser);
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });
    vi.stubGlobal("fetch", fetchMock);

    expect(container.textContent).toContain("Sign In");
    expect(container.textContent).not.toContain("Sign Out");

    await act(async () => {
      await loginOperator("processor@milkshield.bd", "valid-password");
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(container.textContent).toContain("processor@milkshield.bd");
    expect(container.textContent).toContain("Processor");
    expect(container.textContent).toContain("Sign Out");
    expect(
      fetchMock.mock.calls.some(([input]) =>
        String(input).endsWith("/api/v1/auth/me")
      )
    ).toBe(true);

    const signOutButton = Array.from(container.querySelectorAll("button")).find(
      (button) => button.textContent?.includes("Sign Out")
    );
    expect(signOutButton).toBeDefined();
    await act(async () => signOutButton?.click());

    expect(container.textContent).toContain("Sign In");
    expect(container.textContent).not.toContain("Sign Out");
    expect(window.sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY)).toBeNull();
    expect(router.replace).toHaveBeenCalledWith("/login");
  });

  it("clears a cached identity when the auth API returns 401", async () => {
    await act(async () => root.unmount());
    window.sessionStorage.setItem(
      AUTH_SESSION_STORAGE_KEY,
      JSON.stringify({ ...tokenPair, expires_at_ms: Date.now() + 60_000 })
    );
    const fetchMock = vi
      .fn()
      .mockResolvedValue(jsonResponse({ detail: "Unauthorized" }, 401));
    vi.stubGlobal("fetch", fetchMock);
    root = createRoot(container);

    await act(async () => {
      root.render(
        createElement(
          AuthProvider,
          null,
          createElement(OperatorNavigation)
        )
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(container.textContent).toContain("Sign In");
    expect(window.sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY)).toBeNull();
  });

  it("keeps the cached identity visible when session revalidation is offline", async () => {
    await act(async () => root.unmount());
    window.sessionStorage.setItem(
      AUTH_SESSION_STORAGE_KEY,
      JSON.stringify({ ...tokenPair, expires_at_ms: Date.now() - 1_000 })
    );
    const fetchMock = vi
      .fn()
      .mockRejectedValue(new TypeError("Failed to fetch"));
    vi.stubGlobal("fetch", fetchMock);
    root = createRoot(container);

    await act(async () => {
      root.render(
        createElement(
          AuthProvider,
          null,
          createElement(OperatorNavigation)
        )
      );
      await new Promise((resolve) => setTimeout(resolve, 0));
    });

    expect(container.textContent).toContain("processor@milkshield.bd");
    expect(container.textContent).toContain("Offline — cached session");
    expect(window.sessionStorage.getItem(AUTH_SESSION_STORAGE_KEY)).not.toBeNull();
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain("/api/v1/auth/refresh");
  });
});
