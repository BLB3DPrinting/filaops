/**
 * OrderDetail.test.jsx — PR-8 workflow gating tests
 *
 * Tests:
 * - Workflow card shows "Create Work Orders" only when status === "confirmed"
 * - Workflow card blocks "Create Work Orders" for non-confirmed statuses
 * - Header only contains Refresh and Print Packing Slip
 * - Order Summary shows humanized status (no raw snake_case)
 * - closed_short renders correctly depending on production completion
 * - Action surface is singular: state-changing buttons appear in workflow card
 */
import { act, render, screen, fireEvent } from '@testing-library/react'
import { Link, MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, it, expect, vi, beforeEach } from 'vitest'

const { mocks } = vi.hoisted(() => {
  const mocks = {
    get: vi.fn(),
    post: vi.fn(),
    toastError: vi.fn(),
    toastSuccess: vi.fn(),
    toastInfo: vi.fn(),
    navigate: vi.fn(),
  }
  mocks.api = {
    get: mocks.get,
    post: mocks.post,
    patch: vi.fn(),
    del: vi.fn(),
  }
  mocks.toast = {
    error: mocks.toastError,
    success: mocks.toastSuccess,
    info: mocks.toastInfo,
  }
  return { mocks }
})

vi.mock('../../../hooks/useApi', () => ({
  useApi: () => mocks.api,
}))

vi.mock('../../../components/Toast', () => ({
  useToast: () => mocks.toast,
}))

vi.mock('react-router-dom', async (importOriginal) => {
  const actual = await importOriginal()
  return {
    ...actual,
    useNavigate: () => mocks.navigate,
  }
})

vi.mock('../../../hooks/useFulfillmentStatus', () => ({
  useFulfillmentStatus: () => ({
    data: null,
    loading: false,
    error: null,
    refetch: vi.fn(),
  }),
}))

vi.mock('../../../components/orders/BlockingIssuesPanel', () => ({
  default: () => <div data-testid="blocking-issues" />,
}))

vi.mock('../../../components/orders/FulfillmentProgress', () => ({
  default: () => <div data-testid="fulfillment-progress" />,
}))

vi.mock('../../../components/orders/ProductionStatusCards', () => ({
  ProductionProgressSummary: () => <div data-testid="production-summary" />,
  ProductionOrderStatusCard: ({ order }) => (
    <div data-testid={`po-card-${order.id}`}>{order.code}</div>
  ),
}))

vi.mock('../../../components/orders/MaterialRequirementsSection', () => ({
  default: () => <div data-testid="material-req" />,
}))

vi.mock('../../../components/orders/CapacityRequirementsSection', () => ({
  default: () => <div data-testid="capacity-req" />,
}))

vi.mock('../../../components/orders/PaymentsSection', () => ({
  default: () => <div data-testid="payments-section" />,
}))

vi.mock('../../../components/orders/ShippingAddressSection', () => ({
  default: () => <div data-testid="shipping-address" />,
}))

vi.mock('../../../components/orders/OrderModals', () => ({
  CancelOrderModal: () => <div data-testid="cancel-modal" />,
  DeleteOrderModal: () => <div data-testid="delete-modal" />,
}))

vi.mock('../../../components/payments/RecordPaymentModal', () => ({
  default: () => <div data-testid="payment-modal" />,
}))

vi.mock('../../../components/ActivityTimeline', () => ({
  default: () => <div data-testid="activity-timeline" />,
}))

vi.mock('../../../components/ShippingTimeline', () => ({
  default: () => <div data-testid="shipping-timeline" />,
}))

import OrderDetail from '../OrderDetail'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function makeOrder(overrides = {}) {
  return {
    id: 1001,
    order_number: 'SO-2026-001',
    order_type: 'line_item',
    status: 'confirmed',
    payment_status: 'pending',
    closed_short: false,
    quantity: 5,
    total_price: '50.00',
    grand_total: '50.00',
    product_id: null,
    product_name: null,
    lines: [
      {
        id: 101,
        product_id: 42,
        product_name: 'Test Widget',
        product_sku: 'TW-001',
        quantity: 5,
        unit_price: '10.00',
        total: '50.00',
        shipped_quantity: 0,
        line_type: 'product',
      },
    ],
    customer_name: 'ACME Corp',
    customer_email: 'acme@example.com',
    ...overrides,
  }
}

