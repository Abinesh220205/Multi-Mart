import { useQuery } from "@tanstack/react-query";
import { Bell, ExternalLink, LogOut, Menu, X, type LucideIcon } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { Logo, StoreAvatar } from "@/components/brand/Logo";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { api } from "@/services/api";
import { cn } from "@/utils/cn";

export interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean; anyOf?: string[] }

interface Props { title: string; subtitle?: string; nav: NavItem[]; notifications?: string; logoUrl?: string | null; storeSlug?: string }

export function DashboardLayout({ title, subtitle, nav, notifications, logoUrl, storeSlug }: Props) {
  const { session, logout, can } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const items = nav.filter((n) => !n.anyOf || n.anyOf.some((p) => can(p)));
  const signOut = async () => { await logout(); navigate("/login", { replace: true }); };

  const unread = useQuery({
    queryKey: ["notifications", "unread"],
    queryFn: async () => (await api.get<{ count: number }>("/notifications/unread-count")).data.count,
    enabled: !!notifications,
    refetchInterval: 60_000,
  });

  const panel = (
    <div className="flex h-full flex-col bg-slate-950 text-slate-200">
      <div className="flex items-center gap-3 border-b border-white/10 px-5 py-5">
        {storeSlug ? <StoreAvatar name={title} logoUrl={logoUrl} className="h-11 w-11" /> : <Logo light size="sm" />}
        {storeSlug && <div className="min-w-0"><p className="truncate font-display text-sm font-bold text-white">{title}</p>{subtitle && <p className="truncate text-xs text-slate-400">{subtitle}</p>}</div>}
        {!storeSlug && subtitle && <span className="ml-auto rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-300">Admin</span>}
      </div>
      <nav className="flex-1 space-y-1 overflow-y-auto p-3" aria-label="Main">
        {items.map((n) => (
          <NavLink key={n.to} to={n.to} end={n.end} onClick={() => setOpen(false)}
            className={({ isActive }) => cn("group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
              isActive ? "bg-gradient-to-r from-indigo-500 to-fuchsia-500 text-white shadow-lg shadow-indigo-900/30" : "text-slate-400 hover:bg-white/5 hover:text-white")}>
            <n.icon className="h-[18px] w-[18px]" />{n.label}
          </NavLink>
        ))}
      </nav>
      <div className="space-y-2 border-t border-white/10 p-3">
        {storeSlug && (
          <a href={`/store/${storeSlug}`} target="_blank" rel="noreferrer" className="flex items-center gap-2 rounded-xl px-3 py-2 text-sm text-slate-400 hover:bg-white/5 hover:text-white"><ExternalLink className="h-4 w-4" />View storefront</a>
        )}
        <div className="flex items-center gap-3 rounded-xl bg-white/5 p-3">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-fuchsia-500 text-sm font-bold text-white">{session?.user.full_name?.[0]?.toUpperCase() ?? "U"}</span>
          <div className="min-w-0 flex-1"><p className="truncate text-sm font-semibold text-white">{session?.user.full_name}</p><p className="truncate text-xs capitalize text-slate-400">{session?.role?.replace("_", " ")}</p></div>
        </div>
        <button onClick={signOut} className="flex w-full items-center justify-center gap-2 rounded-xl bg-white/10 px-3 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-red-500/90"><LogOut className="h-4 w-4" />Log out</button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 lg:block">{panel}</aside>
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/50 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <aside className="absolute left-0 top-0 h-full w-72 shadow-2xl">
            {panel}
            <button aria-label="Close menu" onClick={() => setOpen(false)} className="absolute right-3 top-4 rounded-md p-1 text-slate-300 hover:bg-white/10"><X className="h-5 w-5" /></button>
          </aside>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center gap-3 border-b bg-white/80 px-4 backdrop-blur-xl md:px-6">
          <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="h-5 w-5" /></Button>
          <div className="min-w-0 flex-1 lg:hidden"><p className="truncate font-display text-sm font-bold">{title}</p></div>
          <div className="hidden flex-1 lg:block"><p className="text-sm text-muted-foreground">Welcome back, <span className="font-semibold text-foreground">{session?.user.full_name?.split(" ")[0]}</span></p></div>
          {notifications && (
            <Button variant="ghost" size="icon" className="relative" aria-label="Notifications" asChild>
              <Link to={notifications}>
                <Bell className="h-5 w-5" />
                {!!unread.data && <span className="absolute right-0.5 top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-destructive px-1 text-[10px] font-semibold text-white">{unread.data > 99 ? "99+" : unread.data}</span>}
              </Link>
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={signOut}><LogOut className="h-4 w-4" />Log out</Button>
        </header>
        <main className="flex-1 p-4 md:p-8"><div className="mx-auto max-w-7xl"><Outlet /></div></main>
      </div>
    </div>
  );
}
