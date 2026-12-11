import { Heart, LogIn, LogOut, Menu, Search, ShoppingBag, Store as StoreIcon, Truck, User, X } from "lucide-react";
import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { StoreAvatar } from "@/components/brand/Logo";
import { FullPageSpinner } from "@/components/common/feedback";
import { CategoryMenu, useCategoryTree } from "@/components/store/CategoryMenu";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/AuthContext";
import { StoreProvider, useStore } from "@/context/StoreContext";
import { useCart } from "@/hooks/useCart";
import { formatMoney } from "@/lib/utils";
import { getErrorCode } from "@/services/api";
import { cn } from "@/utils/cn";

function Shell() {
  const { store, isLoading, error, base, layout } = useStore();
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  const cart = useCart();
  const { tree } = useCategoryTree();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const customer = session?.role === "customer";

  if (isLoading) return <FullPageSpinner />;
  if (error || !store) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-3 px-4 text-center">
        <StoreIcon className="h-10 w-10 text-muted-foreground" />
        <h1 className="text-xl font-bold">{getErrorCode(error) === "store_unavailable" ? "This store is currently unavailable" : "Store not found"}</h1>
        <p className="text-sm text-muted-foreground">Check the address, or browse other stores on MultiMart.</p>
        <Button asChild><Link to="/">Browse stores</Link></Button>
      </div>
    );
  }

  const count = cart.data?.item_count ?? 0;
  const color = store.storefront.theme_color;
  const submit = (e: React.FormEvent) => { e.preventDefault(); navigate(`${base}/products${q.trim() ? `?q=${encodeURIComponent(q.trim())}` : ""}`); setOpen(false); };
  const signOut = async () => { await logout(); setOpen(false); navigate(base); };
  const dark = layout === "tech";

  const search = (cls?: string) => (
    <form onSubmit={submit} role="search" className={cls}>
      <div className="relative">
        <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={layout === "fresh" ? "Search fruits, milk, rice…" : "Search products"} aria-label="Search products"
          className={cn("h-10 w-full border bg-background pl-10 pr-3 text-sm focus:outline-none focus:ring-2 focus:ring-ring", layout === "fresh" ? "rounded-full" : layout === "boutique" || layout === "home" ? "rounded-sm" : "rounded-lg")} />
      </div>
    </form>
  );

  const actions = (
    <div className="flex items-center gap-1">
      {customer && <Button variant="ghost" size="icon" asChild aria-label="Wishlist"><Link to={`${base}/account/wishlist`}><Heart className="h-5 w-5" /></Link></Button>}
      <Button variant="ghost" size="icon" asChild aria-label={`Cart, ${count} items`} className="relative">
        <Link to={`${base}/cart`}><ShoppingBag className="h-5 w-5" />{count > 0 && <span className="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] font-bold text-primary-foreground">{count}</span>}</Link>
      </Button>
      {customer ? (
        <>
          <Button variant="ghost" size="sm" asChild><Link to={`${base}/account`}><User className="h-4 w-4" /><span className="hidden lg:inline">{session.user.full_name.split(" ")[0]}</span></Link></Button>
          <Button variant="outline" size="sm" onClick={signOut} aria-label="Log out"><LogOut className="h-4 w-4" /><span className="hidden sm:inline">Log out</span></Button>
        </>
      ) : <Button size="sm" asChild><Link to={`${base}/login`}><LogIn className="h-4 w-4" />Sign in</Link></Button>}
    </div>
  );

  const menuButton = <button className="rounded-md p-1.5 hover:bg-accent md:hidden" aria-label="Menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}>{open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}</button>;
  const brand = (cls?: string) => (
    <Link to={base} className={cn("flex min-w-0 items-center gap-2.5", cls)}>
      <StoreAvatar name={store.name} logoUrl={store.logo_url} color={color} className="h-10 w-10" />
      <span className="truncate font-display text-lg font-bold">{store.name}</span>
    </Link>
  );

  let header: React.ReactNode;
  if (layout === "boutique" || layout === "home") {
    // Centered masthead with the navigation underneath.
    header = (
      <header className={cn("sticky top-0 z-30 border-b backdrop-blur-xl", layout === "boutique" ? "bg-background/95" : "bg-background/90")}>
        <div className="mx-auto grid h-20 max-w-7xl grid-cols-[1fr_auto_1fr] items-center gap-4 px-4">
          <div className="flex items-center gap-2">{menuButton}<div className="hidden w-64 md:block">{search()}</div></div>
          <Link to={base} className="flex flex-col items-center text-center">
            <StoreAvatar name={store.name} logoUrl={store.logo_url} color={color} className="h-11 w-11" />
            <span className={cn("mt-1 max-w-[16rem] truncate text-sm font-semibold", layout === "boutique" ? "uppercase tracking-[0.28em]" : "tracking-wide")}>{store.name}</span>
          </Link>
          <div className="flex justify-end">{actions}</div>
        </div>
        <nav className="hidden justify-center border-t md:flex" aria-label="Categories">
          <ul className="flex items-center"><li><NavLink to={base} end className="px-3 py-2 text-sm font-medium hover:text-primary">Home</NavLink></li><li><NavLink to={`${base}/products`} end className="px-3 py-2 text-sm font-medium hover:text-primary">Shop all</NavLink></li></ul>
          <CategoryMenu />
        </nav>
      </header>
    );
  } else if (layout === "fresh") {
    header = (
      <header className="sticky top-0 z-30 border-b bg-background/95 backdrop-blur-xl">
        <div className="mx-auto flex h-[72px] max-w-7xl items-center gap-4 px-4">
          {menuButton}{brand()}
          {search("mx-auto hidden max-w-2xl flex-1 md:block")}
          <div className="ml-auto md:ml-0">{actions}</div>
        </div>
        <div className="hidden border-t bg-primary text-primary-foreground md:block">
          <nav className="mx-auto flex max-w-7xl items-center gap-2 px-4" aria-label="Categories">
            <NavLink to={`${base}/products`} className="px-3 py-2 text-sm font-semibold hover:underline">All products</NavLink>
            <CategoryMenu linkClassName="hover:text-white hover:underline" />
          </nav>
        </div>
      </header>
    );
  } else {
    // classic + tech
    header = (
      <header className={cn("sticky top-0 z-30 border-b backdrop-blur-xl", dark ? "bg-background/85 shadow-[0_1px_0_0_hsl(var(--primary)/.35)]" : "bg-background/90")}>
        <div className="mx-auto flex h-[68px] max-w-7xl items-center gap-4 px-4">
          {menuButton}{brand()}
          <nav className="ml-2 hidden md:block" aria-label="Categories"><CategoryMenu /></nav>
          {search("ml-auto hidden w-64 md:block")}
          <div className="ml-auto md:ml-0">{actions}</div>
        </div>
      </header>
    );
  }

  const mobile = open && (
    <div className="max-h-[75vh] space-y-3 overflow-y-auto border-b bg-background px-4 py-4 md:hidden">
      {search()}
      <Link to={base} onClick={() => setOpen(false)} className="block py-1 text-sm font-semibold">Home</Link>
      <Link to={`${base}/products`} onClick={() => setOpen(false)} className="block py-1 text-sm font-semibold">Shop all</Link>
      {tree.map((n) => (
        <div key={n.id}>
          <Link to={`${base}/products?category=${n.slug}`} onClick={() => setOpen(false)} className="block py-1 text-sm font-medium">{n.name}</Link>
          {n.children.map((c) => <Link key={c.id} to={`${base}/products?category=${c.slug}`} onClick={() => setOpen(false)} className="block py-1 pl-4 text-sm text-muted-foreground">{c.name}</Link>)}
        </div>
      ))}
      {customer && <Button variant="outline" className="w-full" onClick={signOut}><LogOut className="h-4 w-4" />Log out</Button>}
    </div>
  );

  const threshold = store.free_shipping_threshold ? formatMoney(store.free_shipping_threshold, store.currency) : null;

  return (
    <div data-store-theme={layout} className="flex min-h-screen flex-col bg-background text-foreground">
      {store.storefront.announcement
        ? <div className="bg-primary px-4 py-2 text-center text-xs font-medium tracking-wide text-primary-foreground">{store.storefront.announcement}</div>
        : threshold && <div className="flex items-center justify-center gap-2 bg-primary px-4 py-2 text-center text-xs font-medium text-primary-foreground"><Truck className="h-3.5 w-3.5" />Free shipping on orders above {threshold}</div>}
      {header}
      {mobile}
      <main className="flex-1"><Outlet /></main>
      <footer className="mt-16 border-t bg-muted/60">
        <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <div className="flex items-center gap-3"><StoreAvatar name={store.name} logoUrl={store.logo_url} color={color} className="h-12 w-12" /><p className="font-display text-xl font-bold">{store.name}</p></div>
            {store.description && <p className="mt-3 max-w-md text-sm text-muted-foreground">{store.description}</p>}
          </div>
          <div>
            <p className="mb-3 text-sm font-semibold">Shop</p>
            <ul className="space-y-1.5 text-sm text-muted-foreground">
              <li><Link className="hover:text-primary" to={`${base}/products`}>All products</Link></li>
              {tree.slice(0, 5).map((n) => <li key={n.id}><Link className="hover:text-primary" to={`${base}/products?category=${n.slug}`}>{n.name}</Link></li>)}
            </ul>
          </div>
          <div>
            <p className="mb-3 text-sm font-semibold">Account</p>
            <ul className="space-y-1.5 text-sm text-muted-foreground">
              <li><Link className="hover:text-primary" to={customer ? `${base}/account/orders` : `${base}/login`}>{customer ? "My orders" : "Sign in"}</Link></li>
              <li><Link className="hover:text-primary" to={`${base}/cart`}>Cart</Link></li>
              {!customer && <li><Link className="hover:text-primary" to={`${base}/register`}>Create account</Link></li>}
            </ul>
          </div>
        </div>
        <div className="border-t">
          <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-2 px-4 py-4 text-xs text-muted-foreground sm:flex-row">
            <p>{store.storefront.footer_text ?? `© ${new Date().getFullYear()} ${store.name}`}</p>
            <p className="flex items-center gap-4"><Link to="/" className="hover:text-primary">Powered by <span className="font-semibold text-foreground">MultiMart</span></Link></p>
          </div>
        </div>
      </footer>
    </div>
  );
}

export function StorefrontLayout() {
  return <StoreProvider><Shell /></StoreProvider>;
}
