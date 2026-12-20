/**
 * OrderLineItemsTable - Line items table with inline qty/price editing.
 *
 * Extracted from OrderDetail.jsx (DEBT-1 D1-C). Markup and handlers moved
 * verbatim; edit state is local, order refresh flows via onOrderUpdated.
 */
import { useState } from "react";
import { useApi } from "../../hooks/useApi";
import { messageFromErrorBody, messageForCaughtError } from "../../lib/responseError";
import { useToast } from "../Toast";
import LineDescription from "../discounts/LineDescription";
import { money, negativeMoney, savedLineGross, savedSummaryRows } from "../../lib/discounts";

// Compare nonnegative decimals by decimal point position, then significant
// digits. Never convert the amount to a float or expand exponent notation.
function decimalParts(value) {
  const match = /^([+-]?)(\d*)(?:\.(\d*))?(?:[eE]([+-]?\d+))?$/.exec(String(value));
  if (!match) return null;
  const [, sign, whole, fraction = "", exponent = "0"] = match;
  if (!whole && !fraction) return null;
  const digits = (whole + fraction).replace(/^0+/, "");
  if (!digits) return { position: -Infinity, digits: "" };
  if (sign === "-") return null;
  const position = digits.length - fraction.length + Number(exponent);
  if (!Number.isSafeInteger(position)) return null;
  return { position, digits };
}

function lessThan(a, b) {
  if (a.position !== b.position) return a.position < b.position;
  const width = Math.max(a.digits.length, b.digits.length);
  return a.digits.padEnd(width, "0") < b.digits.padEnd(width, "0");
}

function validateLine(quantity, price, shipped, reason) {
  if (quantity === "" && price === "") return "Enter a quantity or unit price.";
  if (quantity !== "") {
    const qty = decimalParts(quantity);
    if (!qty?.digits || lessThan(decimalParts("10000"), qty)) {
      return "Quantity must be greater than zero and at most 10,000.";
    }
    const minimum = decimalParts(shipped);
    if (minimum && lessThan(qty, minimum)) return `Quantity cannot be less than the ${shipped} already shipped.`;
  }
  if (price !== "") {
    const amount = decimalParts(price);
    if (!amount || lessThan(decimalParts("100000"), amount)) {
      return "Unit price must be between 0 and 100,000.";
    }
  }
  if (reason.length > 500) return "Reason must be at most 500 characters.";
  return "";
}

