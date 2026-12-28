import { useState, useEffect } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import { useApi } from "../../hooks/useApi";
import { useToast } from "../../components/Toast";
import { useFormatCurrency } from "../../hooks/useFormatCurrency";
import { SimplePaginationControls } from "../../components/PaginationControls";
import StatCard from "../../components/StatCard";
import EmptyState from "../../components/EmptyState";
import { API_URL } from "../../config/api";
import RecordPaymentModal from "../../components/payments/RecordPaymentModal";
import DiscountSummaryRows from "../../components/discounts/DiscountSummaryRows";
import LineDescription from "../../components/discounts/LineDescription";
import { savedLineGross, savedSummaryRows } from "../../lib/discounts";

const STATUS_TABS = [
  { value: "", label: "All" },
  { value: "draft", label: "Draft" },
  { value: "sent", label: "Sent" },
  { value: "paid", label: "Paid" },
  { value: "overdue", label: "Overdue" },
];

const STATUS_STYLES = {
  draft: "bg-gray-500/20 text-gray-400",
  sent: "bg-blue-500/20 text-blue-400",
  paid: "bg-green-500/20 text-green-400",
  overdue: "bg-red-500/20 text-red-400",
  partially_paid: "bg-yellow-500/20 text-yellow-400",
  void: "bg-gray-500/20 text-gray-500",
};

const getInvoiceBalanceDue = (invoice) =>
  invoice?.balance_due ?? invoice?.amount_due ?? 0;

const PAGE_SIZE = 50;

function InvoiceSearch() {
  const [params, setParams] = useSearchParams();
  const query = params.get("search") || "";
  const [draft, setDraft] = useState(query);
  const [previousQuery, setPreviousQuery] = useState(query);
  const [submitted, setSubmitted] = useState(null);

  // Back/forward navigation and Clear filters also change the URL. When the
  // change is this box's own search arriving, keep the draft: the router
  // updates the URL at low priority, so newer keystrokes may already be in it.
  if (query !== previousQuery) {
    setPreviousQuery(query);
    setSubmitted(null);
    if (query !== submitted) setDraft(query);
  }

  useEffect(() => {
    if (draft === query) return;
    const timer = setTimeout(() => {
      const next = new URLSearchParams(params);
      if (draft) next.set("search", draft);
      else next.delete("search");
      next.delete("page");
      setSubmitted(draft);
      setParams(next, { replace: true });
    }, 300);
    return () => clearTimeout(timer);
  }, [draft, query, params, setParams]);

  return (
    <input
      type="search"
      aria-label="Search invoices"
      placeholder="Search by invoice #, customer, or order #..."
      value={draft}
      onChange={(event) => setDraft(event.target.value)}
      className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2 text-white placeholder-gray-500"
    />
  );
}

