import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { describe, it, expect, vi } from 'vitest'
import BuyListTab from '../BuyListTab'
import { MockLocaleProvider } from '../../../test/mockLocaleProvider'

const buyList = {
  summary: {
    components_short: 1,
    total_estimated_buy_value: '1250.50',
    open_sales_orders_included: 2,
    open_production_orders_included: 1,
  },
  items: [
    {
      product_id: 7,
      sku: 'MAT-1',
      name: 'Test material',
      unit: 'EA',
      gross_demand: '10',
      on_hand: '0',
      allocated: '0',
      available: '0',
      incoming_qty: '0',
      projected: '0',
      safety_stock: '0',
      net_shortage: '10',
      suggested_qty: '10',
      preferred_vendor_id: null,
      preferred_vendor_name: null,
      unit_cost: '12.5',
      estimated_buy_value: '125.00',
      earliest_need: '2026-03-01',
      incoming_details: [],
    },
  ],
}

vi.mock('../../../hooks/useApi', () => ({
  useApi: () => ({ get: vi.fn().mockResolvedValue(buyList) }),
}))

const renderWith = (currency) =>
  render(
    <MemoryRouter>
      <MockLocaleProvider currency={currency} locale="en-US">
        <BuyListTab />
      </MockLocaleProvider>
    </MemoryRouter>,
  )

describe('BuyListTab — company currency', () => {
  it('shows money in the company currency, not hardcoded USD', async () => {
    renderWith('EUR')
    expect(await screen.findByText('€1,250.50')).toBeInTheDocument()
    expect(screen.getByText('€125.00')).toBeInTheDocument()
    expect(screen.queryByText('$1,250.50')).not.toBeInTheDocument()
  })

  it('still shows $ for a USD company', async () => {
    renderWith('USD')
    expect(await screen.findByText('$1,250.50')).toBeInTheDocument()
  })
})

describe('BuyListTab — need-by date', () => {
  it('shows the calendar day the server sent', async () => {
    renderWith('USD')
    const expected = new Date(2026, 2, 1).toLocaleDateString(undefined, {
      month: 'short',
      day: 'numeric',
    })
    expect(await screen.findByText(expected)).toBeInTheDocument()
  })
})