export default function OrderLineItemsTable({ order, orderId, onOrderUpdated }) {
  const api = useApi();
  const toast = useToast();

  // Line editing state
  const [editingLineId, setEditingLineId] = useState(null);
  const [editQty, setEditQty] = useState("");
  const [editPrice, setEditPrice] = useState("");
  const [editReason, setEditReason] = useState("");
  const [savingLineEdit, setSavingLineEdit] = useState(false);
  const [removingLineId, setRemovingLineId] = useState(null);
  const [saveError, setSaveError] = useState("");
  const editingLine = order.lines.find(line => line.id === editingLineId);
  const validationError = editingLine
    ? validateLine(editQty, editPrice, editingLine.shipped_quantity || 0, editReason)
    : "";
  const canSave = Boolean(editingLine && !savingLineEdit && !validationError && editReason.trim());

  const handleSaveLineEdit = async (lineId) => {
    if (!canSave) return;
    setSaveError("");
    setSavingLineEdit(true);
    try {
      await api.patch(`/api/v1/sales-orders/${orderId}/lines`, {
        lines: [{
          line_id: lineId,
          new_quantity: editQty || undefined,
          new_unit_price: editPrice || undefined,
          reason: editReason,
        }],
      }, { inlineValidation: true });
      toast.success("Line updated");
      setEditingLineId(null);
      setEditQty("");
      setEditPrice("");
      setEditReason("");
      onOrderUpdated();
    } catch (err) {
      if (err.status === 400 || err.status === 422 || err.status == null) {
        setSaveError(messageFromErrorBody(err.payload, {
          new_quantity: "Quantity",
          new_unit_price: "Unit price",
        }) || messageForCaughtError(err, "Failed to update line"));
      }
    } finally {
      setSavingLineEdit(false);
    }
  };

  const handleRemoveLine = async (line) => {
    const label = line.product_name || line.material_name || line.description || `Line ${line.id}`;
    if (!window.confirm(`Remove "${label}" from this order? This cannot be undone.`)) return;
    setRemovingLineId(line.id);
    try {
      await api.del(`/api/v1/sales-orders/${orderId}/lines/${line.id}`);
      toast.success(`${label} removed from order`);
      onOrderUpdated();
    } catch (err) {
      toast.error(err.message || "Failed to remove line");
    } finally {
      setRemovingLineId(null);
    }
  };

  const canEditLines = () => {
    return order && ["pending", "confirmed", "in_production", "on_hold"].includes(order.status);
  };

  return (
        <div className="bg-[var(--paper)] border border-[var(--rule-hair)] rounded-xl p-6 shadow-[var(--shadow-pop)]">
          <h2 className="text-lg font-semibold text-[var(--ink)] mb-4">Line Items</h2>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-[var(--rule-hair)] text-[var(--ink-3)]">
                <th className="text-left py-2 px-3">Product</th>
                <th className="text-left py-2 px-3">SKU</th>
                <th className="text-right py-2 px-3">Qty</th>
                <th className="text-right py-2 px-3">Shipped</th>
                <th className="text-right py-2 px-3">Unit Price</th>
                <th className="text-right py-2 px-3">Total</th>
                {canEditLines() && <th className="text-center py-2 px-3 w-16"></th>}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--rule-hair)]">
              {order.lines.map((line, idx) => {
                const isEditing = editingLineId === line.id;
                const shipped = parseFloat(line.shipped_quantity || 0);
                const lineLabel = line.product_name || line.material_name || line.description || "One-time line";
                const lineCode = line.product_sku || line.material_sku || line.sku || (line.line_type === "service" ? "FEE" : "\u2014");
                return (
                  <tr key={line.id || idx}>
                    <td className="py-2 px-3 text-[var(--ink)]">
                      {lineLabel}
                      <LineDescription text={line.long_description} line={line} />
                      {isEditing && (validationError || saveError) && (
                        <div role="alert" className="mt-1 text-sm text-[var(--status-red)]">
                          {validationError || saveError}
                        </div>
                      )}
                    </td>
                    <td className="py-2 px-3 text-[var(--ink-3)] font-mono text-xs">
                      {lineCode}
                    </td>
                    <td className="py-2 px-3 text-right text-[var(--ink)]">
                      {isEditing ? (
                        <input
                          type="number"
                          value={editQty}
                          aria-label="Quantity"
                          disabled={savingLineEdit}
                          onChange={(e) => { setEditQty(e.target.value); setSaveError(""); }}
                          min={shipped}
                          max="10000"
                          step="any"
                          className="w-20 bg-[var(--paper-sunk)] border border-[var(--orange)] rounded px-2 py-1 text-right text-[var(--ink)] text-sm"
                          autoFocus
                        />
                      ) : (
                        <span className="flex items-center justify-end gap-1">
                          {line.original_quantity && parseFloat(line.original_quantity) !== parseFloat(line.quantity) && (
                            <span className="text-[var(--ink-4)] line-through text-xs">{line.original_quantity}</span>
                          )}
                          {line.quantity}
                        </span>
                      )}
                    </td>
                    <td className="py-2 px-3 text-right text-[var(--ink-3)]">
                      {shipped > 0 ? shipped : "\u2014"}
                    </td>
                    <td className="py-2 px-3 text-right text-[var(--ink-2)]">
                      {isEditing ? (
                        <input
                          type="number"
                          value={editPrice}
                          aria-label="Unit price"
                          disabled={savingLineEdit}
                          onChange={(e) => { setEditPrice(e.target.value); setSaveError(""); }}
                          min="0"
                          max="100000"
                          step="any"
                          className="w-24 bg-[var(--paper-sunk)] border border-[var(--orange)] rounded px-2 py-1 text-right text-[var(--ink)] text-sm"
                        />
                      ) : (
                        `$${parseFloat(line.unit_price || 0).toFixed(2)}`
                      )}
                    </td>
                    <td className="py-2 px-3 text-right text-[var(--status-green)] font-medium">
                      ${savedLineGross(line).toFixed(2)}
                    </td>
                    {canEditLines() && (
                      <td className="py-2 px-3 text-center">
                        {isEditing ? (
                          <div className="flex gap-1 justify-center">
                            <button
                              onClick={() => handleSaveLineEdit(line.id)}
                              disabled={!canSave}
                              className="text-[var(--status-green)] hover:text-[var(--status-green)] disabled:opacity-50 text-xs"
                              title="Save"
                            >
                              {savingLineEdit ? "..." : "\u2713"}
                            </button>
                            <button
                              onClick={() => { setEditingLineId(null); setEditQty(""); setEditPrice(""); setEditReason(""); }}
                              className="text-[var(--ink-3)] hover:text-[var(--ink)] text-xs"
                              disabled={savingLineEdit}
                              title="Cancel"
                            >
                              \u2717
                            </button>
                          </div>
                        ) : (
                          <div className="flex gap-2 justify-center">
                            <button
                              onClick={() => {
                                setEditingLineId(line.id);
                                setSaveError("");
                                setEditQty(String(line.quantity));
                                setEditPrice(String(line.unit_price || 0));
                                setEditReason("");
                              }}
                              className="text-[var(--ink-4)] hover:text-[var(--orange)] text-xs"
                              disabled={savingLineEdit}
                              title="Edit line"
                            >
                              Edit
                            </button>
                            {order.lines.length > 1 && parseFloat(line.shipped_quantity || 0) === 0 && (
                              <button
                                onClick={() => handleRemoveLine(line)}
                                disabled={savingLineEdit || removingLineId === line.id}
                                className="text-[var(--ink-4)] hover:text-[var(--status-red)] disabled:opacity-50 text-xs"
                                title="Remove line"
                              >
                                {removingLineId === line.id ? "…" : "✕"}
                              </button>
                            )}
                          </div>
                        )}
                      </td>
                    )}
                  </tr>
                );
              })}
              {editingLineId && (
                <tr>
                  <td colSpan={canEditLines() ? 7 : 6} className="py-2 px-3">
                    <input
                      type="text"
                      value={editReason}
                      disabled={savingLineEdit}
                      onChange={(e) => { setEditReason(e.target.value); setSaveError(""); }}
                      placeholder="Reason for change (required)..."
                      className="w-full bg-[var(--paper-sunk)] border border-[var(--rule-hair)] rounded px-3 py-1.5 text-[var(--ink)] text-sm placeholder-[var(--ink-4)] focus:border-[var(--orange)]"
                    />
                  </td>
                </tr>
              )}
            </tbody>
            <tfoot>
              {/* Break out subtotal / tax / shipping so the Order Total
                  (grand_total) doesn't look like it disagrees with the line
                  sum. The label spans cols 1-5 and the amount sits in the
                  Total column (6); the trailing cell fills the Actions column
                  when the table is editable so nothing lands under it. */}
              {/* Discounts sit between the item amounts and the subtotal,
                  as on the quote and invoice PDFs. */}
              {savedSummaryRows(order.lines, order).map((row) => (
                <tr key={row.key} className={row.key === "items" ? "border-t border-[var(--rule-hair)]" : ""}>
                  <td colSpan={5} className="py-1 px-3 text-right text-[var(--ink-3)]">
                    {row.label}
                  </td>
                  <td className={`py-1 px-3 text-right ${row.discount ? "text-[var(--status-green)]" : "text-[var(--ink-2)]"}`}>
                    {row.discount ? negativeMoney(row.amount) : money(row.amount)}
                  </td>
                  {canEditLines() && <td />}
                </tr>
              ))}
              <tr className="border-t border-[var(--rule-hair)]">
                <td colSpan={5} className="py-2 px-3 text-right text-[var(--ink-3)]">
                  Subtotal
                </td>
                <td className="py-2 px-3 text-right text-[var(--ink-2)]">
                  ${parseFloat(order.total_price || 0).toFixed(2)}
                </td>
                {canEditLines() && <td />}
              </tr>
              {parseFloat(order.tax_amount || 0) > 0 && (
                <tr>
                  <td colSpan={5} className="py-1 px-3 text-right text-[var(--ink-3)]">
                    Tax
                  </td>
                  <td className="py-1 px-3 text-right text-[var(--ink-2)]">
                    ${parseFloat(order.tax_amount || 0).toFixed(2)}
                  </td>
                  {canEditLines() && <td />}
                </tr>
              )}
              {parseFloat(order.shipping_cost || 0) > 0 && (
                <tr>
                  <td colSpan={5} className="py-1 px-3 text-right text-[var(--ink-3)]">
                    Shipping
                  </td>
                  <td className="py-1 px-3 text-right text-[var(--ink-2)]">
                    ${parseFloat(order.shipping_cost || 0).toFixed(2)}
                  </td>
                  {canEditLines() && <td />}
                </tr>
              )}
              <tr className="border-t border-[var(--rule-hair)]">
                <td colSpan={5} className="py-3 px-3 text-right text-[var(--ink)] font-medium">
                  Order Total
                </td>
                <td className="py-3 px-3 text-right text-[var(--status-green)] font-bold">
                  ${parseFloat(
                    order.grand_total ??
                      (parseFloat(order.total_price || 0) +
                        parseFloat(order.tax_amount || 0) +
                        parseFloat(order.shipping_cost || 0))
                  ).toFixed(2)}
                </td>
                {canEditLines() && <td />}
              </tr>
            </tfoot>
          </table>
        </div>
  );
}