export default function AdminInvoices() {
  const api = useApi();
  const toast = useToast();
  const formatCurrency = useFormatCurrency();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const statusFilter = searchParams.get("status") || "";
  const searchQuery = searchParams.get("search") || "";
  const invoiceIdParam = searchParams.get("invoice") || "";

  const pageParam = Number(searchParams.get("page"));
  const page = Number.isInteger(pageParam) && pageParam > 0 && Number.isSafeInteger(pageParam * PAGE_SIZE)
    ? pageParam : 1;
  const [refresh, setRefresh] = useState(0);
  // A new key gives an empty search box, dropping text that has not run yet.
  const [searchReset, setSearchReset] = useState(0);
  const clearFilters = () => {
    setSearchReset((value) => value + 1);
    setSearchParams({});
  };
  const refreshInvoices = () => setRefresh((value) => value + 1);
  const [invoices, setInvoices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [summary, setSummary] = useState(null);

  // Detail modal state
  const [selectedInvoice, setSelectedInvoice] = useState(null);
  const invoiceDiscountRows = selectedInvoice
    ? savedSummaryRows(selectedInvoice.lines, selectedInvoice, "line_total")
    : [];
  const [detailLoading, setDetailLoading] = useState(false);

  // Payment modal state
  const [showPaymentModal, setShowPaymentModal] = useState(false);

  // Send invoice state
  const [sendingInvoice, setSendingInvoice] = useState(false);

  // The list endpoint returns an array without a total. Request one extra
  // invoice to tell whether another page exists.
  useEffect(() => {
    let cancelled = false;
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE + 1),
      offset: String((page - 1) * PAGE_SIZE),
    });
    if (statusFilter) params.set("status", statusFilter);
    if (searchQuery) params.set("search", searchQuery);

    async function load() {
      let changingPage = false;
      setLoading(true);
      setError(null);
      try {
        const data = await api.get(`/api/v1/invoices?${params}`);
        if (cancelled) return;
        const rows = data?.items ?? data ?? [];
        if (rows.length === 0 && page > 1) {
          // Sending or paying the last invoice on a page empties it. Go back
          // to the first page instead of saying that nothing matches.
          changingPage = true;
          setSearchParams((current) => {
            current.delete("page");
            return current;
          }, { replace: true });
          return;
        }
        setInvoices(rows);
      } catch (err) {
        if (!cancelled) setError(err.message || "Failed to load invoices");
      } finally {
        if (!cancelled && !changingPage) setLoading(false);
      }
    }

    void Promise.resolve().then(() => {
      if (!cancelled) load();
    });
    return () => { cancelled = true; };
  }, [api, page, statusFilter, searchQuery, refresh, setSearchParams]);

  const fetchSummary = async () => {
    try {
      const data = await api.get("/api/v1/invoices/summary");
      setSummary(data);
    } catch {
      // Summary fetch failure is non-critical
    }
  };

  useEffect(() => {
    void Promise.resolve().then(() => {
      fetchSummary();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleViewInvoice = async (invoice) => {
    setDetailLoading(true);
    try {
      const data = await api.get(`/api/v1/invoices/${invoice.id}`);
      setSelectedInvoice(data);
    } catch (err) {
      toast.error(err.message || "Failed to load invoice details");
    } finally {
      setDetailLoading(false);
    }
  };

  useEffect(() => {
    const invoiceId = Number(invoiceIdParam);
    if (!invoiceId || selectedInvoice?.id === invoiceId) return;
    let cancelled = false;

    api.get(`/api/v1/invoices/${invoiceId}`)
      .then((data) => {
        if (!cancelled) setSelectedInvoice(data);
      })
      .catch((err) => {
        if (!cancelled) {
          toast.error(err.message || "Failed to load invoice details");
        }
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [invoiceIdParam]);

  const handleSendInvoice = async () => {
    if (!selectedInvoice) return;
    setSendingInvoice(true);
    try {
      const updated = await api.post(`/api/v1/invoices/${selectedInvoice.id}/send`);
      toast.success("Invoice marked as sent");
      setSelectedInvoice(updated);
      refreshInvoices();
      fetchSummary();
    } catch (err) {
      toast.error(err.response?.data?.detail || err.message || "Failed to mark invoice sent");
    } finally {
      setSendingInvoice(false);
    }
  };

  const handleDownloadPDF = async (invoiceId, invoiceNumber) => {
    try {
      const response = await fetch(`${API_URL}/api/v1/invoices/${invoiceId}/pdf`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to download PDF");
      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${invoiceNumber}.pdf`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      toast.error(err.message || "Failed to download PDF");
    }
  };

  const goToPage = (number) => {
    const next = new URLSearchParams(searchParams);
    if (number > 1) next.set("page", String(number));
    else next.delete("page");
    setSearchParams(next);
  };

  const handleStatusFilterChange = (newStatus) => {
    const newParams = new URLSearchParams(searchParams);
    if (newStatus) {
      newParams.set("status", newStatus);
    } else {
      newParams.delete("status");
    }
    newParams.delete("page");
    setSearchParams(newParams);
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return "-";
    return new Date(dateStr).toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Invoices</h1>
          <p className="text-gray-400 mt-1">
            Manage invoices and track accounts receivable
          </p>
        </div>
        <button
          onClick={() => { refreshInvoices(); fetchSummary(); }}
          disabled={loading}
          className="px-4 py-2 bg-gray-700 text-white rounded-lg hover:bg-gray-600 disabled:opacity-50"
          title="Refresh invoices"
        >
          {loading ? "Loading..." : "\u21BB Refresh"}
        </button>
      </div>

      {/* Summary Stats */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <StatCard
          variant="simple"
          title="Total AR"
          value={formatCurrency(summary?.total_ar || 0)}
          color="primary"
        />
        <StatCard
          variant="simple"
          title="Overdue"
          value={summary?.overdue_count || 0}
          color={summary?.overdue_count > 0 ? "danger" : "success"}
        />
        <StatCard
          variant="simple"
          title="Open Invoices"
          value={summary?.open_count || 0}
          color="secondary"
        />
        <StatCard
          variant="simple"
          title="Paid (30 Days)"
          value={formatCurrency(summary?.paid_last_30_days || 0)}
          color="success"
        />
      </div>

      {/* Status Filter Tabs */}
      <div className="flex flex-col sm:flex-row gap-4 bg-gray-900 border border-gray-800 rounded-xl p-4">
        <div className="flex gap-1 flex-wrap">
          {STATUS_TABS.map((tab) => (
            <button
              key={tab.value}
              onClick={() => handleStatusFilterChange(tab.value)}
              className={`px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                statusFilter === tab.value
                  ? "bg-blue-600 text-white"
                  : "bg-gray-800 text-gray-400 hover:bg-gray-700 hover:text-white"
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>
        <div className="flex-1">
          <InvoiceSearch key={searchReset} />
        </div>
      </div>

      {/* Error */}
      {error && (
        <div role="alert" className="bg-red-500/10 border border-red-500/30 rounded-xl p-4 text-red-400">
          {error}
          <button
            onClick={refreshInvoices}
            className="ml-4 text-red-300 hover:text-white"
          >
            Retry
          </button>
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="flex items-center justify-center h-32">
          <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
        </div>
      )}

      {/* Invoices Table */}
      {!loading && !error && (
        <div className="bg-gray-900 border border-gray-800 rounded-xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px]">
              <thead className="bg-gray-800/50">
                <tr>
                  <th className="text-left py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Invoice #
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Order #
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Customer
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Terms
                  </th>
                  <th className="text-left py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Due Date
                  </th>
                  <th className="text-right py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Total
                  </th>
                  <th className="text-right py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Paid
                  </th>
                  <th className="text-right py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Balance
                  </th>
                  <th className="text-center py-3 px-4 text-xs font-medium text-gray-400 uppercase">
                    Status
                  </th>
                </tr>
              </thead>
              <tbody>
                {invoices.slice(0, PAGE_SIZE).map((invoice) => (
                  <tr
                    key={invoice.id}
                    onClick={() => handleViewInvoice(invoice)}
                    className="border-b border-gray-800 hover:bg-gray-800/50 cursor-pointer"
                  >
                    <td className="py-3 px-4 text-white font-mono text-sm">
                      {invoice.invoice_number || "-"}
                    </td>
                    <td className="py-3 px-4 font-mono text-sm">
                      {invoice.sales_order_id ? (
                        <button
                          onClick={(e) => { e.stopPropagation(); navigate(`/admin/orders/${invoice.sales_order_id}`); }}
                          className="text-blue-400 hover:text-blue-300"
                        >
                          {invoice.order_number || invoice.sales_order_id}
                        </button>
                      ) : (
                        <span className="text-gray-300">{invoice.order_number || "-"}</span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-gray-300">
                      {invoice.customer_name || "-"}
                    </td>
                    <td className="py-3 px-4 text-gray-400 text-sm">
                      {invoice.payment_terms || "-"}
                    </td>
                    <td className="py-3 px-4 text-gray-300 text-sm">
                      {formatDate(invoice.due_date)}
                    </td>
                    <td className="py-3 px-4 text-right text-white">
                      {formatCurrency(invoice.total || 0)}
                    </td>
                    <td className="py-3 px-4 text-right text-emerald-400">
                      {formatCurrency(invoice.amount_paid || 0)}
                    </td>
                    <td className="py-3 px-4 text-right text-white font-medium">
                      {formatCurrency(getInvoiceBalanceDue(invoice))}
                    </td>
                    <td className="py-3 px-4 text-center">
                      <span
                        className={`px-2 py-1 rounded-full text-xs ${
                          STATUS_STYLES[invoice.status] || STATUS_STYLES.draft
                        }`}
                      >
                        {invoice.status?.charAt(0).toUpperCase() +
                          invoice.status?.slice(1).replace(/_/g, " ")}
                      </span>
                    </td>
                  </tr>
                ))}
                {invoices.length === 0 && (
                  <tr>
                    <td colSpan={9} className="py-4">
                      {!searchQuery && !statusFilter && page === 1 ? (
                        <EmptyState
                          icon="orders"
                          title="No invoices yet"
                          description="Invoices are created from confirmed sales orders."
                          actionLabel="Go to Orders"
                          actionTo="/admin/orders"
                        />
                      ) : (
                        <EmptyState
                          icon="filter"
                          title="No invoices match your filters"
                          onClearFilters={clearFilters}
                        />
                      )}
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          {(page > 1 || invoices.length > PAGE_SIZE) && (
            <SimplePaginationControls
              className="p-4"
              pagination={{
                currentPage: page,
                hasPrev: page > 1,
                hasNext: invoices.length > PAGE_SIZE,
                prevPage: () => goToPage(page - 1),
                nextPage: () => goToPage(page + 1),
              }}
            />
          )}
        </div>
      )}

      {/* Invoice Detail Modal */}
      {(selectedInvoice || detailLoading) && (
        <div className="fixed inset-0 z-50 overflow-y-auto">
          <div className="flex items-center justify-center min-h-screen px-4 pt-4 pb-20">
            <div
              className="fixed inset-0 bg-black/70"
              onClick={() => {
                setSelectedInvoice(null);
                setShowPaymentModal(false);
              }}
            />
            <div className="relative bg-gray-900 border border-gray-700 rounded-xl shadow-xl max-w-3xl w-full mx-auto p-6 max-h-[90vh] overflow-y-auto">
              {detailLoading ? (
                <div className="flex items-center justify-center h-32">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
                </div>
              ) : selectedInvoice ? (
                <>
                  {/* Modal Header */}
                  <div className="flex justify-between items-start mb-6">
                    <div>
                      <h3 className="text-lg font-semibold text-white">
                        {selectedInvoice.invoice_number}
                      </h3>
                      <div className="flex items-center gap-3 mt-1">
                        <span
                          className={`px-2 py-1 rounded-full text-xs ${
                            STATUS_STYLES[selectedInvoice.status] || STATUS_STYLES.draft
                          }`}
                        >
                          {selectedInvoice.status?.charAt(0).toUpperCase() +
                            selectedInvoice.status?.slice(1).replace(/_/g, " ")}
                        </span>
                        {selectedInvoice.payment_terms && (
                          <span className="text-sm text-gray-400">
                            Terms: {selectedInvoice.payment_terms}
                          </span>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={() => {
                        setSelectedInvoice(null);
                        setShowPaymentModal(false);
                      }}
                      className="text-gray-400 hover:text-white p-1"
                    >
                      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                      </svg>
                    </button>
                  </div>

                  {/* Invoice Dates */}
                  <div className="grid grid-cols-3 gap-4 mb-6 text-sm">
                    <div>
                      <span className="text-gray-400">Invoice Date</span>
                      <p className="text-white">{formatDate(selectedInvoice.invoice_date)}</p>
                    </div>
                    <div>
                      <span className="text-gray-400">Due Date</span>
                      <p className="text-white">{formatDate(selectedInvoice.due_date)}</p>
                    </div>
                    <div>
                      <span className="text-gray-400">Order #</span>
                      {selectedInvoice.sales_order_id ? (
                        <button
                          onClick={() => navigate(`/admin/orders/${selectedInvoice.sales_order_id}`)}
                          className="block text-blue-400 hover:text-blue-300 font-mono"
                        >
                          {selectedInvoice.order_number || selectedInvoice.sales_order_id}
                        </button>
                      ) : (
                        <p className="text-white">{selectedInvoice.order_number || "-"}</p>
                      )}
                    </div>
                  </div>

                  {/* Customer Info */}
                  {(selectedInvoice.customer_name || selectedInvoice.billing_address) && (
                    <div className="bg-gray-800 rounded-lg p-4 mb-6">
                      <h4 className="text-sm font-medium text-gray-300 mb-2">Customer</h4>
                      <div className="grid grid-cols-2 gap-4 text-sm">
                        <div>
                          <p className="text-white">{selectedInvoice.customer_name || "-"}</p>
                          {selectedInvoice.customer_company && (
                            <p className="text-gray-400">{selectedInvoice.customer_company}</p>
                          )}
                        </div>
                        {selectedInvoice.billing_address && (
                          <div>
                            <p className="text-gray-400 whitespace-pre-line">
                              {selectedInvoice.billing_address}
                            </p>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* Line Items */}
                  {selectedInvoice.lines && selectedInvoice.lines.length > 0 && (
                    <div className="mb-6">
                      <h4 className="text-sm font-medium text-gray-300 mb-2">Line Items</h4>
                      <div className="overflow-x-auto">
                        <table className="w-full text-sm">
                          <thead className="bg-gray-800/50">
                            <tr>
                              <th className="text-left py-2 px-3 text-xs font-medium text-gray-400 uppercase">
                                SKU
                              </th>
                              <th className="text-left py-2 px-3 text-xs font-medium text-gray-400 uppercase">
                                Description
                              </th>
                              <th className="text-right py-2 px-3 text-xs font-medium text-gray-400 uppercase">
                                Qty
                              </th>
                              <th className="text-right py-2 px-3 text-xs font-medium text-gray-400 uppercase">
                                Unit Price
                              </th>
                              <th className="text-right py-2 px-3 text-xs font-medium text-gray-400 uppercase">
                                Total
                              </th>
                            </tr>
                          </thead>
                          <tbody>
                            {selectedInvoice.lines.map((line, idx) => (
                              <tr key={line.id || idx} className="border-b border-gray-800">
                                <td className="py-2 px-3 text-gray-300 font-mono">
                                  {line.sku || "-"}
                                </td>
                                <td className="py-2 px-3 text-white">
                                  {line.description || line.product_name || "-"}
                                  <LineDescription text={line.long_description} line={line} />
                                </td>
                                <td className="py-2 px-3 text-right text-gray-300">
                                  {line.quantity}
                                </td>
                                <td className="py-2 px-3 text-right text-gray-300">
                                  {formatCurrency(line.unit_price || 0)}
                                </td>
                                <td className="py-2 px-3 text-right text-white">
                                  {formatCurrency(
                                    line.total || savedLineGross(line, "line_total") || 0
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                  {/* Totals */}
                  <div className="bg-gray-800 rounded-lg p-4 mb-6">
                    <div className="space-y-2 text-sm">
                      {/* Invoices from discounted quotes/orders list the
                          discounts above a discounted Subtotal, like the PDF. */}
                      <DiscountSummaryRows
                        rows={invoiceDiscountRows}
                        className="flex justify-between"
                        format={formatCurrency}
                      />
                      <div className="flex justify-between">
                        <span className="text-gray-400">Subtotal</span>
                        <span className="text-white">
                          {formatCurrency(
                            invoiceDiscountRows.length
                              ? parseFloat(selectedInvoice.subtotal || 0) -
                                  parseFloat(selectedInvoice.discount_amount || 0)
                              : selectedInvoice.subtotal || 0
                          )}
                        </span>
                      </div>
                      {!invoiceDiscountRows.length && parseFloat(selectedInvoice.discount_amount || 0) > 0 && (
                        <div className="flex justify-between">
                          <span className="text-gray-400">Discount</span>
                          <span className="text-red-400">
                            -{formatCurrency(selectedInvoice.discount_amount)}
                          </span>
                        </div>
                      )}
                      {parseFloat(selectedInvoice.tax_amount || 0) > 0 && (
                        <div className="flex justify-between">
                          <span className="text-gray-400">Tax</span>
                          <span className="text-white">
                            {formatCurrency(selectedInvoice.tax_amount)}
                          </span>
                        </div>
                      )}
                      {parseFloat(selectedInvoice.shipping_amount || 0) > 0 && (
                        <div className="flex justify-between">
                          <span className="text-gray-400">Shipping</span>
                          <span className="text-white">
                            {formatCurrency(selectedInvoice.shipping_amount)}
                          </span>
                        </div>
                      )}
                      <div className="flex justify-between border-t border-gray-700 pt-2 font-medium">
                        <span className="text-white">Total</span>
                        <span className="text-white">
                          {formatCurrency(selectedInvoice.total || 0)}
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-gray-400">Amount Paid</span>
                        <span className="text-emerald-400">
                          {formatCurrency(selectedInvoice.amount_paid || 0)}
                        </span>
                      </div>
                      <div className="flex justify-between border-t border-gray-700 pt-2 font-semibold">
                        <span className="text-white">Balance Due</span>
                        <span className={parseFloat(getInvoiceBalanceDue(selectedInvoice)) > 0 ? "text-red-400" : "text-green-400"}>
                          {formatCurrency(getInvoiceBalanceDue(selectedInvoice))}
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Customer-facing notes carried from the quote/order */}
                  {selectedInvoice.notes && (
                    <div className="bg-gray-800 rounded-lg p-4 mb-6">
                      <h4 className="text-sm font-medium text-gray-400 mb-2">Notes (printed on the invoice)</h4>
                      <p className="text-sm text-white whitespace-pre-line">{selectedInvoice.notes}</p>
                    </div>
                  )}

                  {/* Action Buttons */}
                  <div className="flex flex-wrap gap-3 pt-4 border-t border-gray-800">
                    {selectedInvoice.sales_order_id && (
                      <button
                        onClick={() => navigate(`/admin/orders/${selectedInvoice.sales_order_id}`)}
                        className="px-4 py-2 bg-gray-700 text-white rounded-lg hover:bg-gray-600 flex items-center gap-2"
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 6H6a2 2 0 00-2 2v10a2 2 0 002 2h10a2 2 0 002-2v-4M14 4h6m0 0v6m0-6L10 14" />
                        </svg>
                        View Order
                      </button>
                    )}
                    {selectedInvoice.status === "draft" && (
                      <button
                        onClick={handleSendInvoice}
                        disabled={sendingInvoice}
                        title="Marks this invoice as sent in FilaOps. This does not email the customer."
                        className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2"
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 19l9 2-9-18-9 18 9-2zm0 0v-8" />
                        </svg>
                        {sendingInvoice ? "Marking..." : "Mark Sent"}
                      </button>
                    )}
                    {selectedInvoice.status !== "paid" && selectedInvoice.status !== "cancelled" && (
                      <button
                        onClick={() => setShowPaymentModal(true)}
                        className="px-4 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 flex items-center gap-2"
                      >
                        <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8c-1.657 0-3 .895-3 2s1.343 2 3 2 3 .895 3 2-1.343 2-3 2m0-8c1.11 0 2.08.402 2.599 1M12 8V7m0 1v8m0 0v1m0-1c-1.11 0-2.08-.402-2.599-1M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        Record Payment
                      </button>
                    )}
                    <button
                      onClick={() => handleDownloadPDF(selectedInvoice.id, selectedInvoice.invoice_number)}
                      className="px-4 py-2 bg-gray-700 text-white rounded-lg hover:bg-gray-600 flex items-center gap-2"
                    >
                      <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                      </svg>
                      Download PDF
                    </button>
                  </div>

                </>
              ) : null}
            </div>
          </div>
        </div>
      )}

      {/* Record Payment Modal — shared component, same path as OrderDetail/AdminPayments */}
      {showPaymentModal && selectedInvoice && (
        <RecordPaymentModal
          orderId={selectedInvoice.sales_order_id}
          invoiceId={selectedInvoice.id}
          invoiceBalanceDue={getInvoiceBalanceDue(selectedInvoice)}
          onClose={() => setShowPaymentModal(false)}
          onSuccess={async () => {
            setShowPaymentModal(false);
            toast.success("Payment recorded");
            // Refresh invoice details and list
            try {
              const updated = await api.get(`/api/v1/invoices/${selectedInvoice.id}`);
              setSelectedInvoice(updated);
            } catch {
              setSelectedInvoice(null);
            setShowPaymentModal(false);
            }
            refreshInvoices();
            fetchSummary();
          }}
        />
      )}
    </div>
  );
}
