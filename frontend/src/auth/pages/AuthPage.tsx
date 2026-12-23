import { useEffect, useMemo, useState, type FormEvent, type InputHTMLAttributes } from "react";
import { ArrowLeft, CheckCircle2, Eye, EyeOff, HeartPulse, Mail, RefreshCw, ShieldCheck } from "lucide-react";
import { BrandMark } from "../../components/BrandMark";
import { LiquidButton } from "../../components/LiquidButton";
import { useAuth } from "../hooks/useAuth";
import { AuthError, type AuthMode } from "../types/auth.types";
import { getPasswordError, isValidEmail, validatePassword } from "../validation/auth.validation";
import { navigate } from "./AuthRoutes";

type Copy = Record<string, string>;

const PENDING_EMAIL_KEY = "nuvira_pending_verify_email";

const english: Copy = {
  secureAccess: "Secure access",
  brandTagline: "Evidence-grounded health intelligence with a calm, privacy-conscious experience.",
  loginTitle: "Welcome back",
  signupTitle: "Create your Nuvira account",
  forgotTitle: "Reset your password",
  resetTitle: "Choose a new password",
  verifyTitle: "Verify your email",
  loginSubtitle: "Sign in to continue to evidence-grounded health intelligence.",
  signupSubtitle: "Create a secure account for your personal Nuvira experience.",
  forgotSubtitle: "Enter your email and we will send a secure recovery link.",
  resetSubtitle: "Your new password must meet all security requirements.",
  verifySubtitle: "Check your inbox for the confirmation link from Nuvira.",
  email: "Email address",
  password: "Password",
  confirmPassword: "Confirm password",
  emailPlaceholder: "you@example.com",
  passwordPlaceholder: "Enter your password",
  submitLogin: "Sign in",
  submitSignup: "Create account",
  submitForgot: "Send recovery link",
  submitReset: "Update password",
  resend: "Resend verification email",
  backLogin: "Back to sign in",
  goLoginBtn: "Go to Sign in",
  continueChat: "Continue to Chat",
  noAccount: "Need an account?",
  haveAccount: "Already have an account?",
  signup: "Sign up",
  login: "Sign in",
  forgot: "Forgot password?",
  back: "Back to Nuvira",
  showPassword: "Show password",
  hidePassword: "Hide password",
  loading: "Please wait...",
  invalidEmail: "Enter a valid email address.",
  required: "This field is required.",
  mismatch: "Passwords do not match.",
  termsLabel: "I agree to the Terms of Use and Privacy Policy.",
  termsRequired: "Please agree to the Terms and Privacy Policy to continue.",
  weakPassword:
    "Use at least 12 characters with uppercase, lowercase, number, and special character (!@#$%^&*).",
  checkInbox: "We sent a confirmation link to your email.",
  verifyHelpTitle: "Didn't receive the email?",
  verifyHelpStep1: "Check your Spam, Junk, or Promotions folder.",
  verifyHelpStep2: "Open the message and click the confirmation link to activate your account.",
  verifyHelpStep3: "If needed, wait 60 seconds and click Resend below.",
  recoverySent: "If an account exists for this email, a recovery link has been sent.",
  resetSuccess: "Your password was updated. You can now sign in.",
  verified: "Your email is verified. You can continue to the chat now.",
  alreadyRegistered: "This email is already registered.",
  emailNotConfirmed: "Please verify your email before signing in.",
  invalidCredentials: "The email or password is incorrect.",
  rateLimited: "Too many attempts. Please wait a moment and try again.",
  expiredLink: "This link has expired or is no longer valid.",
  networkError: "Could not reach the authentication service. Check your connection and try again.",
  retry: "Retry",
  unexpected: "Something went wrong. Please try again.",
  passwordRules: "Password requirements",
  minLength: "12+ characters",
  uppercase: "One uppercase letter",
  lowercase: "One lowercase letter",
  number: "One number",
  specialChar: "One special character (!@#$%^&*)",
  medicalNote: "Your health information deserves careful protection.",
  sessionExpired: "This link is expired or invalid. Request a new one from password recovery.",
};