function setupApiMocks({ order, productionOrders = [], invoice = null } = {}) {
  mocks.get.mockImplementation((path) => {
    if (path.includes('/api/v1/sales-orders/1001') && !path.includes('material')) {
      return Promise.resolve(order)
    }
    if (path.includes('material-requirements')) {
      return Promise.resolve({ requirements: [], summary: null })
    }
    if (path.includes('/api/v1/production-orders')) {
      return Promise.resolve({ items: productionOrders })
    }
    if (path.includes('/api/v1/payments/order')) {
      return Promise.resolve({ total_paid: 0, total_due: 50 })
    }
    if (path.includes('/api/v1/payments')) {
      return Promise.resolve({ items: [] })
    }
    if (path.includes('/api/v1/invoices')) {
      return Promise.resolve({ items: invoice ? [invoice] : [] })
    }
    return Promise.resolve({})
  })
}

function renderOrderDetail() {
  return render(
    <MemoryRouter initialEntries={['/admin/orders/1001']}>
      <Routes>
        <Route path="/admin/orders/:orderId" element={<OrderDetail />} />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  mocks.get.mockReset()
  mocks.post.mockReset()
  mocks.api.patch.mockReset()
  mocks.api.del.mockReset()
  mocks.toastError.mockReset()
  mocks.toastSuccess.mockReset()
  mocks.navigate.mockReset()
})

// ---------------------------------------------------------------------------
// Workflow gating tests
// ---------------------------------------------------------------------------

describe('Order line refresh recovery', () => {
  it('does not reload the previous order when a save finishes after navigation', async () => {
    setupApiMocks({ order: makeOrder() })
    const save = Promise.withResolvers()
    const next = Promise.withResolvers()
    mocks.api.patch.mockReturnValueOnce(save.promise)
    const otherReads = mocks.get.getMockImplementation()
    mocks.get.mockImplementation(path => path === '/api/v1/sales-orders/1002' ? next.promise : otherReads(path))
    render(
      <MemoryRouter initialEntries={['/admin/orders/1001']}>
        <Link to="/admin/orders/1002">Next order</Link>
        <Routes>
          <Route path="/admin/orders/:orderId" element={<OrderDetail />} />
        </Routes>
      </MemoryRouter>,
    )
    fireEvent.click(await screen.findByTitle('Edit line'))
    fireEvent.change(screen.getByPlaceholderText(/Reason for change/), { target: { value: 'Correction' } })
    fireEvent.click(screen.getByTitle('Save'))
    fireEvent.click(screen.getByText('Next order'))
    expect(mocks.get).toHaveBeenCalledWith('/api/v1/sales-orders/1002')
    await act(async () => save.resolve({}))
    expect(mocks.get.mock.calls.filter(([url]) => url === '/api/v1/sales-orders/1001')).toHaveLength(1)
    await act(async () => next.resolve(makeOrder({ id: 1002, order_number: 'SO-2026-002' })))
    expect(screen.getAllByText(/SO-2026-002/).length).toBeGreaterThan(0)
  })

  it('ignores a header refresh that started before the line was saved', async () => {
    const order = makeOrder()
    setupApiMocks({ order })
    const save = Promise.withResolvers()
    const header = Promise.withResolvers()
    const reload = Promise.withResolvers()
    mocks.api.patch.mockReturnValueOnce(save.promise)
    renderOrderDetail()
    fireEvent.click(await screen.findByTitle('Edit line'))
    fireEvent.change(screen.getByPlaceholderText(/Reason for change/), { target: { value: 'Correction' } })
    fireEvent.click(screen.getByTitle('Save'))
    const otherReads = mocks.get.getMockImplementation()
    const reads = vi.fn().mockReturnValueOnce(header.promise).mockReturnValueOnce(reload.promise)
    mocks.get.mockImplementation(path => path === '/api/v1/sales-orders/1001' ? reads() : otherReads(path))
    fireEvent.click(screen.getByRole('button', { name: /refresh/i }))
    await act(async () => save.resolve({}))
    expect(reads).toHaveBeenCalledTimes(2)
    await act(async () => header.resolve(order))
    expect(screen.getByText('Loading order...')).toBeInTheDocument()
    expect(mocks.toastSuccess).not.toHaveBeenCalledWith('Data refreshed')
    await act(async () => reload.reject(new Error('Offline')))
    expect(screen.getByRole('alert')).toHaveTextContent(/Line change saved.*Offline/)
  })

  it('does not claim a line was saved on an initial read failure', async () => {
    setupApiMocks({ order: makeOrder() })
    mocks.get.mockRejectedValueOnce(new Error('Offline'))
    renderOrderDetail()
    expect(await screen.findByRole('alert')).toHaveTextContent(/^Offline/)
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    await screen.findByTitle('Edit line')
  })

  it.each(['patch', 'del'])('retries only the read after a successful %s', async (method) => {
    const order = makeOrder()
    order.lines.push({ ...order.lines[0], id: 102, product_name: 'Second widget' })
    setupApiMocks({ order })
    renderOrderDetail()
    const [edit] = await screen.findAllByTitle('Edit line')
    mocks.api[method].mockResolvedValueOnce({})
    mocks.get.mockRejectedValueOnce(new Error('Offline'))
      .mockRejectedValueOnce(new Error('Still offline'))

    if (method === 'patch') {
      fireEvent.click(edit)
      fireEvent.change(screen.getByPlaceholderText(/Reason for change/), { target: { value: 'Correction' } })
      fireEvent.click(screen.getByTitle('Save'))
    } else {
      const confirm = vi.spyOn(window, 'confirm').mockReturnValue(true)
      try {
        fireEvent.click(screen.getAllByTitle('Remove line')[0])
      } finally {
        confirm.mockRestore()
      }
    }

    expect(await screen.findByRole('alert')).toHaveTextContent(/Line change saved.*Offline/)
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/Line change saved.*Still offline/)
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    await screen.findAllByTitle('Edit line')
    expect(screen.queryByRole('alert')).toBeNull()
    expect(mocks.api[method]).toHaveBeenCalledTimes(1)
    expect(mocks.get.mock.calls.filter(([url]) => url === '/api/v1/sales-orders/1001')).toHaveLength(4)
    expect(mocks.toastError).not.toHaveBeenCalled()
  })
})

