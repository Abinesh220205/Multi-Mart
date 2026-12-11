import { BarChart3, Boxes, Building2, CreditCard, LayoutDashboard, Package, ScrollText, Settings, ShoppingBag, Tag, Tags, UserCog, UserRound, Users, Bell, Wallet } from "lucide-react";
import { Navigate, Route, Routes } from "react-router-dom";
import { DashboardLayout, type NavItem } from "@/layouts/DashboardLayout";
import { StorefrontLayout } from "@/layouts/StorefrontLayout";
import { useAuth } from "@/context/AuthContext";
import { RequireRole } from "@/routes/guards";
import LandingPage from "@/pages/LandingPage";
import LoginPage from "@/pages/auth/LoginPage";
import RegisterOwnerPage from "@/pages/auth/RegisterOwnerPage";
import ForgotPasswordPage from "@/pages/auth/ForgotPasswordPage";
import ResetPasswordPage from "@/pages/auth/ResetPasswordPage";
import VerifyEmailPage from "@/pages/auth/VerifyEmailPage";
import AdminDashboardPage from "@/pages/admin/AdminDashboardPage";
import AdminTenantsPage from "@/pages/admin/AdminTenantsPage";
import AdminSubscriptionsPage from "@/pages/admin/AdminSubscriptionsPage";
import AdminUsersPage from "@/pages/admin/AdminUsersPage";
import AdminSettingsPage from "@/pages/admin/AdminSettingsPage";
import { AdminAuditLogsPage, OwnerAuditLogsPage } from "@/pages/admin/AuditLogsPage";
import OverviewPage from "@/pages/tenant/OverviewPage";
import ProductsPage from "@/pages/tenant/ProductsPage";
import ProductFormPage from "@/pages/tenant/ProductFormPage";
import CategoriesPage from "@/pages/tenant/CategoriesPage";
import OrdersPage from "@/pages/tenant/OrdersPage";
import OrderDetailPage from "@/pages/tenant/OrderDetailPage";
import InventoryPage from "@/pages/tenant/InventoryPage";
import CustomersPage from "@/pages/tenant/CustomersPage";
import CustomerDetailPage from "@/pages/tenant/CustomerDetailPage";
import CouponsPage from "@/pages/tenant/CouponsPage";
import AnalyticsPage from "@/pages/tenant/AnalyticsPage";
import EmployeesPage from "@/pages/tenant/EmployeesPage";
import SettingsPage from "@/pages/tenant/SettingsPage";
import SubscriptionPage from "@/pages/tenant/SubscriptionPage";
import NotificationsPage from "@/pages/tenant/NotificationsPage";
import AccountPage from "@/pages/tenant/AccountPage";
import StoreHomePage from "@/pages/storefront/StoreHomePage";
import ProductListPage from "@/pages/storefront/ProductListPage";
import ProductDetailPage from "@/pages/storefront/ProductDetailPage";
import CartPage from "@/pages/storefront/CartPage";
import CheckoutPage from "@/pages/storefront/CheckoutPage";
import OrderSuccessPage from "@/pages/storefront/OrderSuccessPage";
import { StoreLoginPage, StoreRegisterPage } from "@/pages/storefront/StoreLoginPage";
import AccountLayout from "@/pages/customer/AccountLayout";
import CustomerProfilePage from "@/pages/customer/CustomerProfilePage";
import CustomerOrdersPage from "@/pages/customer/CustomerOrdersPage";
import CustomerOrderDetailPage from "@/pages/customer/CustomerOrderDetailPage";
import AddressesPage from "@/pages/customer/AddressesPage";
import WishlistPage from "@/pages/customer/WishlistPage";

const ADMIN_NAV: NavItem[] = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/admin/stores", label: "Stores", icon: Building2 },
  { to: "/admin/billing", label: "Plans & billing", icon: Wallet },
  { to: "/admin/users", label: "Users", icon: Users },
  { to: "/admin/audit", label: "Audit log", icon: ScrollText },
  { to: "/admin/settings", label: "Settings", icon: Settings },
  { to: "/admin/account", label: "My account", icon: UserRound },
];

