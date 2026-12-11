import { Heart } from "lucide-react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState, FullPageSpinner, PageHeader } from "@/components/common/feedback";
import { ProductCard } from "@/components/store/ProductCard";
import { Button } from "@/components/ui/button";
import { useStore } from "@/context/StoreContext";
import { usePageTitle } from "@/hooks/useApi";
import { useWishlist } from "@/hooks/useWishlist";

export default function WishlistPage() {
  usePageTitle("Wishlist");
  const { base } = useStore();
  const q = useWishlist();
  if (q.isLoading) return <FullPageSpinner />;
  if (q.isError) return <ErrorState error={q.error} onRetry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Wishlist" />
      {!q.data?.length ? <EmptyState icon={Heart} title="Your wishlist is empty" description="Tap the heart on any product to save it for later." action={<Button asChild><Link to={`${base}/products`}>Browse products</Link></Button>} />
        : <div className="grid grid-cols-2 gap-4 md:grid-cols-3">{q.data.map((p) => <ProductCard key={p.id} product={p} />)}</div>}
    </>
  );
}