const arabic: Copy = {
  secureAccess: "وصول آمن",
  brandTagline: "ذكاء صحي مدعوم بالأدلة، بتجربة هادئة تحترم خصوصيتك.",
  loginTitle: "مرحباً بعودتك",
  signupTitle: "أنشئ حساب Nuvira",
  forgotTitle: "إعادة تعيين كلمة المرور",
  resetTitle: "اختر كلمة مرور جديدة",
  verifyTitle: "تحقق من بريدك الإلكتروني",
  loginSubtitle: "سجّل الدخول لمتابعة المعلومات الصحية المدعومة بالأدلة.",
  signupSubtitle: "أنشئ حساباً آمناً لتجربة Nuvira الشخصية.",
  forgotSubtitle: "أدخل بريدك وسنرسل رابط استعادة آمناً.",
  resetSubtitle: "يجب أن تستوفي كلمة المرور الجديدة جميع متطلبات الأمان.",
  verifySubtitle: "تحقق من صندوق الوارد للعثور على رابط التأكيد من Nuvira.",
  email: "البريد الإلكتروني",
  password: "كلمة المرور",
  confirmPassword: "تأكيد كلمة المرور",
  emailPlaceholder: "you@example.com",
  passwordPlaceholder: "أدخل كلمة المرور",
  submitLogin: "تسجيل الدخول",
  submitSignup: "إنشاء الحساب",
  submitForgot: "إرسال رابط الاستعادة",
  submitReset: "تحديث كلمة المرور",
  resend: "إعادة إرسال",
  backLogin: "العودة لتسجيل الدخول",
  goLoginBtn: "تسجيل الدخول الآن",
  continueChat: "المتابعة إلى المحادثة",
  noAccount: "ليس لديك حساب؟",
  haveAccount: "لديك حساب؟",
  signup: "أنشئ حسابًا",
  login: "سجّل الدخول",
  forgot: "هل نسيت كلمة المرور؟",
  back: "العودة إلى Nuvira",
  showPassword: "إظهار كلمة المرور",
  hidePassword: "إخفاء كلمة المرور",
  loading: "يرجى الانتظار...",
  invalidEmail: "أدخل بريداً إلكترونياً صحيحاً.",
  required: "هذا الحقل مطلوب.",
  mismatch: "كلمتا المرور غير متطابقتين.",
  termsLabel: "أوافق على شروط الاستخدام وسياسة الخصوصية.",
  termsRequired: "يرجى الموافقة على الشروط وسياسة الخصوصية للمتابعة.",
  weakPassword: "استخدم 12 حرفاً على الأقل مع حرف كبير وصغير ورقم وحرف خاص (!@#$%^&*).",
  checkInbox: "أرسلنا رابط التأكيد إلى بريدك.",
  verifyHelpTitle: "لم تجد الرسالة في صندوق الوارد؟",
  verifyHelpStep1: "تحقق من مجلد المهملات (Spam / Junk) أو الرسائل الترويجية.",
  verifyHelpStep2: "افتح الرسالة واضغط على رابط التأكيد لتفعيل حسابك.",
  verifyHelpStep3: "إذا لم تصلك بعد، يمكنك إعادة الإرسال أدناه بعد 60 ثانية.",
  recoverySent: "إذا كان هناك حساب بهذا البريد، فسيتم إرسال رابط الاستعادة.",
  resetSuccess: "تم تحديث كلمة المرور. يمكنك تسجيل الدخول الآن.",
  verified: "تم تأكيد بريدك الإلكتروني بنجاح. يمكنك الدخول إلى المحادثة الآن.",
  alreadyRegistered: "هذا البريد مسجّل بالفعل",
  emailNotConfirmed: "يرجى تأكيد بريدك الإلكتروني قبل تسجيل الدخول.",
  invalidCredentials: "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
  rateLimited: "محاولات كثيرة متتالية. انتظر لحظة وحاول مرة أخرى.",
  expiredLink: "انتهت صلاحية هذا الرابط أو لم يعد صالحاً.",
  networkError: "تعذّر الاتصال بخدمة المصادقة. تحقق من اتصالك بالإنترنت وحاول مرة أخرى.",
  retry: "إعادة المحاولة",
  unexpected: "حدث خطأ ما. حاول مرة أخرى.",
  passwordRules: "متطلبات كلمة المرور",
  minLength: "12 حرفاً أو أكثر",
  uppercase: "حرف كبير واحد",
  lowercase: "حرف صغير واحد",
  number: "رقم واحد",
  specialChar: "حرف خاص واحد (!@#$%^&*)",
  medicalNote: "معلوماتك الصحية تستحق حماية دقيقة.",
  sessionExpired: "هذا الرابط منتهي أو غير صالح. اطلب رابطاً جديداً من استعادة كلمة المرور.",
};

