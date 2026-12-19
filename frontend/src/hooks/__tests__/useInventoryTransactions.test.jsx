import { act, renderHook, waitFor } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { useCRUD } from "../useCRUD";
import { useInventoryTransactions } from "../useInventoryTransactions";

const api = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock("../useApi", () => ({ useApi: () => api }));

it("ignores stale failures and keeps loading until the newest request settles", async () => {
  const old = Promise.withResolvers();
  const latest = Promise.withResolvers();
  api.get.mockReturnValueOnce(old.promise).mockReturnValueOnce(latest.promise);
  const { result } = renderHook(() => useCRUD("/items", { immediate: false }));
  let first, second;
  act(() => {
    first = result.current.fetchAll();
    second = result.current.fetchAll({ active: true });
  });
  await act(async () => {
    old.reject(new Error("obsolete"));
    await expect(first).rejects.toThrow("obsolete");
  });
  expect(result.current.loading).toBe(true);
  expect(result.current.error).toBeNull();
  await act(async () => {
    latest.resolve({ items: [1] });
    await second;
  });
  expect(result.current.items).toEqual([1]);
  expect(result.current.loading).toBe(false);
});

it("reloads the current filters when a page-two save finishes back on page one", async () => {
  api.get.mockResolvedValueOnce([1]).mockResolvedValueOnce([2])
    .mockResolvedValueOnce([3]).mockResolvedValueOnce([4]);
  const { result } = renderHook(() => useInventoryTransactions());
  await waitFor(() => expect(result.current.transactions).toEqual([1]));
  act(() => result.current.setPage(2));
  await waitFor(() => expect(result.current.transactions).toEqual([2]));
  const onSaved = result.current.reloadFirstPage;
  act(() => result.current.setFilters({ product_id: "7" }));
  await waitFor(() => expect(result.current.transactions).toEqual([3]));
  act(() => onSaved());
  await waitFor(() => expect(result.current.transactions).toEqual([4]));
  expect(api.get).toHaveBeenLastCalledWith("/api/v1/admin/inventory/transactions?product_id=7&limit=101&offset=0");
});

it("keeps the latest rows when a previous page arrives late", async () => {
  const old = Promise.withResolvers();
  api.get.mockReturnValueOnce(old.promise).mockResolvedValueOnce([2]);
  const { result } = renderHook(() => useInventoryTransactions());
  act(() => result.current.setPage(2));
  await waitFor(() => expect(result.current.transactions).toEqual([2]));
  await act(async () => old.resolve([1]));
  expect(result.current.transactions).toEqual([2]);
});

it("hides the extra row, retries the same filtered page and resets on filter change", async () => {
  const rows = Array.from({ length: 101 }, (_, i) => i);
  api.get.mockResolvedValueOnce(rows).mockResolvedValueOnce(rows)
    .mockRejectedValueOnce({ payload: { detail: [{ loc: ["body", "limit"], msg: "Invalid" }] } })
    .mockResolvedValueOnce([100]).mockResolvedValueOnce(rows.slice(0, 100));
  const { result } = renderHook(() => useInventoryTransactions());
  await waitFor(() => expect(result.current.hasNext).toBe(true));
  expect(result.current.transactions).toEqual(rows.slice(0, 100));
  act(() => result.current.setFilters({ product_id: "5" }));
  await waitFor(() => expect(result.current.loading).toBe(false));
  act(() => result.current.setPage(2));
  await waitFor(() => expect(result.current.error).toBe("Limit: Invalid"));
  expect(result.current.loading).toBe(false);
  await act(async () => { await result.current.retry(); });
  expect(api.get).toHaveBeenLastCalledWith("/api/v1/admin/inventory/transactions?product_id=5&limit=101&offset=100");
  expect(result.current.error).toBeNull();
  expect(result.current.transactions).toEqual([100]);
  act(() => result.current.setFilters({ product_id: "" }));
  await waitFor(() => expect(result.current.transactions).toHaveLength(100));
  expect(result.current.page).toBe(1);
  expect(result.current.hasNext).toBe(false);
  expect(api.get).toHaveBeenLastCalledWith("/api/v1/admin/inventory/transactions?limit=101&offset=0");
});
