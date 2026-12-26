import { useEffect, useState } from "react";
import { PhoneCall, Siren } from "lucide-react";

interface EmergencyGeo {
  number: string;
  country: string;
}

let cachedEmergencyGeo: EmergencyGeo | null = null;

export function EmergencyCard({ arabic = false }: { arabic?: boolean }) {
  const [geo, setGeo] = useState<EmergencyGeo | null>(cachedEmergencyGeo);

  useEffect(() => {
    if (cachedEmergencyGeo) return;
    let cancelled = false;
    const apiBase = ((import.meta as any).env?.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");
    fetch(`${apiBase}/emergency-info`, { credentials: "include" })
      .then((res) => (res.ok ? res.json() : null))
      .then((info) => {
        if (cancelled || !info?.number) return;
        const country = arabic
          ? info.country_ar || info.country_en || info.country_code || ""
          : info.country_en || info.country_ar || info.country_code || "";
        const resolved = { number: String(info.number), country: String(country) };
        cachedEmergencyGeo = resolved;
        setGeo(resolved);
      })
      .catch(() => {
        /* keep generic local-emergency guidance when offline */
      });
    return () => {
      cancelled = true;
    };
  }, [arabic]);

  return (
    <div
      className="relative overflow-hidden rounded-2xl border border-red-500/35 bg-gradient-to-r from-red-500/[0.14] via-red-500/[0.09] to-transparent p-5 text-red-100 shadow-[0_0_30px_-12px_rgba(239,68,68,0.45)]"
      role="alert"
    >
      <span className="absolute inset-y-0 start-0 w-1 bg-gradient-to-b from-red-400 to-orange-500" aria-hidden="true" />
      <div className="flex gap-3.5">
        <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-red-500/15 text-red-300 ring-1 ring-red-400/25">
          <Siren size={18} aria-hidden="true" />
        </span>
        <div>
          <h3 className="font-black tracking-tight text-red-200">
            {arabic ? "قد تكون هذه حالة طارئة" : "This may be an emergency"}
          </h3>
          <p className="mt-1.5 text-sm leading-6 text-red-100/80">
            {arabic
              ? "اتصل برقم الطوارئ المحلي في بلدك أو اطلب رعاية إسعافية الآن. لا تقد السيارة بنفسك إذا كنت تشعر بإغماء أو مرض شديد."
              : "Contact your local emergency number in your country or seek emergency care now. Do not drive yourself if you feel faint or severely unwell."}
          </p>
          {geo && (
            <div className="mt-3 flex flex-wrap items-center gap-3">
              <span className="text-xs font-semibold text-red-100/90">
                {arabic
                  ? `رقم الطوارئ المحلي (${geo.country}): ${geo.number}`
                  : `Local emergency (${geo.country}): ${geo.number}`}
              </span>
              <a
                href={`tel:${geo.number}`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-red-500 px-3 py-1.5 text-xs font-bold text-white transition hover:bg-red-600"
              >
                <PhoneCall size={13} />
                {arabic ? `اتصل بـ ${geo.number}` : `Call ${geo.number}`}
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