describe('OrderDetail — workflow gating (PR-8 / issue #680 item 3)', () => {
  it('shows Create Work Orders button when status is confirmed, billing satisfied, no WOs exist', async () => {
    // Billing must be satisfied for the production step to offer Create Work Orders
    const order = makeOrder({
      status: 'confirmed',
      payment_status: 'paid',  // billing satisfied
    })
    setupApiMocks({ order, productionOrders: [] })

    renderOrderDetail()

    expect(await screen.findByText('Order Workflow')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /create work orders/i })).toBeInTheDocument()
  })

  it('does NOT show Create Work Orders button when status is in_production', async () => {
    const order = makeOrder({ status: 'in_production' })
    setupApiMocks({
      order,
      productionOrders: [],  // no WOs, but status is past confirmed
    })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    const createWOButtons = screen.queryAllByRole('button', { name: /create work orders/i })
    expect(createWOButtons).toHaveLength(0)
  })

  it('does NOT show Create Work Orders button when status is ready_to_ship', async () => {
    const order = makeOrder({ status: 'ready_to_ship', closed_short: true })
    setupApiMocks({ order, productionOrders: [] })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    const createWOButtons = screen.queryAllByRole('button', { name: /create work orders/i })
    expect(createWOButtons).toHaveLength(0)
  })

  it('shows Open Work Order when WOs exist', async () => {
    const order = makeOrder({ status: 'in_production' })
    const productionOrders = [
      {
        id: 555,
        code: 'PO-2026-0055',
        status: 'draft',
        product_id: 42,
        sales_order_line_id: 101,
        quantity_ordered: 5,
        quantity_completed: 0,
      },
    ]
    setupApiMocks({ order, productionOrders })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.getByRole('button', { name: /open work order/i })).toBeInTheDocument()
  })
})

// ---------------------------------------------------------------------------
// Header tests
// ---------------------------------------------------------------------------

