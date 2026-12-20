/**
 * OrderLineItemsTable shows the descriptions and discounts carried from a quote.
 */
import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, it, expect, vi } from "vitest";
import { on } from "../../../lib/events";
import OrderLineItemsTable from "../OrderLineItemsTable";

const toast = vi.hoisted(() => ({ success: vi.fn(), error: vi.fn() }));
vi.mock("../../Toast", () => ({ useToast: () => toast }));

const baseOrder = {
  status: "shipped",
  tax_amount: "5.36",
  shipping_cost: "0.00",
  total_price: "76.61",
  grand_total: "81.97",
  lines: [{
    id: 1,
    product_name: "Custom Trophy",
    product_sku: "TROPHY",
    quantity: 2,
    unit_price: "42.56",
    total: "85.12",
    long_description: "Black Base (PLA Matte Charcoal)\nGold Plate with words",
  }],
};

const renderTable = (order) => render(<OrderLineItemsTable order={order} orderId={1} onOrderUpdated={vi.fn()} />);

describe("order line validation", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  function startEdit(overrides = {}) {
    const line = { ...baseOrder.lines[0], ...overrides };
    renderTable({ ...baseOrder, status: "confirmed", lines: [line, { ...line, id: 2, product_name: "Other" }] });
    fireEvent.click(screen.getAllByTitle("Edit line")[0]);
    fireEvent.change(screen.getByPlaceholderText(/Reason for change/), { target: { value: "Correction" } });
    return screen.getAllByRole("spinbutton");
  }

  it("keeps draft changes local on a 100-line order", () => {
    const reads = new Set();
    const lines = Array.from({ length: 100 }, (_, id) => ({
      ...baseOrder.lines[0],
      id: id + 1,
      get product_name() {
        reads.add(id);
        return `Product ${id}`;
      },
    }));
    renderTable({ ...baseOrder, status: "confirmed", lines });
    fireEvent.click(screen.getAllByTitle("Edit line")[0]);
    expect(reads.size).toBe(100);
    reads.clear();
    fireEvent.change(screen.getByPlaceholderText(/Reason for change/), { target: { value: "Correction" } });
    fireEvent.change(screen.getByLabelText("Quantity"), { target: { value: "3" } });
    fireEvent.change(screen.getByLabelText("Unit price"), { target: { value: "1.25" } });
    expect(reads.size).toBe(0);
    expect(screen.getByTitle("Save")).toBeEnabled();
  });

  it("places the required reason and Save beside the selected line and resets on switch", () => {
    startEdit();
    const row = screen.getByText("Custom Trophy").closest("tr").nextElementSibling;
    expect(within(row).getByPlaceholderText(/Reason for change/)).toHaveValue("Correction");
    expect(within(row).getByTitle("Save")).toBeEnabled();
    fireEvent.click(screen.getByTitle("Edit line"));
    expect(screen.getByPlaceholderText(/Reason for change/)).toHaveValue("");
    expect(screen.getByTitle("Save")).toBeDisabled();
    fireEvent.click(screen.getByTitle("Cancel"));
    expect(screen.queryByPlaceholderText(/Reason for change/)).toBeNull();
  });

  it("blocks zero quantity and negative price while allowing a free line", () => {
    const [qty, price] = startEdit();
    fireEvent.change(qty, { target: { value: "0" } });
    expect(screen.getByTitle("Save")).toBeDisabled();
    expect(screen.getByRole("alert")).toHaveTextContent(/Quantity/);
    fireEvent.change(qty, { target: { value: "1" } });
    fireEvent.change(price, { target: { value: "-1" } });
    expect(screen.getByTitle("Save")).toBeDisabled();
    fireEvent.change(price, { target: { value: "0" } });
    expect(screen.getByTitle("Save")).toBeEnabled();
    fireEvent.change(price, { target: { value: "-0.00" } });
    expect(screen.getByTitle("Save")).toBeEnabled();
    fireEvent.change(qty, { target: { value: "-0" } });
    expect(screen.getByTitle("Save")).toBeDisabled();
  });

  it("enforces the shipped floor and schema limits without requiring both fields", () => {
    const [qty, price] = startEdit({ shipped_quantity: "1.5" });
    const save = screen.getByTitle("Save");
    fireEvent.change(qty, { target: { value: "1" } });
    expect(save).toBeDisabled();
    fireEvent.change(qty, { target: { value: "1.5" } });
    expect(save).toBeEnabled();
    fireEvent.change(qty, { target: { value: "10001" } });
    expect(save).toBeDisabled();
    fireEvent.change(qty, { target: { value: "" } });
    expect(save).toBeEnabled();
    fireEvent.change(price, { target: { value: "100001" } });
    expect(save).toBeDisabled();
    fireEvent.change(price, { target: { value: "" } });
    expect(save).toBeDisabled();
  });

  it("compares decimal limits and shipped quantities without rounding", () => {
    const [qty, price] = startEdit({ shipped_quantity: "1.000000000000000001" });
    const save = screen.getByTitle("Save");
    fireEvent.change(qty, { target: { value: "1" } });
    expect(save).toBeDisabled();
    fireEvent.change(qty, { target: { value: "1.000000000000000001" } });
    expect(save).toBeEnabled();
    fireEvent.change(qty, { target: { value: "10000.0000000000001" } });
    expect(save).toBeDisabled();
    fireEvent.change(qty, { target: { value: "10000.00" } });
    fireEvent.change(price, { target: { value: "100000.000000000001" } });
    expect(save).toBeDisabled();
    fireEvent.change(price, { target: { value: "100000" } });
    expect(save).toBeEnabled();
    fireEvent.change(price, { target: { value: "1.00000000000000001e5" } });
    expect(save).toBeDisabled();
  });

  it.each([
    [422, { message: "Request validation failed", details: { errors: [
      { field: "lines.0.new_quantity", message: "below shipped" },
    ] } }, "Quantity: Below shipped"],
    [422, { detail: [{ loc: ["body", "lines", 0, "new_unit_price"], msg: "too high" }] }, "Unit price: Too high"],
    [400, { detail: "Cannot reduce shipped quantity" }, "Cannot reduce shipped quantity"],
  ])("shows a %i once at the edited row and preserves the draft", async (status, payload, message) => {
    const request = vi.fn().mockResolvedValue(new Response(JSON.stringify(payload), { status }));
    vi.stubGlobal("fetch", request);
    const globalError = vi.fn();
    const unsubscribe = on("api:error", globalError);
    try {
      const [qty, price] = startEdit();
      fireEvent.change(price, { target: { value: "12.34567890123456789" } });
      fireEvent.click(screen.getByTitle("Save"));
      expect(await within(qty.closest("tr")).findByRole("alert")).toHaveTextContent(message);
      expect(globalError).not.toHaveBeenCalled();
      expect(toast.error).not.toHaveBeenCalled();
      expect(JSON.parse(request.mock.calls[0][1].body).lines[0].new_unit_price).toBe("12.34567890123456789");
      expect(screen.getByPlaceholderText(/Reason for change/)).toHaveValue("Correction");
      fireEvent.change(qty, { target: { value: "3" } });
      expect(screen.queryByRole("alert")).toBeNull();
    } finally {
      unsubscribe();
    }
  });
});

