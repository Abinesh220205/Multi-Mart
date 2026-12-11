export type StoreLayout = "classic" | "boutique" | "tech" | "fresh" | "home";

export const STORE_LAYOUTS: { id: StoreLayout; label: string; blurb: string; swatch: string }[] = [
  { id: "classic", label: "Classic", blurb: "Clean and versatile — works for any kind of store.", swatch: "linear-gradient(135deg,#4f46e5,#a855f7)" },
  { id: "boutique", label: "Boutique", blurb: "Editorial serif look with big photography. Great for fashion and lifestyle.", swatch: "linear-gradient(135deg,#111827,#db2777)" },
  { id: "tech", label: "Tech Dark", blurb: "Dark, sharp and techy. Great for electronics and gadgets.", swatch: "linear-gradient(135deg,#0b1020,#2563eb)" },
  { id: "fresh", label: "Fresh Market", blurb: "Bright and friendly with round shapes. Great for grocery and food.", swatch: "linear-gradient(135deg,#16a34a,#bef264)" },
  { id: "home", label: "Warm Home", blurb: "Warm, calm and spacious. Great for furniture and decor.", swatch: "linear-gradient(135deg,#b45309,#f5e6d3)" },
];

export function layoutOf(storefront: Record<string, string> | undefined): StoreLayout {
  const v = storefront?.layout;
  return STORE_LAYOUTS.some((l) => l.id === v) ? (v as StoreLayout) : "classic";
}
