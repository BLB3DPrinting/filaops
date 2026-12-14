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
  setItems: vi.fn(),
  loading: false,
  error: null,
  create: vi.fn(() => Promise.resolve({})),
  update: vi.fn(() => Promise.resolve({})),
  remove: vi.fn(() => Promise.resolve({})),
  refresh: vi.fn(() => Promise.resolve()),
}
vi.mock('../../../hooks/useCRUD', () => ({ useCRUD: () => crud }))

// Stable object, like the real memoized hook.
const api = { get: vi.fn(() => Promise.resolve([])) }
vi.mock('../../../hooks/useApi', () => ({ useApi: () => api }))

import AdminMaterialTypes from '../AdminMaterialTypes'
import { apiFieldErrors, normalizeCode, toPayload, toFormState } from '../materialTypeForm'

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
  crud.items = [pla, oldAsa]
  api.get.mockImplementation(() => Promise.resolve([]))
})

describe('Material type editor follow-up', () => {
  it('uses the light dialog style so field labels are readable', () => {
    renderPage()
    fireEvent.click(screen.getByText('Add Material Type'))
    const dialog = screen.getByRole('dialog')
    expect(dialog.className).toContain('bg-paper')
    expect(dialog.className).not.toContain('bg-gray-900')
  })

  it('explains strength and hides the unused price multiplier', () => {
    renderPage()
    fireEvent.click(screen.getByText('Add Material Type'))
    const dialog = screen.getByRole('dialog')
    expect(within(dialog).getByText(/1 = weakest, 10 = strongest/)).toBeInTheDocument()
    expect(within(dialog).queryByLabelText(/Price multiplier/)).not.toBeInTheDocument()
  })

  it('keeps the stored price multiplier when editing', async () => {
    crud.items = [{ ...pla, price_multiplier: '1.30' }, oldAsa]
    renderPage()
    fireEvent.click(screen.getByText('Edit'))
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Save Changes'))
    await waitFor(() => expect(crud.update).toHaveBeenCalledTimes(1))
    expect(crud.update.mock.calls[0][1].price_multiplier).toBe('1.30')
  })

  it('shows the standard form of a typed code before saving', () => {
    renderPage()
    fireEvent.click(screen.getByText('Add Material Type'))
    const dialog = screen.getByRole('dialog')
    fireEvent.change(within(dialog).getByLabelText('Code *'), { target: { value: 'abs gf' } })
    expect(within(dialog).getByText(/Saved as ABS_GF/)).toBeInTheDocument()
  })

  it('offers processes already used by a material type', () => {
    crud.items = [pla, { ...pla, id: 3, code: 'VINYL_X', process_type: 'CUT' }]
    renderPage()
    fireEvent.click(screen.getAllByText('Edit')[0])
    const process = within(screen.getByRole('dialog')).getByLabelText('Process')
    const values = [...process.querySelectorAll('option')].map((o) => o.value)
    expect(values).toEqual(['FDM', 'RESIN', 'SLS', 'CUT'])
  })

  it('lists likely duplicates without merging anything', async () => {
    api.get.mockImplementation(() =>
      Promise.resolve([[
        { id: 7, code: 'ABS GF', name: 'Abs Gf' },
        { id: 8, code: 'ABS-GF', name: 'Abs-Gf' },
      ]]),
    )
    renderPage()
    expect(await screen.findByText('Abs Gf (ABS GF), Abs-Gf (ABS-GF)')).toBeInTheDocument()
    expect(api.get).toHaveBeenCalledWith('/api/v1/admin/material-types/duplicates')
  })

  it('shows no duplicate notice when there are none', async () => {
    renderPage()
    await waitFor(() => expect(api.get).toHaveBeenCalled())
    expect(screen.queryByText(/look like duplicates/)).not.toBeInTheDocument()
  })
})

describe('list updates after a change', () => {
  const applied = () => {
    const updater = crud.setItems.mock.calls.at(-1)[0]
    return updater([pla, oldAsa])
  }

  it('marks a deactivated type inactive without waiting for the refresh', async () => {
    window.confirm = vi.fn(() => true)
    crud.remove.mockImplementation(() => Promise.resolve({ ...pla, active: false }))
    renderPage()
    fireEvent.click(screen.getByText('Deactivate'))
    await waitFor(() => expect(crud.setItems).toHaveBeenCalled())
    expect(applied().find((mt) => mt.id === 1).active).toBe(false)
    expect(crud.refresh).toHaveBeenCalled()
  })

  it('puts a saved edit into the list', async () => {
    crud.update.mockImplementation(() => Promise.resolve({ ...pla, name: 'PLA Basic v2' }))
    renderPage()
    fireEvent.click(screen.getByText('Edit'))
    fireEvent.click(within(screen.getByRole('dialog')).getByText('Save Changes'))
    await waitFor(() => expect(crud.setItems).toHaveBeenCalled())
    expect(applied().find((mt) => mt.id === 1).name).toBe('PLA Basic v2')
  })
})

describe('normalizeCode', () => {
  it.each([
    ['ABS GF', 'ABS_GF'],
    ['ABS-GF', 'ABS_GF'],
    ['abs_gf', 'ABS_GF'],
    ['  pla - matte ', 'PLA_MATTE'],
    ['PA6.CF', 'PA6_CF'],
  ])('%s -> %s', (raw, expected) => {
    expect(normalizeCode(raw)).toBe(expected)
  })

  it('sends the standard form on create', () => {
    const form = { ...toFormState(null), code: 'petg-hf', name: 'x', base_material: 'petg', density: '1.27', base_price_per_kg: '20' }
    expect(toPayload(form, { isNew: true }).payload.code).toBe('PETG_HF')
  })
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

  it('turns spaces in a code into underscores', () => {
    const form = { ...toFormState(null), code: 'BAD CODE', name: 'x', base_material: 'x', density: '1', base_price_per_kg: '1' }
    expect(toPayload(form, { isNew: true }).payload.code).toBe('BAD_CODE')
  })

  it('refuses a code with other symbols', () => {
    const form = { ...toFormState(null), code: 'BAD$CODE', name: 'x', base_material: 'x', density: '1', base_price_per_kg: '1' }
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