describe("OrderLineItemsTable discounts", () => {
  it("shows the line description and the quote discount above the subtotal", () => {
    renderTable({
      ...baseOrder,
      discount_type: "percent",
      discount_value: "10.00",
      discount_label: "10% discount",
      discount_amount: "8.51",
    });
    expect(screen.getByText(/Gold Plate with words/)).toBeInTheDocument();
    expect(screen.getByText("Items total")).toBeInTheDocument();
    expect(screen.getByText("10% discount")).toBeInTheDocument();
    expect(screen.getByText("-$8.51")).toBeInTheDocument();
    expect(screen.getByText("$76.61")).toBeInTheDocument();
    expect(screen.getByText("$81.97")).toBeInTheDocument();
  });

  it("shows a line discount and the line amount before it", () => {
    renderTable({
      ...baseOrder,
      total_price: "76.61",
      lines: [{
        ...baseOrder.lines[0],
        total: "76.61",
        discount_type: "amount",
        discount_value: "8.51",
        discount_label: "Loyalty",
        discount_amount: "8.51",
      }],
    });
    expect(screen.getByText("Loyalty: -$8.51")).toBeInTheDocument();
    expect(screen.getAllByText("$85.12").length).toBe(2); // line amount + items total
    expect(screen.getByText("Line discounts")).toBeInTheDocument();
  });

  it("adds no rows for an order without discounts", () => {
    renderTable({ ...baseOrder, total_price: "85.12", grand_total: "91.08" });
    expect(screen.queryByText("Items total")).not.toBeInTheDocument();
    expect(screen.getAllByText("$85.12").length).toBe(2); // line + subtotal
  });
});
