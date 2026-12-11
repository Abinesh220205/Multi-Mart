import { Heart, MapPin, Package, User } from "lucide-react";
import { Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { useStore } from "@/context/StoreContext";
import { cn } from "@/utils/cn";

export default function AccountLayout() {
  const { session } = useAuth();
  const { base } = useStore();
  const location = useLocation();
  if (session?.role !== "customer") return <Navigate to={`${base}/login`} replace state={{ from: location.pathname }} />;
  const items = [{ to: `${base}/account`, label: "Profile", icon: User, end: true }, { to: `${base}/account/orders`, label: "My orders", icon: Package }, { to: `${base}/account/addresses`, label: "Addresses", icon: MapPin }, { to: `${base}/account/wishlist`, label: "Wishlist", icon: Heart }];
  return (
    <div className="mx-auto grid max-w-6xl gap-6 px-4 py-8 md:grid-cols-[200px_1fr]">
      <nav className="flex gap-1 overflow-x-auto md:flex-col" aria-label="Account">
        {items.map((i) => <NavLink key={i.to} to={i.to} end={i.end} className={({ isActive }) => cn("flex items-center gap-2 whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium", isActive ? "bg-primary/10 text-primary" : "text-muted-foreground hover:bg-muted")}><i.icon className="h-4 w-4" />{i.label}</NavLink>)}
      </nav>
      <div className="min-w-0"><Outlet /></div>
    </div>
  );
}
