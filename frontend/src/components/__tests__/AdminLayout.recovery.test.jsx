import { lazy, Suspense } from 'react'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { Link, MemoryRouter, Route, Routes, useLocation } from 'react-router-dom'
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import AdminLayout from '../AdminLayout'
import ErrorBoundary from '../ErrorBoundary'

vi.mock('../../hooks/useActivityTokenRefresh', () => ({ default: () => {} }))
vi.mock('../../hooks/useFeatureFlags', () => ({
  useFeatureFlags: () => ({ isPro: false, loading: false, hasFeature: () => false }),
}))
vi.mock('../../hooks/useApi', () => ({
  useApi: () => ({ get: async () => ({}) }),
}))
vi.mock('../../utils/version', () => ({
  getCurrentVersion: async () => 'test',
  getCurrentVersionSync: () => 'test',
  formatVersion: v => v,
}))

beforeEach(() => {
  localStorage.setItem('adminUser', JSON.stringify({ account_type: 'admin', first_name: 'Ada' }))
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 404 }))
  vi.spyOn(console, 'error').mockImplementation(() => {})
})

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
  localStorage.clear()
})

function renderPage(page) {
  return render(
    <ErrorBoundary>
      <MemoryRouter initialEntries={['/admin/invoices']}>
        <Routes>
          <Route path="/admin" element={<AdminLayout />}>
            <Route index element={<p>Home page</p>} />
            <Route path="invoices" element={page} />
          </Route>
        </Routes>
      </MemoryRouter>
    </ErrorBoundary>,
  )
}

it('keeps navigation usable when a lazy page rejects', async () => {
  const BrokenPage = lazy(async () => { throw new Error('Invoice module failed') })
  const { container } = renderPage(<Suspense fallback="Loading"><BrokenPage /></Suspense>)
  const main = screen.getByRole('main')
  expect(await within(main).findByText('Invoice module failed')).toBeInTheDocument()
  fireEvent.click(container.querySelector('aside a[href="/admin"]'))
  expect(await screen.findByText('Home page')).toBeInTheDocument()
  expect(screen.getByRole('main')).toBe(main)
})

it('retries a failed page without replacing the layout', async () => {
  let failing = true
  function RecoverablePage() {
    if (failing) throw new Error('Temporary render failure')
    return <p>Recovered page</p>
  }
  renderPage(<RecoverablePage />)
  const main = screen.getByRole('main')
  failing = false
  fireEvent.click(within(main).getByRole('button', { name: 'Retry' }))
  expect(await screen.findByText('Recovered page')).toBeInTheDocument()
  expect(screen.getByRole('main')).toBe(main)
})

it('preserves healthy page input across query changes', async () => {
  function DraftPage() {
    const { search } = useLocation()
    return <><input aria-label="Draft" /><Link to="?status=open">Filter</Link><span>{search}</span></>
  }
  renderPage(<DraftPage />)
  fireEvent.change(screen.getByLabelText('Draft'), { target: { value: 'unsaved' } })
  fireEvent.click(screen.getByText('Filter'))
  expect(await screen.findByText('?status=open')).toBeInTheDocument()
  expect(screen.getByLabelText('Draft')).toHaveValue('unsaved')
})
