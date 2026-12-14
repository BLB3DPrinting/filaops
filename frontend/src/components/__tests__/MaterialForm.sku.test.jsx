import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import MaterialForm from '../MaterialForm'
import { defaultMaterialSku } from '../materialSku'

const types = { materials: [{ code: 'RES_STD', name: 'Resin Std', process_type: 'RESIN', base_material: 'RESIN' }] }
const colors = { colors: [{ code: 'GRY', name: 'Gray' }] }

let posted
beforeEach(() => {
  posted = null
  global.fetch = vi.fn(async (url, init) => {
    if (init?.method === 'POST') {
      posted = JSON.parse(init.body)
      return { ok: true, json: async () => ({ id: 1, sku: posted.sku || 'default' }) }
    }
    if (url.includes('/colors')) return { ok: true, json: async () => colors }
    return { ok: true, json: async () => types }
  })
})

const fill = async () => {
  render(<MaterialForm isOpen onClose={() => {}} onSuccess={() => {}} />)
  await screen.findByRole('option', { name: /Resin Std/ })
  fireEvent.change(screen.getByLabelText(/Material Type/), { target: { value: 'RES_STD' } })
  await screen.findByRole('option', { name: /Gray/ })
  fireEvent.change(screen.getByLabelText(/^Color/), { target: { value: 'GRY' } })
}

describe('MaterialForm SKU', () => {
  it('shows the default SKU with the process and sends no SKU when left blank', async () => {
    await fill()
    expect(screen.getByLabelText('SKU')).toHaveAttribute('placeholder', 'MAT-RESIN-RES_STD-GRY')
    fireEvent.click(screen.getByText('Create Material'))
    await waitFor(() => expect(posted).not.toBeNull())
    expect(posted).not.toHaveProperty('sku')
  })

  it("sends the shop's own SKU when one is typed", async () => {
    await fill()
    fireEvent.change(screen.getByLabelText('SKU'), { target: { value: ' FIL-0042 ' } })
    fireEvent.click(screen.getByText('Create Material'))
    await waitFor(() => expect(posted).not.toBeNull())
    expect(posted.sku).toBe('FIL-0042')
  })

  it('clears a typed SKU when the form is opened again', async () => {
    const { rerender } = render(<MaterialForm isOpen onClose={() => {}} onSuccess={() => {}} />)
    await screen.findByRole('option', { name: /Resin Std/ })
    fireEvent.change(screen.getByLabelText('SKU'), { target: { value: 'FIL-0042' } })
    rerender(<MaterialForm isOpen={false} onClose={() => {}} onSuccess={() => {}} />)
    rerender(<MaterialForm isOpen onClose={() => {}} onSuccess={() => {}} />)
    await screen.findByRole('option', { name: /Resin Std/ })
    expect(screen.getByLabelText('SKU')).toHaveValue('')
  })

  it('shows the default the server will use', () => {
    expect(defaultMaterialSku('_fdm_', 'PLA', 'BLK')).toBe('MAT-FDM-PLA-BLK')
    expect(defaultMaterialSku('', 'PLA', 'BLK')).toBe('MAT-FDM-PLA-BLK')
    expect(defaultMaterialSku('resin--std', 'R', 'G')).toBe('MAT-RESIN_STD-R-G')
    const type30 = 'T'.repeat(30)
    const color14 = 'C'.repeat(14)
    expect(defaultMaterialSku('FDM', type30, color14)).toBe(`MAT-${type30}-${color14}`)
    expect(defaultMaterialSku('FDM', 'T'.repeat(40), 'C'.repeat(20))).toBe('')
    // 50 characters as the server counts them, 51 UTF-16 units.
    expect(defaultMaterialSku('FDM', 'T'.repeat(35), 'BLUE_\u{1F535}')).toBe(`MAT-FDM-${'T'.repeat(35)}-BLUE_\u{1F535}`)
  })
})
