import type { Session, User } from "@supabase/supabase-js";

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";
export type AuthMode = "login" | "signup" | "forgot" | "reset" | "verify";
export type AuthPath = "/login" | "/signup" | "/verify-email" | "/forgot-password" | "/reset-password";

export interface AuthContextValue {
  user: User | null;
  session: Session | null;
  status: AuthStatus;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  signup: (email: string, password: string) => Promise<{ needsVerification: boolean }>;
  logout: () => Promise<void>;
  resetPassword: (email: string) => Promise<void>;
  updatePassword: (password: string) => Promise<void>;
  resendVerification: (email: string) => Promise<void>;
}

export class AuthError extends Error {
  constructor(public readonly code: string, message: string) {
    super(message);
    this.name = "AuthError";
  }
}