const TENANT_NAV: NavItem[] = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/dashboard/orders", label: "Orders", icon: ShoppingBag, anyOf: ["orders:read", "orders:read_assigned"] },
  { to: "/dashboard/products", label: "Products", icon: Package, anyOf: ["products:read"] },
  { to: "/dashboard/categories", label: "Categories", icon: Tags, anyOf: ["categories:manage", "products:read"] },
  { to: "/dashboard/inventory", label: "Inventory", icon: Boxes, anyOf: ["inventory:read"] },
  { to: "/dashboard/customers", label: "Customers", icon: Users, anyOf: ["customers:read"] },
  { to: "/dashboard/coupons", label: "Coupons", icon: Tag, anyOf: ["coupons:manage"] },
  { to: "/dashboard/analytics", label: "Analytics", icon: BarChart3, anyOf: ["analytics:read"] },
  { to: "/dashboard/employees", label: "Employees", icon: UserCog, anyOf: ["employees:manage"] },
  { to: "/dashboard/subscription", label: "Subscription", icon: CreditCard, anyOf: ["settings:manage"] },
  { to: "/dashboard/audit", label: "Audit log", icon: ScrollText, anyOf: ["audit:read"] },
  { to: "/dashboard/settings", label: "Settings", icon: Settings, anyOf: ["settings:manage"] },
  { to: "/dashboard/notifications", label: "Notifications", icon: Bell },
  { to: "/dashboard/account", label: "My account", icon: UserRound },
];

function TenantShell() {
  const { session } = useAuth();
  return <DashboardLayout title={session?.tenant?.name ?? "Store"} subtitle={session?.role === "owner" ? "Owner dashboard" : "Staff dashboard"} nav={TENANT_NAV} notifications="/dashboard/notifications" logoUrl={session?.tenant?.logo_url} storeSlug={session?.tenant?.slug} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterOwnerPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />
      <Route path="/verify-email" element={<VerifyEmailPage />} />

      <Route element={<RequireRole roles={["super_admin"]} />}>
        <Route path="/admin" element={<DashboardLayout title="Platform Admin" subtitle="Super admin" nav={ADMIN_NAV} />}>
          <Route index element={<AdminDashboardPage />} />
          <Route path="stores" element={<AdminTenantsPage />} />
          <Route path="billing" element={<AdminSubscriptionsPage />} />
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="audit" element={<AdminAuditLogsPage />} />
          <Route path="settings" element={<AdminSettingsPage />} />
          <Route path="account" element={<AccountPage />} />
        </Route>
      </Route>

      <Route element={<RequireRole roles={["owner", "staff"]} />}>
        <Route path="/dashboard" element={<TenantShell />}>
          <Route index element={<OverviewPage />} />
          <Route path="orders" element={<OrdersPage />} />
          <Route path="orders/:id" element={<OrderDetailPage />} />
          <Route path="products" element={<ProductsPage />} />
          <Route path="products/new" element={<ProductFormPage />} />
          <Route path="products/:id" element={<ProductFormPage />} />
          <Route path="categories" element={<CategoriesPage />} />
          <Route path="inventory" element={<InventoryPage />} />
          <Route path="customers" element={<CustomersPage />} />
          <Route path="customers/:id" element={<CustomerDetailPage />} />
          <Route path="coupons" element={<CouponsPage />} />
          <Route path="analytics" element={<AnalyticsPage />} />
          <Route path="employees" element={<EmployeesPage />} />
          <Route path="subscription" element={<SubscriptionPage />} />
          <Route path="audit" element={<OwnerAuditLogsPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="notifications" element={<NotificationsPage />} />
          <Route path="account" element={<AccountPage />} />
        </Route>
      </Route>

      <Route path="/store/:slug" element={<StorefrontLayout />}>
        <Route index element={<StoreHomePage />} />
        <Route path="products" element={<ProductListPage />} />
        <Route path="products/:productSlug" element={<ProductDetailPage />} />
        <Route path="cart" element={<CartPage />} />
        <Route path="checkout" element={<CheckoutPage />} />
        <Route path="order-success/:orderId" element={<OrderSuccessPage />} />
        <Route path="login" element={<StoreLoginPage />} />
        <Route path="register" element={<StoreRegisterPage />} />
        <Route path="forgot-password" element={<ForgotPasswordPage />} />
        <Route path="reset-password" element={<ResetPasswordPage />} />
        <Route path="account" element={<AccountLayout />}>
          <Route index element={<CustomerProfilePage />} />
          <Route path="orders" element={<CustomerOrdersPage />} />
          <Route path="orders/:orderId" element={<CustomerOrderDetailPage />} />
          <Route path="addresses" element={<AddressesPage />} />
          <Route path="wishlist" element={<WishlistPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
