import { useEffect, useState, type ReactNode } from "react";
import { useAuth } from "../index";
import type { AuthMode, AuthPath } from "../types/auth.types";
import { AuthPage } from "./AuthPage";

export const authPaths = new Set<string>([
  "/login",
  "/signup",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
]);

export function pathToAuthMode(pathname: string): AuthMode {
  const normalized = pathname.replace(/\/+$/, "") || "/";
  if (normalized === "/signup") return "signup";
  if (normalized === "/verify-email") return "verify";
  if (normalized === "/forgot-password") return "forgot";
  if (normalized === "/reset-password") return "reset";
  return "login";
}

export function authModeToPath(mode: AuthMode): AuthPath {
  if (mode === "signup") return "/signup";
  if (mode === "verify") return "/verify-email";
  if (mode === "forgot") return "/forgot-password";
  if (mode === "reset") return "/reset-password";
  return "/login";
}

export function navigate(path: string) {
  if (window.location.pathname !== path) {
    window.history.pushState({}, "", path);
  }
  window.dispatchEvent(new PopStateEvent("popstate"));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

export function AuthRoutes({ children }: { children: ReactNode }) {
  const [path, setPath] = useState(window.location.pathname);
  const { status, user } = useAuth();

  useEffect(() => {
    const handlePopState = () => setPath(window.location.pathname);
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, []);

  if (status === "loading") {
    return <div className="w-full h-screen bg-slate-950" />;
  }

  if (authPaths.has(path)) {
    return <AuthPage mode={pathToAuthMode(path)} />;
  }

  if (!user) {
    return <AuthPage mode="login" />;
  }

  return children;
}
