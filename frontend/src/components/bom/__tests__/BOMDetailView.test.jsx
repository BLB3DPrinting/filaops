import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MockLocaleProvider } from "../../../test/mockLocaleProvider";
import BOMDetailView from "../BOMDetailView";

const routing = vi.hoisted(() => vi.fn(() => null));
const error = vi.hoisted(() => vi.fn());
vi.mock("../../routing/RoutingEditorContent", () => ({ default: routing }));
vi.mock("../../Toast", () => ({ useToast: () => ({ error }) }));

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

const openForm = () => fireEvent.click(screen.getByRole("button", { name: "Add Component" }));
const quantity = () => screen.getAllByRole("spinbutton")[0];

async function setup(lines = []) {
  const onUpdate = vi.fn();
  const post = vi.fn();
  vi.stubGlobal("fetch", async (url, options) => {
    if (options.method === "POST") return post(url, JSON.parse(options.body));
    if (url.includes("products")) {
      return Response.json([{ id: 7, name: "Bolt", sku: "B", unit: "EA" }]);
    }
    if (url.endsWith("/uom")) return Response.json([{ code: "EA" }]);
    return new Response(null, { status: 404 });
  });
  render(
    <MockLocaleProvider currency="USD" locale="en-US">
      <BOMDetailView bom={{ id: 42, product_id: 5, lines }} onUpdate={onUpdate} />
    </MockLocaleProvider>
  );
  openForm();
  fireEvent.click(screen.getByText("Select component..."));
  fireEvent.click(await screen.findByText(/Bolt \(B\)/));
  return { onUpdate, post };
}

describe("BOM component draft", () => {
  it("skips unchanged line costs and routing when editing quantity", async () => {
    const format = vi.spyOn(Intl.NumberFormat.prototype, "format", "get");
    await setup(Array.from({ length: 120 }, (_, id) => ({
      id, sequence: id + 1, component_name: "Nut", component_cost: "2", quantity: "3", line_cost: "6",
    })));
    expect(format.mock.calls.length).toBeGreaterThanOrEqual(240);
    expect(routing).toHaveBeenCalled();
    format.mockClear();
    routing.mockClear();
    fireEvent.change(quantity(), { target: { value: "12" } });
    expect(quantity()).toHaveValue(12);
    expect(format).not.toHaveBeenCalled();
    expect(routing).not.toHaveBeenCalled();
  });

  it("preserves the draft on cancel and failure and resets after a successful retry", async () => {
    const { post, onUpdate } = await setup();
    post.mockResolvedValueOnce(Response.json({ detail: "Invalid quantity" }, { status: 400 }))
      .mockResolvedValueOnce(Response.json({ id: 1, component_name: "Bolt", quantity: 4 }));
    fireEvent.change(quantity(), { target: { value: "3" } });
    fireEvent.click(screen.getByText("Cancel"));
    openForm();
    expect(quantity()).toHaveValue(3);
    const submit = () => fireEvent.click(screen.getAllByRole("button", { name: "Add Component" })[1]);
    submit();
    await waitFor(() => expect(error).toHaveBeenCalledWith("Failed to add BOM line: Invalid quantity"));
    expect(quantity()).toHaveValue(3);
    expect(onUpdate).not.toHaveBeenCalled();
    fireEvent.change(quantity(), { target: { value: "4" } });
    submit();
    await waitFor(() => expect(onUpdate).toHaveBeenCalledTimes(1));
    expect(post).toHaveBeenLastCalledWith(expect.stringMatching(/\/bom\/42\/lines$/), {
      component_id: 7, quantity: 4, unit: "EA", sequence: 1, scrap_factor: 0, notes: null,
    });
    openForm();
    expect(quantity()).toHaveValue(1);
    expect(screen.getByText("Select component...")).toBeInTheDocument();
  });
});
