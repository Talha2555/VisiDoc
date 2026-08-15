"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { useRouter, usePathname } from "next/navigation";
import { api, UserProfile } from "./api";

interface AuthContextType {
  user: UserProfile | null;
  token: string | null;
  loading: boolean;
  login: (email: string, pass: string) => Promise<void>;
  register: (email: string, pass: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    const storedToken = localStorage.getItem("visidoc_token");
    if (storedToken) {
      setToken(storedToken);
      api
        .getProfile()
        .then((profile) => setUser(profile))
        .catch(() => {
          localStorage.removeItem("visidoc_token");
          setToken(null);
          setUser(null);
        })
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!loading && !user && pathname !== "/login") {
      router.push("/login");
    }
  }, [loading, user, pathname, router]);

  const login = async (email: string, pass: string) => {
    const params = new URLSearchParams();
    params.append("username", email);
    params.append("password", pass);

    const res = await api.login(params);
    localStorage.setItem("visidoc_token", res.access_token);
    setToken(res.access_token);
    const profile = await api.getProfile();
    setUser(profile);
    router.push("/");
  };

  const register = async (email: string, pass: string) => {
    await api.register(email, pass);
    await login(email, pass);
  };

  const logout = () => {
    localStorage.removeItem("visidoc_token");
    setToken(null);
    setUser(null);
    router.push("/login");
  };

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
