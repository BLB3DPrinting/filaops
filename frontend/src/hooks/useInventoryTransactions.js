import { useEffect, useState } from "react";
import { useCRUD } from "./useCRUD";

const PAGE_SIZE = 100;

export function useInventoryTransactions() {
  const [filters, setFilterValues] = useState({
    product_id: "",
    transaction_type: "",
    location_id: "",
  });
  const [page, setPage] = useState(1);
  const { items, loading, error, fetchAll, refresh } = useCRUD(
    "/api/v1/admin/inventory/transactions",
    { immediate: false },
  );

  useEffect(() => {
    const active = Object.fromEntries(Object.entries(filters).filter(([, value]) => value));
    // The API returns an array without a total. Look ahead by one row.
    fetchAll({ ...active, limit: PAGE_SIZE + 1, offset: (page - 1) * PAGE_SIZE })
      .catch(() => {}); // useCRUD exposes the error for retry.
  }, [fetchAll, filters, page]);

  return {
    filters,
    setFilters(next) {
      setFilterValues(next);
      setPage(1);
    },
    page,
    setPage,
    reloadFirstPage() {
      setPage(1);
      // Trigger a read even if navigation already returned to page one during the save.
      setFilterValues(current => ({ ...current }));
    },
    hasNext: items.length > PAGE_SIZE,
    transactions: items.slice(0, PAGE_SIZE),
    loading,
    error,
    retry: () => refresh().catch(() => {}),
  };
}