function useCopy(lang?: string) {
  const resolved = lang || localStorage.getItem("nuvira_lang") || "en";
  return resolved === "ar" ? arabic : english;
}

function localizedError(error: unknown, copy: Copy): { code: string; message: string } {
  if (!(error instanceof AuthError)) {
    return { code: "unexpected", message: copy.unexpected };
  }
  const map: Record<string, string> = {
    already_registered: copy.alreadyRegistered,
    email_not_confirmed: copy.emailNotConfirmed,
    invalid_credentials: copy.invalidCredentials,
    rate_limited: copy.rateLimited,
    expired_link: copy.expiredLink,
    network: copy.networkError,
  };
  return { code: error.code, message: map[error.code] || copy.unexpected };
}

function safeNext() {
  const next = new URLSearchParams(window.location.search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/chat";
}

export function AuthPage({
  mode,
  embedded = false,
  lang,
}: {
  mode: AuthMode;
  embedded?: boolean;
  lang?: string;
}) {
  const resolvedLang = lang || localStorage.getItem("nuvira_lang") || "en";
  const isRtl = resolvedLang === "ar";
  const copy = useCopy(resolvedLang);
  const { user, status, login, signup, resetPassword, updatePassword, resendVerification } = useAuth();

  const [email, setEmail] = useState(() => sessionStorage.getItem(PENDING_EMAIL_KEY) || "");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [agreedToTerms, setAgreedToTerms] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [errorCode, setErrorCode] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const [cooldown, setCooldown] = useState(0);

  useEffect(() => {
    setError("");
    setErrorCode("");
    setSuccess("");
  }, [mode]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = window.setInterval(() => {
      setCooldown((value) => (value <= 1 ? 0 : value - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [cooldown]);

  const title = copy[`${mode}Title`];
  const subtitle = copy[`${mode}Subtitle`];
  const passwordChecks = useMemo(() => getPasswordError(password), [password]);

  const validateEmail = () => {
    if (!email.trim()) {
      setError(copy.required);
      setErrorCode("required");
      return false;
    }
    if (!isValidEmail(email)) {
      setError(copy.invalidEmail);
      setErrorCode("invalidEmail");
      return false;
    }
    return true;
  };

  const validateNewPassword = () => {
    if (!validatePassword(password)) {
      setError(copy.weakPassword);
      setErrorCode("weakPassword");
      return false;
    }
    if (password !== confirmPassword) {
      setError(copy.mismatch);
      setErrorCode("mismatch");
      return false;
    }
    return true;
  };

  const runSubmit = async () => {
    setError("");
    setErrorCode("");
    setSuccess("");
    if ((mode === "login" || mode === "signup" || mode === "forgot") && !validateEmail()) return;
    if ((mode === "signup" || mode === "reset") && !validateNewPassword()) return;
    if (mode === "signup" && !agreedToTerms) {
      setError(copy.termsRequired);
      setErrorCode("termsRequired");
      return;
    }

    setBusy(true);
    try {
      const cleanEmail = email.trim();
      if (mode === "login") {
        await login(cleanEmail, password);
        navigate(safeNext());
        return;
      }
      if (mode === "signup") {
        const result = await signup(cleanEmail, password);
        if (result.needsVerification) {
          sessionStorage.setItem(PENDING_EMAIL_KEY, cleanEmail);
          setCooldown(60);
          navigate("/verify-email");
          return;
        }
        sessionStorage.removeItem(PENDING_EMAIL_KEY);
        navigate("/chat");
        return;
      }
      if (mode === "forgot") {
        await resetPassword(cleanEmail);
        setSuccess(copy.recoverySent);
        return;
      }
      if (mode === "reset") {
        await updatePassword(password);
        setSuccess(copy.resetSuccess);
        setPassword("");
        setConfirmPassword("");
        return;
      }
    } catch (authError) {
      const mapped = localizedError(authError, copy);
      setError(mapped.message);
      setErrorCode(mapped.code);
    } finally {
      setBusy(false);
    }
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    await runSubmit();
  };

  const resend = async () => {
    if (!validateEmail() || cooldown > 0) return;
    setError("");
    setErrorCode("");
    setSuccess("");
    setBusy(true);
    try {
      const cleanEmail = email.trim();
      await resendVerification(cleanEmail);
      sessionStorage.setItem(PENDING_EMAIL_KEY, cleanEmail);
      setSuccess(copy.checkInbox);
      setCooldown(60);
    } catch (authError) {
      const mapped = localizedError(authError, copy);
      setError(mapped.message);
      setErrorCode(mapped.code);
    } finally {
      setBusy(false);
    }
  };

  const titleText = title || copy.verifyTitle;
  const codeCopyMap: Record<string, string> = {
    already_registered: copy.alreadyRegistered,
    email_not_confirmed: copy.emailNotConfirmed,
    invalid_credentials: copy.invalidCredentials,
    rate_limited: copy.rateLimited,
    expired_link: copy.expiredLink,
    network: copy.networkError,
    required: copy.required,
    invalidEmail: copy.invalidEmail,
    weakPassword: copy.weakPassword,
    mismatch: copy.mismatch,
    termsRequired: copy.termsRequired,
  };
  const activeError = error ? codeCopyMap[errorCode] || error : "";
  return (
    <main
      dir={isRtl ? "rtl" : "ltr"}
      className={
        embedded
          ? "flex min-h-[calc(100dvh-4rem)] items-center justify-center px-4 py-8 sm:px-6"
          : "premium-page flex min-h-screen items-center justify-center bg-slate-950 px-4 py-10 sm:px-6"
      }
    >
      <div className="w-full max-w-5xl">
        {!embedded && (
          <div className="mb-8 flex items-center justify-between">
            <button
              type="button"
              onClick={() => navigate("/")}
              className="inline-flex items-center gap-2 text-sm font-semibold text-slate-300 transition hover:text-teal-300"
              aria-label={copy.back}
            >
              <ArrowLeft size={17} className="rtl:rotate-180" /> {copy.back}
            </button>
            <BrandMark />
          </div>
        )}
        <section className="grid overflow-hidden rounded-3xl border border-slate-700/70 bg-slate-900/80 shadow-2xl shadow-teal-950/30 md:grid-cols-[0.8fr_1.2fr]">
          <aside className="hidden flex-col justify-between border-e border-slate-700/70 bg-gradient-to-br from-teal-950/90 to-slate-950 p-10 md:flex">
            <div>
              <div className="mb-7 inline-flex rounded-2xl bg-teal-400/10 p-3 text-teal-300">
                <HeartPulse size={28} />
              </div>
              <h2 className="font-display text-3xl font-bold leading-tight text-white">Nuvira</h2>
              <p className="mt-4 max-w-xs text-sm leading-7 text-slate-300">{copy.brandTagline}</p>
            </div>
            <div className="flex items-center gap-3 text-xs font-semibold text-teal-200">
              <ShieldCheck size={18} /> {copy.medicalNote}
            </div>
          </aside>
          <div className="p-6 sm:p-10">
            <div className="mb-8">
              <p className="eyebrow text-teal-400">{copy.secureAccess}</p>
              <h1 className="mt-3 text-3xl font-black tracking-tight text-white">{titleText}</h1>
              <p className="mt-3 max-w-lg text-sm leading-6 text-slate-400">{subtitle}</p>
            </div>

            {mode === "verify" ? (
              <div className="space-y-5" role="status">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-teal-500/15 text-teal-300">
                  {user ? <CheckCircle2 size={30} /> : <Mail size={30} />}
                </div>
                <p className="text-base font-semibold leading-7 text-slate-200">
                  {user ? copy.verified : copy.checkInbox}
                </p>

                {!user && (
                  <>
                    <div className="rounded-2xl border border-slate-700/80 bg-slate-950/50 p-4 text-xs leading-6 text-slate-300">
                      <p className="mb-2 font-bold text-teal-300">{copy.verifyHelpTitle}</p>
                      <ul className="list-disc space-y-1 ps-5">
                        <li>{copy.verifyHelpStep1}</li>
                        <li>{copy.verifyHelpStep2}</li>
                        <li>{copy.verifyHelpStep3}</li>
                      </ul>
                    </div>

                    <Field
                      label={copy.email}
                      value={email}
                      onChange={setEmail}
                      type="email"
                      placeholder={copy.emailPlaceholder}
                      autoComplete="email"
                    />
                  </>
                )}

                {activeError && (
                  <p className="rounded-xl border border-red-400/30 bg-red-400/10 p-3 text-sm text-red-200" role="alert">
                    {activeError}
                  </p>
                )}
                {success && (
                  <p className="rounded-xl border border-teal-400/30 bg-teal-400/10 p-3 text-sm text-teal-100" role="status">
                    {success}
                  </p>
                )}

                {user ? (
                  <LiquidButton
                    variant="primary"
                    onClick={() => navigate("/chat")}
                    className="w-full"
                  >
                    {copy.continueChat}
                  </LiquidButton>
                ) : (
                  <>
                    <LiquidButton
                      variant="primary"
                      onClick={resend}
                      disabled={busy || cooldown > 0 || !email.trim()}
                      className="w-full"
                    >
                      {cooldown > 0 ? `${copy.resend} (${cooldown}s)` : copy.resend}
                    </LiquidButton>
                    <LiquidButton
                      variant="secondary"
                      onClick={() => navigate("/login")}
                      className="w-full"
                    >
                      {copy.backLogin}
                    </LiquidButton>
                  </>
                )}
              </div>
            ) : mode === "reset" && status === "unauthenticated" ? (
              <p className="rounded-2xl border border-amber-400/30 bg-amber-400/10 p-4 text-sm leading-6 text-amber-100" role="alert">
                {copy.sessionExpired}
              </p>
            ) : (
              <form onSubmit={submit} noValidate className="space-y-5">
                {(mode === "login" || mode === "signup" || mode === "forgot") && (
                  <Field
                    label={copy.email}
                    value={email}
                    onChange={setEmail}
                    type="email"
                    placeholder={copy.emailPlaceholder}
                    autoComplete="email"
                  />
                )}
                {(mode === "login" || mode === "signup" || mode === "reset") && (
                  <PasswordField
                    label={copy.password}
                    value={password}
                    onChange={setPassword}
                    show={showPassword}
                    setShow={setShowPassword}
                    showLabel={copy.showPassword}
                    hideLabel={copy.hidePassword}
                    placeholder={copy.passwordPlaceholder}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                  />
                )}
                {(mode === "signup" || mode === "reset") && (
                  <PasswordField
                    label={copy.confirmPassword}
                    value={confirmPassword}
                    onChange={setConfirmPassword}
                    show={showPassword}
                    setShow={setShowPassword}
                    showLabel={copy.showPassword}
                    hideLabel={copy.hidePassword}
                    placeholder={copy.passwordPlaceholder}
                    autoComplete="new-password"
                  />
                )}
                {(mode === "signup" || mode === "reset") && (
                  <div className="rounded-2xl border border-slate-700 bg-slate-950/50 p-4">
                    <p className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                      {copy.passwordRules}
                    </p>
                    <div className="grid gap-1 text-xs text-slate-400 sm:grid-cols-2">
                      <Rule valid={!passwordChecks?.includes("minLength")} text={copy.minLength} />
                      <Rule valid={!passwordChecks?.includes("uppercase")} text={copy.uppercase} />
                      <Rule valid={!passwordChecks?.includes("lowercase")} text={copy.lowercase} />
                      <Rule valid={!passwordChecks?.includes("number")} text={copy.number} />
                      <Rule valid={!passwordChecks?.includes("special")} text={copy.specialChar} />
                    </div>
                  </div>
                )}

                {mode === "signup" && (
                  <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-slate-700/80 bg-slate-950/40 p-3.5 text-xs leading-5 text-slate-300">
                    <input
                      type="checkbox"
                      checked={agreedToTerms}
                      onChange={(event) => setAgreedToTerms(event.target.checked)}
                      className="mt-0.5 h-4 w-4 shrink-0 cursor-pointer rounded accent-teal-500"
                    />
                    <span>{copy.termsLabel}</span>
                  </label>
                )}

                {activeError && (
                  <div className="space-y-3 rounded-xl border border-red-400/30 bg-red-400/10 p-3.5 text-sm text-red-200" role="alert">
                    <p>{activeError}</p>
                    {errorCode === "already_registered" && (
                      <button
                        type="button"
                        onClick={() => navigate("/login")}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-teal-500/20 px-3 py-1.5 text-xs font-bold text-teal-200 transition hover:bg-teal-500/30"
                      >
                        {copy.goLoginBtn}
                      </button>
                    )}
                    {errorCode === "network" && (
                      <button
                        type="button"
                        onClick={() => void runSubmit()}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-white/10 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-white/20"
                      >
                        <RefreshCw size={13} /> {copy.retry}
                      </button>
                    )}
                  </div>
                )}

                {success && (
                  <p className="rounded-xl border border-teal-400/30 bg-teal-400/10 p-3 text-sm text-teal-100" role="status">
                    {success}
                  </p>
                )}

                <LiquidButton type="submit" variant="primary" disabled={busy} className="w-full">
                  {busy ? copy.loading : copy[`submit${mode[0].toUpperCase()}${mode.slice(1)}`]}
                </LiquidButton>
              </form>
            )}

            {mode === "login" && (
              <button
                type="button"
                onClick={() => navigate("/forgot-password")}
                className="mt-5 text-sm font-semibold text-teal-300 hover:text-teal-200"
              >
                {copy.forgot}
              </button>
            )}
            {mode === "login" && (
              <p className="mt-7 text-center text-sm text-slate-400">
                {copy.noAccount}{" "}
                <button
                  type="button"
                  onClick={() => navigate("/signup")}
                  className="font-bold text-teal-300 hover:text-teal-200"
                >
                  {copy.signup}
                </button>
              </p>
            )}
            {mode === "signup" && (
              <p className="mt-7 text-center text-sm text-slate-400">
                {copy.haveAccount}{" "}
                <button
                  type="button"
                  onClick={() => navigate("/login")}
                  className="font-bold text-teal-300 hover:text-teal-200"
                >
                  {copy.login}
                </button>
              </p>
            )}
            {(mode === "forgot" || mode === "reset") && (
              <button
                type="button"
                onClick={() => navigate("/login")}
                className="mt-7 inline-flex items-center gap-2 text-sm font-semibold text-slate-300 hover:text-teal-300"
              >
                <ArrowLeft size={15} className="rtl:rotate-180" /> {copy.backLogin}
              </button>
            )}
          </div>
        </section>
      </div>
    </main>
  );
}

function Field({
  label,
  value,
  onChange,
  ...props
}: { label: string; value: string; onChange: (value: string) => void } & Omit<
  InputHTMLAttributes<HTMLInputElement>,
  "onChange" | "value"
>) {
  return (
    <label className="block text-sm font-semibold text-slate-200">
      {label}
      <input
        {...props}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        className="mt-2 w-full rounded-2xl border border-slate-700 bg-slate-950/70 px-4 py-3.5 text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-teal-400 focus:ring-4 focus:ring-teal-400/10"
      />
    </label>
  );
}

function PasswordField({
  label,
  value,
  onChange,
  show,
  setShow,
  showLabel,
  hideLabel,
  ...props
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  show: boolean;
  setShow: (value: boolean) => void;
  showLabel: string;
  hideLabel: string;
} & Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "value" | "type">) {
  const accessibleLabel = show ? hideLabel : showLabel;
  return (
    <label className="block text-sm font-semibold text-slate-200">
      {label}
      <span className="relative mt-2 block">
        <input
          {...props}
          type={show ? "text" : "password"}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-full rounded-2xl border border-slate-700 bg-slate-950/70 px-4 py-3.5 pe-12 text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-teal-400 focus:ring-4 focus:ring-teal-400/10"
        />
        <button
          type="button"
          onClick={() => setShow(!show)}
          className="absolute end-3 top-1/2 -translate-y-1/2 rounded-lg p-1 text-slate-400 hover:text-teal-300"
          aria-label={accessibleLabel}
        >
          {show ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </span>
    </label>
  );
}

function Rule({ valid, text }: { valid: boolean; text: string }) {
  return (
    <span className={valid ? "text-teal-300" : "text-slate-500"}>
      {valid ? "✓" : "○"} {text}
    </span>
  );
}
