import type { AuthError as SupabaseAuthError } from "@supabase/supabase-js";
import { supabase } from "../lib/supabase";
import { AuthError } from "../types/auth.types";

const redirectUrl = (path: string) => `${window.location.origin}${path}`;

export function toAuthError(error: unknown): AuthError {
  if (error instanceof AuthError) return error;
  const message = error instanceof Error ? error.message.toLowerCase() : "";
  if (message.includes("invalid login credentials")) {
    return new AuthError("invalid_credentials", "The email or password is incorrect.");
  }
  if (message.includes("email not confirmed")) {
    return new AuthError("email_not_confirmed", "Please verify your email before signing in.");
  }
  if (
    message.includes("already registered") ||
    message.includes("already been registered") ||
    message.includes("user already exists")
  ) {
    return new AuthError("already_registered", "This email is already registered.");
  }
  if (message.includes("rate limit") || message.includes("too many")) {
    return new AuthError("rate_limited", "Too many attempts. Please wait a moment and try again.");
  }
  if (message.includes("expired") || message.includes("invalid token")) {
    return new AuthError("expired_link", "This link has expired or is no longer valid.");
  }
  if (
    message.includes("network") ||
    message.includes("fetch") ||
    message.includes("timeout") ||
    message.includes("failed to")
  ) {
    return new AuthError(
      "network",
      "We could not reach the authentication service. Check your connection and try again."
    );
  }
  return new AuthError("unexpected", "Something went wrong. Please try again.");
}

async function unwrap(request: Promise<{ data?: unknown; error: SupabaseAuthError | null }>) {
  try {
    const { data, error } = await request;
    if (error) throw toAuthError(error);
    return data;
  } catch (err) {
    throw toAuthError(err);
  }
}

export const authService = {
  login(email: string, password: string) {
    return unwrap(supabase.auth.signInWithPassword({ email, password }));
  },
  async signup(email: string, password: string) {
    const data = await unwrap(
      supabase.auth.signUp({
        email,
        password,
        options: { emailRedirectTo: redirectUrl("/verify-email") },
      })
    );
    const identities = (data as { user?: { identities?: unknown[] } | null } | undefined)?.user?.identities;
    // Supabase returns an empty identities array without an error when email confirmation is on for an existing email.
    if (Array.isArray(identities) && identities.length === 0) {
      throw new AuthError("already_registered", "This email is already registered.");
    }
    return data as { session: object | null };
  },
  logout() {
    return unwrap(supabase.auth.signOut());
  },
  resetPassword(email: string) {
    return unwrap(supabase.auth.resetPasswordForEmail(email, { redirectTo: redirectUrl("/reset-password") }));
  },
  updatePassword(password: string) {
    return unwrap(supabase.auth.updateUser({ password }));
  },
  resendVerification(email: string) {
    return unwrap(
      supabase.auth.resend({
        type: "signup",
        email,
        options: { emailRedirectTo: redirectUrl("/verify-email") },
      })
    );
  },
};
