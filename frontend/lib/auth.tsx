"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { ApiError, api, getOrgSlug, setOrgSlugStored } from "./api";
import { setDisplayTimezone } from "./time";
import type { Me } from "./types";

type AuthState = {
  me: Me | null;
  loading: boolean;
  can: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<void>;
  loginDemo: (email: string) => Promise<void>;
  logout: () => Promise<void>;
  switchOrg: (slug: string) => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

async function fetchMe(): Promise<Me | null> {
  try {
    // Cheap probe that always answers 200, so anonymous visitors never produce a 401 in the console.
    const { authenticated } = await api.get<{ authenticated: boolean }>("/auth/session");
    if (!authenticated) return null;
    let me = await api.get<Me>("/me");
    // Several memberships and none chosen yet: pick the first (the header switcher can change it).
    const stored = getOrgSlug();
    if (!me.current && me.memberships.length > 0) {
      const slug = me.memberships.find((m) => m.org.slug === stored)?.org.slug ?? me.memberships[0].org.slug;
      setOrgSlugStored(slug);
      me = await api.get<Me>("/me");
    }
    setDisplayTimezone(me.current?.org.timezone); // show every timestamp in the organisation's timezone
    return me;
  } catch (e) {
    if (e instanceof ApiError && e.status === 401) return null;
    throw e;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    fetchMe()
      .then((m) => !cancelled && setMe(m))
      .catch(() => !cancelled && setMe(null))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    setOrgSlugStored(null);
    await api.post<Me>("/auth/login", { email, password });
    setMe(await fetchMe());
  }, []);

  const loginDemo = useCallback(async (email: string) => {
    setOrgSlugStored(null);
    await api.post<Me>("/auth/demo-login", { email });
    setMe(await fetchMe());
  }, []);

  const logout = useCallback(async () => {
    await api.post("/auth/logout");
    setOrgSlugStored(null);
    setDisplayTimezone(null);
    setMe(null);
  }, []);

  const switchOrg = useCallback(async (slug: string) => {
    setOrgSlugStored(slug);
    setMe(await fetchMe());
  }, []);

  // React Compiler memoizes this; no manual useMemo needed.
  const value: AuthState = {
    me,
    loading,
    can: (p) => !!me?.current?.permissions.includes(p),
    login,
    loginDemo,
    logout,
    switchOrg,
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
