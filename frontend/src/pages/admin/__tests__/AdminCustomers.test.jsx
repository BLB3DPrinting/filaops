import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, expect, it, vi } from "vitest";
import AdminCustomers from "../AdminCustomers";

const api = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock("../../../hooks/useApi", () => ({ useApi: () => api }));
vi.mock("../../../hooks/useFormatCurrency", () => ({ useFormatCurrency: () => String }));
vi.mock("../../../components/Toast", () => ({
  useToast: () => ({ success: vi.fn(), error: vi.fn() }),
}));
vi.mock("../../../components/customers/CustomerModal", () => ({
  default: ({ onSave }) => <button onClick={() => onSave({})}>Submit</button>,
}));

const url = "/api/v1/admin/customers?limit=200";
const active = { id: 1, full_name: "Lee", status: "active" };
const inactive = { id: 2, full_name: "Kim", status: "inactive" };

beforeEach(() => {
  vi.resetAllMocks();
  api.get.mockResolvedValueOnce([active, inactive]);
  render(<MemoryRouter><AdminCustomers /></MemoryRouter>);
});

it("requests all statuses on mount and when clearing an empty status filter", async () => {
  await screen.findByText("Kim");
  expect(api.get).toHaveBeenCalledTimes(1);
  expect(api.get).toHaveBeenCalledWith(url + "&include_inactive=true");
  api.get.mockResolvedValueOnce([]).mockResolvedValueOnce([active, inactive]);
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "suspended" } });
  fireEvent.click(await screen.findByText("Clear filters"));
  await screen.findByText("Kim");
  expect(api.get).toHaveBeenLastCalledWith(url + "&include_inactive=true");
});

it("retries only the filtered read after a successful save", async () => {
  await screen.findByText("Kim");
  api.get.mockResolvedValueOnce([active])
    .mockRejectedValueOnce({ payload: { detail: "List unavailable" } })
    .mockResolvedValueOnce([{ ...active, full_name: "Alex" }]);
  api.post.mockResolvedValueOnce({ id: 3 });
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "active" } });
  await screen.findByText("Lee");
  fireEvent.click(screen.getByText("+ Add Customer"));
  fireEvent.click(screen.getByText("Submit"));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Customer saved.*List unavailable/);
  expect(screen.queryByText("Lee")).toBeNull();
  fireEvent.click(screen.getByText("Retry"));
  await screen.findByText("Alex");
  expect(api.post).toHaveBeenCalledTimes(1);
  expect(api.get.mock.calls.slice(1)).toEqual(Array(3).fill([url + "&status=active"]));
  expect(screen.queryByRole("alert")).toBeNull();
});
