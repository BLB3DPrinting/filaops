import { render, screen, fireEvent, waitFor, within } from '@testing-library/react'
import { describe, it, expect, vi, beforeEach } from 'vitest'
import { MockLocaleProvider } from '../../../test/mockLocaleProvider'

const toast = { error: vi.fn(), success: vi.fn(), warning: vi.fn(), info: vi.fn() }
vi.mock('../../../components/Toast', () => ({ useToast: () => toast }))

const pla = {
  id: 1,
  code: 'PLA_BASIC',
  name: 'PLA Basic',
  base_material: 'PLA',
  process_type: 'FDM',
  density: '1.2400',
  filament_diameter: '1.75',
  base_price_per_kg: '19.99',
  price_multiplier: '1.00',
  volumetric_flow_limit: null,
  nozzle_temp_min: 190,
  nozzle_temp_max: 230,
  bed_temp_min: null,
  bed_temp_max: null,
  requires_enclosure: false,
  is_customer_visible: true,
  strength_rating: null,
  display_order: 100,
  description: null,
  active: true,
}
const oldAsa = { ...pla, id: 2, code: 'ASA_OLD', name: 'Old ASA', base_material: 'ASA', active: false }

const crud = {
  items: [pla, oldAsa],
  loading: false,
  error: null,
  create: vi.fn(() => Promise.resolve({})),
  update: vi.fn(() => Promise.resolve({})),
  remove: vi.fn(() => Promise.resolve({})),
  refresh: vi.fn(() => Promise.resolve()),
}
vi.mock('../../../hooks/useCRUD', () => ({ useCRUD: () => crud }))

import AdminMaterialTypes from '../AdminMaterialTypes'
import { apiFieldErrors, toPayload, toFormState } from '../materialTypeForm'

const renderPage = (currency = 'USD') =>
  render(
    <MockLocaleProvider currency={currency}>
      <AdminMaterialTypes />
    </MockLocaleProvider>,
  )

beforeEach(() => {
  vi.clearAllMocks()
  crud.error = null
  crud.create.mockImplementation(() => Promise.resolve({}))
  crud.update.mockImplementation(() => Promise.resolve({}))
})

describe('AdminMaterialTypes list', () => {
  it('shows active types and hides inactive ones until asked', () => {
    renderPage()
    expect(screen.getByText('PLA_BASIC')).toBeInTheDocument()
    expect(screen.queryByText('ASA_OLD')).not.toBeInTheDocument()
    fireEvent.click(screen.getByLabelText('Show inactive material types'))
    expect(screen.getByText('ASA_OLD')).toBeInTheDocument()
  })

  it('shows price per kg in the company currency', () => {
    renderPage('EUR')
    expect(screen.getByText('€19.99')).toBeInTheDocument()
  })

  it('reactivates an inactive type with a PATCH', async () => {
    renderPage()
    fireEvent.click(screen.getByLabelText('Show inactive material types'))
    fireEvent.click(screen.getByText('Reactivate'))
    await waitFor(() =>
      expect(crud.update).toHaveBeenCalledWith(2, { active: true }, 'patch'),
    )
  })
})

