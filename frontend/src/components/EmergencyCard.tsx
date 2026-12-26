import { Siren } from "lucide-react";

export function EmergencyCard({ arabic = false }: { arabic?: boolean }) {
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
        </div>
      </div>
    </div>
  );
}