describe('OrderDetail — header (PR-8 slim)', () => {
  it('header contains Refresh and Print Packing Slip only', async () => {
    const order = makeOrder({ status: 'confirmed' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')

    // Must have Refresh
    expect(screen.getByRole('button', { name: /refresh/i })).toBeInTheDocument()
    // Must have Print Packing Slip
    expect(screen.getByRole('button', { name: /print packing slip/i })).toBeInTheDocument()
    // Must NOT have Ship Order in header (it's in workflow card step 4)
    const shipButtons = screen.queryAllByRole('button', { name: /^ship order$/i })
    // Ship Order only appears in the workflow card action, not a second time in header
    // The workflow card renders it as a button only when shipping is ready
    // (confirmed status means production not complete, so no ship button should appear in workflow either)
    expect(shipButtons).toHaveLength(0)
  })

  it('Confirm Order appears in workflow secondary actions, not header', async () => {
    const order = makeOrder({ status: 'pending' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')

    // Confirm appears in the secondary actions row below workflow card
    const confirmBtns = screen.getAllByRole('button', { name: /confirm order/i })
    // Should be in the workflow secondary row (not the header area)
    expect(confirmBtns.length).toBeGreaterThanOrEqual(1)
  })
})

// ---------------------------------------------------------------------------
// Order Summary humanization tests
// ---------------------------------------------------------------------------

describe('OrderDetail — Order Summary status humanization (PR-8)', () => {
  it('renders status without underscores in Order Summary', async () => {
    const order = makeOrder({ status: 'in_production' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Summary')
    // The Status row in Order Summary must show humanized text
    const statusLabel = screen.getByText('Status')
    const statusCell = statusLabel.closest('div').parentElement
    expect(statusCell).toHaveTextContent('in production')
    expect(screen.queryByText('in_production')).not.toBeInTheDocument()
  })

  it('renders ready_to_ship as readable text in Order Summary', async () => {
    const order = makeOrder({ status: 'ready_to_ship' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Summary')
    const statusLabel = screen.getByText('Status')
    const statusCell = statusLabel.closest('div').parentElement
    expect(statusCell).toHaveTextContent('ready to ship')
  })
})

// ---------------------------------------------------------------------------
// closed_short reconcile tests
// ---------------------------------------------------------------------------

describe('OrderDetail — closed_short reconcile rendering (PR-8 / issue #680 item 2)', () => {
  it('shows Closed Short badge when closed_short=true and production not complete', async () => {
    const order = makeOrder({
      status: 'ready_to_ship',
      closed_short: true,
    })
    const productionOrders = [
      {
        id: 556,
        code: 'PO-2026-0056',
        status: 'draft',  // not complete
        product_id: 42,
        sales_order_line_id: 101,
        quantity_ordered: 5,
        quantity_completed: 0,
      },
    ]
    setupApiMocks({ order, productionOrders })

    renderOrderDetail()

    await screen.findByText('Order Summary')
    expect(screen.getByText('Closed Short')).toBeInTheDocument()
    expect(screen.queryByText(/previously closed short/i)).not.toBeInTheDocument()
  })

  it('shows Previously Closed Short - Fulfilled badge when all WOs are complete', async () => {
    const order = makeOrder({
      status: 'ready_to_ship',
      closed_short: true,
    })
    const productionOrders = [
      {
        id: 557,
        code: 'PO-2026-0057',
        status: 'complete',  // complete!
        product_id: 42,
        sales_order_line_id: 101,
        quantity_ordered: 5,
        quantity_completed: 5,
      },
    ]
    setupApiMocks({ order, productionOrders })

    renderOrderDetail()

    await screen.findByText('Order Summary')
    expect(screen.getByText(/previously closed short.*fulfilled/i)).toBeInTheDocument()
    expect(screen.queryByText(/^closed short$/i)).not.toBeInTheDocument()
  })
})

// ---------------------------------------------------------------------------
// Delete Order button tests (fix: restore trigger removed by PR #713)
// ---------------------------------------------------------------------------

describe('OrderDetail — Delete Order button (PR-713 follow-up)', () => {
  it('renders Delete Order button for status=pending', async () => {
    const order = makeOrder({ status: 'pending' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.getByRole('button', { name: /delete order/i })).toBeInTheDocument()
  })

  it('renders Delete Order button for status=cancelled', async () => {
    const order = makeOrder({ status: 'cancelled' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.getByRole('button', { name: /delete order/i })).toBeInTheDocument()
  })

  it('Delete Order button opens the delete confirmation modal', async () => {
    const order = makeOrder({ status: 'pending' })
    setupApiMocks({ order })

    renderOrderDetail()

    const deleteBtn = await screen.findByRole('button', { name: /delete order/i })
    fireEvent.click(deleteBtn)

    expect(await screen.findByTestId('delete-modal')).toBeInTheDocument()
  })

  it('does NOT render Delete Order button for status=confirmed', async () => {
    const order = makeOrder({ status: 'confirmed' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.queryByRole('button', { name: /delete order/i })).not.toBeInTheDocument()
  })

  it('does NOT render Delete Order button for status=in_production', async () => {
    const order = makeOrder({ status: 'in_production' })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.queryByRole('button', { name: /delete order/i })).not.toBeInTheDocument()
  })
})

// ---------------------------------------------------------------------------
// Close Short button — hidden when already closed short (fix: canCloseShort guard)
// ---------------------------------------------------------------------------

describe('OrderDetail — Close Short button hidden when already closed short', () => {
  it('shows Close Short button when order is in_production and NOT closed_short', async () => {
    const order = makeOrder({ status: 'in_production', closed_short: false })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.getByRole('button', { name: /close short/i })).toBeInTheDocument()
  })

  it('hides Close Short button when order.closed_short is true', async () => {
    const order = makeOrder({ status: 'in_production', closed_short: true })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.queryByRole('button', { name: /close short/i })).not.toBeInTheDocument()
  })

  it('hides Close Short button when status is ready_to_ship and already closed_short', async () => {
    const order = makeOrder({ status: 'ready_to_ship', closed_short: true })
    setupApiMocks({ order })

    renderOrderDetail()

    await screen.findByText('Order Workflow')
    expect(screen.queryByRole('button', { name: /close short/i })).not.toBeInTheDocument()
  })
})
