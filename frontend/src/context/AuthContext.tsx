"use client";

import React, { createContext, useContext, useState, useEffect, useCallback } from "react";

type UserProfile = {
  id: string;
  email: string;
  full_name: string;
  is_admin: boolean;
  profile?: { diet_type?: string } | null;
};

type AuthContextType = {
  user: UserProfile | null;
  token: string | null;
  isLoading: boolean;
  login: (token: string) => Promise<void>;
  logout: () => void;
  updateUser: (userData: Partial<UserProfile>) => void;
  showWelcome: boolean;
  setShowWelcome: (show: boolean) => void;
};

const AuthContext = createContext<AuthContextType | undefined>(undefined);

async function fetchUser(authToken: string, signal?: AbortSignal): Promise<UserProfile> {
  const res = await fetch("/api/users/me", {
    headers: { Authorization: `Bearer ${authToken}` },
    signal,
  });
  if (!res.ok) throw new Error("Could not load account");
  return res.json();
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [showWelcome, setShowWelcome] = useState(false);

  const logout = useCallback(() => {
    localStorage.removeItem("token");
    localStorage.removeItem("chatHistory");
    setToken(null);
    setUser(null);
    window.location.href = "/login";
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    async function initAuth() {
      const storedToken = localStorage.getItem("token");
      if (!storedToken) {
        setIsLoading(false);
        return;
      }

      try {
        const profile = await fetchUser(storedToken, controller.signal);
        if (!controller.signal.aborted) {
          setToken(storedToken);
          setUser(profile);
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          console.error("Failed to fetch user", error);
          logout();
        }
      } finally {
        if (!controller.signal.aborted) setIsLoading(false);
      }
    }
    // Hydrate the browser session after mounting, not during the server render.
    void Promise.resolve().then(() => {
      if (!controller.signal.aborted) return initAuth();
    });
    return () => controller.abort();
  }, [logout]);

  const login = async (newToken: string) => {
    const profile = await fetchUser(newToken);
    const previousToken = localStorage.getItem("token");
    if (previousToken && previousToken !== newToken) localStorage.removeItem("chatHistory");
    localStorage.setItem("token", newToken);
    setToken(newToken);
    setUser(profile);
    setShowWelcome(true);
  };

  const updateUser = (userData: Partial<UserProfile>) => {
    if (user) {
      setUser({ ...user, ...userData });
    }
  };

  return (
    <AuthContext.Provider value={{ user, token, isLoading, login, logout, updateUser, showWelcome, setShowWelcome }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