describe('AdminMaterialTypes editor', () => {
  it('creates a type with an upper-cased code', async () => {
    renderPage()
    fireEvent.click(screen.getByText('Add Material Type'))
    const dialog = screen.getByRole('dialog')
    const type = (label, value) =>
      fireEvent.change(within(dialog).getByLabelText(label), { target: { value } })
    type('Code *', 'petg_hf')
    type('Name *', 'PETG HF')
    type('Base material *', 'petg')
    type('Density (g/cm³) *', '1.27')
    type('Base price per kg *', '22.50')
    fireEvent.click(within(dialog).getByText('Create Material Type'))
    await waitFor(() => expect(crud.create).toHaveBeenCalledTimes(1))
    const body = crud.create.mock.calls[0][0]
    expect(body).toMatchObject({
      code: 'PETG_HF',
      name: 'PETG HF',
      base_material: 'PETG',
      density: '1.27',
      base_price_per_kg: '22.50',
      price_multiplier: '1.00',
      filament_diameter: 1.75,
      display_order: 100,
    })
  })

  it('edits without sending the code, as a PATCH', async () => {
    renderPage()
    fireEvent.click(screen.getByText('Edit'))
    const dialog = screen.getByRole('dialog')
    const code = within(dialog).getByLabelText('Code')
    // Read-only rather than disabled so the modal's focus trap can reach it.
    expect(code).toHaveAttribute('readonly')
    expect(code).not.toBeDisabled()
    fireEvent.change(within(dialog).getByLabelText('Name *'), { target: { value: 'PLA Basic v2' } })
    fireEvent.click(within(dialog).getByText('Save Changes'))
    await waitFor(() => expect(crud.update).toHaveBeenCalledTimes(1))
    const [id, body, method] = crud.update.mock.calls[0]
    expect(id).toBe(1)
    expect(method).toBe('patch')
    expect(body.name).toBe('PLA Basic v2')
    expect(body).not.toHaveProperty('code')
  })

  it('blocks save and shows errors for missing required fields', () => {
    renderPage()
    fireEvent.click(screen.getByText('Add Material Type'))
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Create Material Type'))
    expect(screen.getByText('Density is required')).toBeInTheDocument()
    expect(crud.create).not.toHaveBeenCalled()
  })
})

describe('toPayload', () => {
  it('flags a minimum above the maximum', () => {
    const form = { ...toFormState(pla), nozzle_temp_min: '240' }
    expect(toPayload(form, { isNew: false }).errors.nozzle_temp_min).toMatch(/above/)
  })

  it('sends empty optional numbers as null', () => {
    const form = { ...toFormState(pla), nozzle_temp_max: '' }
    expect(toPayload(form, { isNew: false }).payload.nozzle_temp_max).toBeNull()
  })

  it('refuses a code with spaces', () => {
    const form = { ...toFormState(null), code: 'BAD CODE', name: 'x', base_material: 'x', density: '1', base_price_per_kg: '1' }
    expect(toPayload(form, { isNew: true }).errors.code).toBeDefined()
  })
})

describe('AdminMaterialTypes review follow-ups', () => {
  const openEdit = () => {
    renderPage()
    fireEvent.click(screen.getByText('Edit'))
    return screen.getByRole('dialog')
  }

  it('shows the API field errors beside the inputs', async () => {
    crud.update.mockImplementation(() =>
      Promise.reject(
        Object.assign(new Error('HTTP 422'), {
          payload: { detail: [{ loc: ['body', 'density'], msg: 'Decimal input should have no more than 4 decimal places' }] },
        }),
      ),
    )
    const dialog = openEdit()
    fireEvent.click(within(dialog).getByText('Save Changes'))
    expect(await within(dialog).findByText(/no more than 4 decimal places/)).toBeInTheDocument()
    expect(toast.error).not.toHaveBeenCalled()
    expect(screen.getByRole('dialog')).toBeInTheDocument()
  })

  it('cannot be dismissed while a save is pending', async () => {
    let finish
    crud.update.mockImplementation(() => new Promise((resolve) => { finish = resolve }))
    const dialog = openEdit()
    fireEvent.click(within(dialog).getByText('Save Changes'))
    await waitFor(() => expect(within(dialog).getByText('Cancel').closest('button')).toBeDisabled())
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.getByRole('dialog')).toBeInTheDocument()
    finish({})
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('closes on Escape when idle', () => {
    openEdit()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('keeps the rows and offers Retry when a refresh fails', () => {
    crud.error = 'HTTP 503'
    renderPage()
    expect(screen.getByRole('alert')).toHaveTextContent('HTTP 503')
    expect(screen.getByText('PLA_BASIC')).toBeInTheDocument()
    fireEvent.click(screen.getByText('Retry'))
    expect(crud.refresh).toHaveBeenCalled()
  })
})

describe('apiFieldErrors', () => {
  it('returns null for non-422 errors', () => {
    expect(apiFieldErrors(new Error('boom'))).toBeNull()
    expect(apiFieldErrors({ payload: { detail: 'Nope' } })).toBeNull()
  })
})
