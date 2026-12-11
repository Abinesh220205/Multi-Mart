import { ArrowRight, BarChart3, Boxes, Check, CreditCard, LogOut, Palette, ShieldCheck, Sparkles, Store, Tags, Users } from "lucide-react";
import { Link } from "react-router-dom";
import { Logo, StoreAvatar } from "@/components/brand/Logo";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAuth } from "@/context/AuthContext";
import { useGet, usePageTitle } from "@/hooks/useApi";
import { STORE_LAYOUTS, layoutOf } from "@/lib/storeThemes";
import { formatMoney } from "@/lib/utils";
import { homeFor } from "@/routes/guards";
import type { Plan, PublicTenant } from "@/types";

const FEATURES = [
  { icon: Palette, title: "A look of your own", text: "Upload your logo and banner, pick one of five storefront styles and set your brand colour." },
  { icon: Tags, title: "Nested categories", text: "Organise products into categories and sub-categories, each with its own image." },
  { icon: Boxes, title: "Inventory you can trust", text: "Live stock, reservations at checkout and a full movement history — no overselling." },
  { icon: CreditCard, title: "Payments built in", text: "Razorpay online payments with signed verification, plus cash on delivery and refunds." },
  { icon: BarChart3, title: "Analytics that matter", text: "Revenue, top products and order trends in a clean dashboard." },
  { icon: ShieldCheck, title: "Isolated and secure", text: "Every store's data is separated, with roles for owners, staff and customers." },
];

const STEPS = [
  { n: "01", title: "Create your store", text: "Sign up and name your store. It takes a minute." },
  { n: "02", title: "Add your brand & products", text: "Upload a logo, build categories and list your products." },
  { n: "03", title: "Start selling", text: "Share your storefront link and manage orders from your dashboard." },
];

