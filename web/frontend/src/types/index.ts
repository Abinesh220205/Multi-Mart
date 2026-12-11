export type Money = string; // decimal string from the API, e.g. "199.00"

export interface Page<T> { items: T[]; total: number; page: number; page_size: number; pages: number }

export interface User { id: string; email: string; full_name: string; phone: string | null; account_type: string; is_active: boolean; email_verified: boolean }
export interface TenantBrief { id: string; name: string; slug: string; status: string; logo_url?: string | null }
export type Role = "super_admin" | "owner" | "staff" | "customer" | "none";
export interface Session {
  access_token: string; refresh_token: string; user: User; role: Role; permissions: string[]; tenant: TenantBrief | null;
}

export interface Tenant {
  id: string; name: string; slug: string; status: string; email: string | null; phone: string | null; description: string | null;
  logo_url: string | null; currency: string; tax_rate: Money; shipping_flat_rate: Money; free_shipping_threshold: Money | null;
  storefront: Record<string, string>; custom_domain: string | null; created_at: string;
}
export type PublicTenant = Pick<Tenant, "id" | "name" | "slug" | "description" | "logo_url" | "currency" | "storefront" | "free_shipping_threshold" | "shipping_flat_rate" | "tax_rate"> & { payment_methods: string[] };

export interface Category { id: string; name: string; slug: string; description: string | null; parent_id: string | null; image_url: string | null; sort_order: number; is_active: boolean; product_count: number }
export interface ProductImage { id: string; url: string; alt: string | null; position: number; is_primary: boolean }
export interface Variant { id: string; name: string; sku: string; attributes: Record<string, string>; price_override: Money | null; effective_price: Money; is_default: boolean; is_active: boolean; available_stock: number }
export interface Product {
  id: string; name: string; slug: string; description: string | null; sku: string; category_id: string | null; category_name: string | null;
  price: Money; discount_percent: Money; effective_price: Money; status: string; is_featured: boolean; rating_avg: Money; rating_count: number;
  images: ProductImage[]; variants: Variant[]; available_stock: number; in_stock: boolean; created_at: string;
}
export interface InventoryRow { id: string; product_id: string; variant_id: string; product_name: string; variant_name: string; sku: string; quantity_on_hand: number; quantity_reserved: number; available: number; low_stock_threshold: number; is_low: boolean }
export interface StockMovement { id: string; product_id: string; variant_id: string; movement_type: string; quantity_change: number; reserved_change: number; on_hand_after: number; note: string | null; created_at: string }

export interface Address { id: string; label: string | null; full_name: string; phone: string; line1: string; line2: string | null; city: string; state: string; postal_code: string; country: string; is_default: boolean }
export interface Customer { id: string; email: string; full_name: string; phone: string | null; status: string; created_at: string }
export interface CustomerDetail extends Customer { notes: string | null; total_orders: number; total_spent: Money; last_order_at: string | null; addresses: Address[] }

export interface CartLine { id: string; product_id: string; variant_id: string; product_name: string; product_slug: string; variant_name: string | null; image_url: string | null; unit_price: Money; original_price: Money; quantity: number; line_total: Money; available_stock: number; issue: string | null }
export interface Cart { id: string | null; items: CartLine[]; item_count: number; subtotal: Money; discount: Money; tax: Money; shipping: Money; total: Money; currency: string; coupon_code: string | null; coupon_error: string | null; has_issues: boolean }

export interface OrderItem { id: string; product_id: string; variant_id: string; product_name: string; variant_name: string | null; sku: string; unit_price: Money; quantity: number; line_total: Money }
export interface OrderSummary { id: string; order_number: string; status: string; payment_status: string; payment_method: string; total: Money; currency: string; customer_id: string; customer_name: string | null; customer_email: string | null; assigned_to_id: string | null; item_count: number; placed_at: string }
export interface OrderDetail extends OrderSummary {
  subtotal: Money; discount_total: Money; tax_total: Money; shipping_total: Money; coupon_code: string | null; shipping_address: Record<string, string>;
  notes: string | null; return_reason: string | null; items: OrderItem[]; expires_at: string | null;
  shipment: { carrier: string | null; tracking_number: string | null; tracking_url: string | null; status: string; shipped_at: string | null; delivered_at: string | null } | null;
  history: { from_status: string | null; to_status: string; note: string | null; created_at: string }[];
}
export interface Payment { id: string; order_id: string; provider: string; provider_order_id: string; provider_payment_id: string | null; amount: Money; refunded_amount: Money; currency: string; status: string; paid_at: string | null; created_at: string }
export interface PaymentOrder { payment_id: string; provider: string; key_id: string; provider_order_id: string; amount: number; currency: string; order_number: string; mock: boolean }

