import { BarChart3, ShieldCheck, Store, Truck } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/brand/Logo";

const POINTS = [
  { icon: Store, title: "Your own storefront", text: "A branded shop with your logo, colours and categories." },
  { icon: BarChart3, title: "Orders & analytics", text: "Track sales, stock and customers from one dashboard." },
  { icon: ShieldCheck, title: "Secure by design", text: "Every store's data is fully isolated from the others." },
  { icon: Truck, title: "Ready to sell", text: "Razorpay payments, coupons and inventory built in." },
];

export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle?: string; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-slate-950 p-12 text-white lg:flex lg:flex-col lg:justify-between">
        <div className="bg-mesh absolute inset-0 opacity-90" aria-hidden />
        <div className="bg-dots absolute inset-0 opacity-30 [mask-image:linear-gradient(to_bottom,black,transparent)]" aria-hidden />
        <Link to="/" className="relative"><Logo light size="lg" /></Link>
        <div className="relative max-w-md">
          <h2 className="font-display text-4xl font-extrabold leading-tight">Everything you need to <span className="bg-gradient-to-r from-indigo-300 to-fuchsia-300 bg-clip-text text-transparent">sell online</span>.</h2>
          <ul className="mt-10 space-y-5">
            {POINTS.map((p) => (
              <li key={p.title} className="flex gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/15"><p.icon className="h-5 w-5" /></span>
                <span><span className="block font-semibold">{p.title}</span><span className="text-sm text-white/65">{p.text}</span></span>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative text-xs text-white/50">© {new Date().getFullYear()} MultiMart</p>
      </aside>
      <main className="flex flex-col items-center justify-center bg-background px-4 py-10">
        <Link to="/" className="mb-8 lg:hidden"><Logo /></Link>
        <div className="reveal w-full max-w-md">
          <h1 className="font-display text-3xl font-extrabold">{title}</h1>
          {subtitle && <p className="mt-2 text-muted-foreground">{subtitle}</p>}
          <div className="mt-8 rounded-2xl border bg-card p-6 shadow-soft sm:p-8">{children}</div>
          {footer && <div className="mt-5 text-center text-sm text-muted-foreground">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