export default function LandingPage() {
  usePageTitle("MultiMart — open your store, or shop them all");
  const { session, logout } = useAuth();
  const stores = useGet<PublicTenant[]>(["directory"], "/tenants/directory");
  const plans = useGet<Plan[]>(["plans"], "/subscriptions/plans");
  const signedIn = session && session.role !== "customer";
  return (
    <div className="min-h-screen bg-white text-slate-900">
      <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4">
          <Link to="/"><Logo /></Link>
          <nav className="hidden items-center gap-8 text-sm font-medium text-slate-600 md:flex" aria-label="Sections">
            <a href="#stores" className="hover:text-slate-900">Stores</a><a href="#features" className="hover:text-slate-900">Features</a><a href="#pricing" className="hover:text-slate-900">Pricing</a>
          </nav>
          <div className="flex items-center gap-2">
            {session ? (
              <>
                {signedIn && <Button asChild><Link to={homeFor(session.role)}>Open dashboard</Link></Button>}
                <Button variant="outline" onClick={() => void logout()}><LogOut className="h-4 w-4" />Log out</Button>
              </>
            ) : <><Button variant="ghost" asChild><Link to="/login">Sign in</Link></Button><Button asChild><Link to="/register">Start selling</Link></Button></>}
          </div>
        </div>
      </header>

      <section className="relative isolate overflow-hidden bg-slate-950 text-white">
        <div className="bg-mesh absolute inset-0 -z-10" aria-hidden />
        <div className="bg-dots absolute inset-0 -z-10 opacity-20 [mask-image:linear-gradient(to_bottom,black,transparent)]" aria-hidden />
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 py-20 md:py-28 lg:grid-cols-[1.1fr_1fr]">
          <div className="reveal">
            <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1 text-xs font-semibold backdrop-blur"><Sparkles className="h-3.5 w-3.5 text-fuchsia-300" />The commerce platform for growing brands</span>
            <h1 className="mt-6 text-5xl font-extrabold leading-[1.05] md:text-7xl">Your brand.<br />Our engine.<br /><span className="bg-gradient-to-r from-indigo-300 via-fuchsia-300 to-pink-300 bg-clip-text text-transparent">Infinite scale.</span></h1>
            <p className="mt-6 max-w-xl text-xl text-white/75">Launch your store in minutes, scale it for years.</p>
            <div className="mt-9 flex flex-wrap gap-3">
              <Button size="lg" className="bg-white text-slate-900 shadow-glow hover:bg-white" asChild><Link to="/register">Create your store<ArrowRight className="h-4 w-4" /></Link></Button>
              <Button size="lg" variant="outline" className="border-white/30 bg-white/5 text-white hover:bg-white/15 hover:text-white" asChild><a href="#stores">Browse stores</a></Button>
            </div>
          </div>
          <div className="relative hidden lg:block" aria-hidden>
            <div className="absolute -inset-6 rounded-[2rem] bg-gradient-to-br from-indigo-500/30 to-fuchsia-500/30 blur-3xl" />
            <div className="relative grid grid-cols-2 gap-4">
              {(stores.data?.slice(0, 4) ?? []).map((s, i) => (
                <div key={s.id} className={`animate-float overflow-hidden rounded-2xl border border-white/15 bg-white/10 p-3 backdrop-blur ${i % 2 ? "translate-y-8" : ""}`} style={{ animationDelay: `${i * 0.7}s` }}>
                  <div className="h-24 overflow-hidden rounded-xl" style={{ background: `linear-gradient(135deg, ${s.storefront.theme_color ?? "#4f46e5"}, #1e1b4b)` }}>{s.storefront.banner_url && <img src={s.storefront.banner_url} alt="" className="h-full w-full object-cover" />}</div>
                  <div className="mt-3 flex items-center gap-2"><StoreAvatar name={s.name} logoUrl={s.logo_url} color={s.storefront.theme_color} className="h-8 w-8 text-[10px]" /><span className="truncate text-sm font-semibold">{s.name}</span></div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section id="stores" className="mx-auto max-w-7xl scroll-mt-20 px-4 py-20">
        <div className="mb-10 max-w-2xl"><p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-600">Featured stores</p><h2 className="mt-2 text-3xl font-extrabold md:text-4xl">Discover brands built on MultiMart</h2><p className="mt-3 text-slate-600">Independent stores with their own identity, curated catalogues and secure checkout — all in one place.</p></div>
        {stores.isLoading ? <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{[1, 2, 3].map((i) => <Skeleton key={i} className="h-72 rounded-2xl" />)}</div>
          : !stores.data?.length ? <p className="text-slate-500">No stores are open yet. Be the first!</p>
          : <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">{stores.data.map((s) => (
              <Link key={s.id} to={`/store/${s.slug}`} className="group card-hover overflow-hidden rounded-2xl border bg-white shadow-soft">
                <div className="relative h-40 overflow-hidden" style={{ background: `linear-gradient(135deg, ${s.storefront.theme_color ?? "#4f46e5"}, #0f172a)` }}>
                  {s.storefront.banner_url && <img src={s.storefront.banner_url} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-700 group-hover:scale-110" />}
                  <span className="absolute right-3 top-3 rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-semibold text-white backdrop-blur">{STORE_LAYOUTS.find((l) => l.id === layoutOf(s.storefront))?.label}</span>
                </div>
                <div className="relative p-5 pt-8">
                  <StoreAvatar name={s.name} logoUrl={s.logo_url} color={s.storefront.theme_color} className="absolute -top-7 left-5 h-14 w-14 border-4 border-white shadow-md" />
                  <h3 className="text-lg font-bold group-hover:text-indigo-600">{s.name}</h3>
                  <p className="mt-1 line-clamp-2 text-sm text-slate-600">{s.description ?? s.storefront.hero_subtitle ?? "Visit the store"}</p>
                  <span className="mt-4 inline-flex items-center gap-1 text-sm font-semibold text-indigo-600">Visit store<ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-1" /></span>
                </div>
              </Link>))}</div>}
      </section>

      <section id="features" className="scroll-mt-20 bg-slate-50 py-20">
        <div className="mx-auto max-w-7xl px-4">
          <div className="mx-auto mb-12 max-w-2xl text-center"><p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-600">For sellers</p><h2 className="mt-2 text-3xl font-extrabold md:text-4xl">Everything to run your shop</h2></div>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {FEATURES.map((f) => (
              <div key={f.title} className="card-hover rounded-2xl border bg-white p-6 shadow-soft">
                <span className="flex h-12 w-12 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-white shadow-lg shadow-indigo-500/30"><f.icon className="h-6 w-6" /></span>
                <h3 className="mt-5 text-lg font-bold">{f.title}</h3><p className="mt-2 text-sm leading-relaxed text-slate-600">{f.text}</p>
              </div>))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-20">
        <div className="grid gap-8 md:grid-cols-3">
          {STEPS.map((s) => (<div key={s.n} className="relative rounded-2xl border p-6"><span className="gradient-text font-display text-5xl font-extrabold">{s.n}</span><h3 className="mt-3 text-lg font-bold">{s.title}</h3><p className="mt-1 text-sm text-slate-600">{s.text}</p></div>))}
        </div>
      </section>

      <section id="pricing" className="scroll-mt-20 bg-slate-50 py-20">
        <div className="mx-auto max-w-7xl px-4">
          <div className="mx-auto mb-12 max-w-2xl text-center"><p className="text-xs font-semibold uppercase tracking-[0.2em] text-indigo-600">Pricing</p><h2 className="mt-2 text-3xl font-extrabold md:text-4xl">Simple plans for sellers</h2></div>
          <div className="grid gap-6 md:grid-cols-3">
            {plans.data?.map((p, i) => (
              <div key={p.id} className={`relative rounded-2xl border bg-white p-7 shadow-soft ${i === 1 ? "border-indigo-500 ring-4 ring-indigo-500/10" : ""}`}>
                {i === 1 && <span className="absolute -top-3 left-1/2 -translate-x-1/2 rounded-full bg-gradient-to-r from-indigo-600 to-fuchsia-500 px-3 py-1 text-xs font-bold text-white">Most popular</span>}
                <h3 className="text-lg font-bold">{p.name}</h3>
                <p className="mt-3 font-display text-4xl font-extrabold">{Number(p.price_monthly) === 0 ? "Free" : formatMoney(p.price_monthly)}{Number(p.price_monthly) > 0 && <span className="text-sm font-medium text-slate-500"> /month</span>}</p>
                <p className="mt-2 text-sm text-slate-600">{p.description}</p>
                <ul className="my-6 space-y-2.5 text-sm">
                  <li className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-indigo-600" />Up to {p.max_products} products</li>
                  <li className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-indigo-600" />{p.max_staff} staff accounts</li>
                  {p.features.map((f) => <li key={f} className="flex gap-2"><Check className="h-4 w-4 shrink-0 text-indigo-600" />{f}</li>)}
                </ul>
                <Button className="w-full" variant={i === 1 ? "default" : "outline"} asChild><Link to="/register">Get started</Link></Button>
              </div>))}
          </div>
        </div>
      </section>

      <section className="px-4 py-20">
        <div className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl bg-slate-950 px-6 py-16 text-center text-white">
          <div className="bg-mesh absolute inset-0" aria-hidden />
          <div className="relative"><Users className="mx-auto h-10 w-10 text-fuchsia-300" /><h2 className="mt-4 text-3xl font-extrabold md:text-4xl">Ready to open your MultiMart store?</h2><p className="mx-auto mt-3 max-w-xl text-white/70">Join in minutes. Upload your logo, add your products and share your link.</p>
            <Button size="lg" className="mt-8 bg-white text-slate-900 hover:bg-white" asChild><Link to="/register"><Store className="h-5 w-5" />Create your store</Link></Button></div>
        </div>
      </section>

      <footer className="border-t bg-white">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 py-8 text-sm text-slate-500 sm:flex-row"><Logo size="sm" /><p>© {new Date().getFullYear()} MultiMart. All rights reserved.</p></div>
      </footer>
    </div>
  );
}