export interface Coupon { id: string; code: string; description: string | null; discount_type: "percentage" | "fixed"; value: Money; min_order_value: Money; max_discount: Money | null; starts_at: string | null; expires_at: string | null; usage_limit: number | null; per_customer_limit: number | null; customer_id: string | null; product_ids: string[]; is_active: boolean; used_count: number }
export interface Review { id: string; product_id: string; rating: number; title: string | null; comment: string | null; customer_name: string; is_visible: boolean; created_at: string }
export interface Employee { id: string; user_id: string; email: string; full_name: string; role: string; job_title: string | null; extra_permissions: string[]; permissions: string[]; is_active: boolean; created_at: string }
export interface Notification { id: string; type: string; title: string; message: string | null; is_read: boolean; created_at: string; data: Record<string, string> }
export interface Plan { id: string; code: string; name: string; description: string | null; price_monthly: Money; price_yearly: Money; max_products: number; max_staff: number; features: string[]; is_active: boolean }
export interface Subscription { id: string; tenant_id: string; tenant_name: string | null; plan: Plan; status: string; billing_cycle: string; current_period_end: string | null; trial_ends_at: string | null; products_used: number | null; staff_used: number | null }
export interface SubscriptionPayment { id: string; tenant_id: string; tenant_name: string | null; amount: Money; currency: string; status: string; reference: string | null; paid_at: string | null; created_at: string }
export interface AdminTenant { id: string; name: string; slug: string; status: string; email: string | null; plan_code: string | null; subscription_status: string | null; product_count: number; order_count: number; customer_count: number; revenue: Money; created_at: string }
export interface AdminUser { id: string; email: string; full_name: string; account_type: string; is_active: boolean; email_verified: boolean; last_login_at: string | null; created_at: string }
export interface AuditLog { id: string; user_id: string | null; action: string; entity_type: string | null; entity_id: string | null; changes: Record<string, unknown>; ip: string | null; created_at: string }

// ---- analytics (shapes returned by /analytics/* and /admin/analytics)
export interface AnalyticsOverview {
  total_revenue: Money; total_orders: number; total_customers: number; total_products: number; average_order_value: Money;
  revenue_this_month: Money; orders_today: number; status_distribution: Record<string, number>;
  recent_orders: { id: string; order_number: string; status: string; total: Money; customer_name: string; placed_at: string }[];
  low_stock_products: { product_id: string; name: string; available: number; threshold: number }[];
}
export interface SalesSeries { period: "daily" | "monthly"; series: { label: string; revenue: Money; orders: number }[] }
export interface ProductAnalytics {
  best_sellers: { product_id: string; name: string; units_sold: number; revenue: Money }[];
  low_stock: { product_id: string; name: string; available: number; threshold: number }[];
}
export interface PlatformOverview {
  tenants_by_status: Record<string, number>; total_tenants: number; total_orders: number; total_customers: number;
  gross_merchandise_value: Money; platform_revenue: Money; pending_revenue: Money; subscriptions_by_status: Record<string, number>;
  top_tenants: { id: string; name: string; revenue: Money; orders: number }[];
  monthly: { month: string; subscription_revenue: Money; new_tenants: number }[];
}
export interface PaymentSettings { razorpay_enabled: boolean; cod_enabled: boolean; razorpay_key_id: string | null; has_key_secret: boolean; has_webhook_secret: boolean; gateway_mode: string; webhook_url_path: string }
