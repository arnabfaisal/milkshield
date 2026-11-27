"use client";

import {
  createContext,
  type PropsWithChildren,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  AUTH_SESSION_STORAGE_KEY,
  AUTH_STATE_CHANGE_EVENT,
  clearAuthSession,
  getAccessToken,
  readAuthSession,
} from "@/lib/api/auth";
import {
  ApiRequestError,
  requestAuthorizedJsonWithSchema,
} from "@/lib/api/http";
import {
  AuthenticatedUserSchema,
  type AuthenticatedUser,
} from "@/types/api";

type SessionVerification = "ready" | "checking" | "offline" | "error";

interface AuthContextValue {
  user: AuthenticatedUser | null;
  verification: SessionVerification;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: PropsWithChildren) {
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [verification, setVerification] =
    useState<SessionVerification>("checking");

  useEffect(() => {
    let generation = 0;

    async function hydrateSession() {
      const currentGeneration = ++generation;
      const session = readAuthSession();
      if (session === null) {
        setUser(null);
        setVerification("ready");
        return;
      }

      setUser(session.user);
      setVerification("checking");
      try {
        const accessToken = await getAccessToken();
        if (generation !== currentGeneration) {
          return;
        }
        if (accessToken === null) {
          setUser(null);
          setVerification("ready");
          return;
        }
        const currentUser = await requestAuthorizedJsonWithSchema(
          "/api/v1/auth/me",
          AuthenticatedUserSchema,
          accessToken
        );
        if (generation === currentGeneration) {
          setUser(currentUser);
          setVerification("ready");
        }
      } catch (error) {
        if (generation !== currentGeneration) {
          return;
        }
        if (error instanceof ApiRequestError && error.status === 401) {
          clearAuthSession();
          return;
        }
        setVerification(
          error instanceof TypeError ? "offline" : "error"
        );
      }
    }

    const handleAuthChange = () => {
      void hydrateSession();
    };
    const handleStorage = (event: StorageEvent) => {
      if (
        event.key === null ||
        event.key === AUTH_SESSION_STORAGE_KEY
      ) {
        handleAuthChange();
      }
    };

    void hydrateSession();
    window.addEventListener(AUTH_STATE_CHANGE_EVENT, handleAuthChange);
    window.addEventListener("storage", handleStorage);
    return () => {
      generation += 1;
      window.removeEventListener(AUTH_STATE_CHANGE_EVENT, handleAuthChange);
      window.removeEventListener("storage", handleStorage);
    };
  }, []);

  return (
    <AuthContext.Provider value={{ user, verification }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within AuthProvider.");
  }
  return context;
}
