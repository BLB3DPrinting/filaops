import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import AdminDashboard from '../admin/AdminDashboard';
import CommandCenter from '../CommandCenter';

const api = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../hooks/useApi', () => ({ useApi: () => api }));
vi.mock('../../hooks/useFormatCurrency', () => ({ useFormatCurrency: () => String }));
vi.mock('../../components/Toast', () => ({ useToast: () => ({}) }));
vi.mock('../../components/dashboard/SalesChart', () => ({ default: () => null }));

const request = vi.fn();
const ok = (data = { items: [], resources: [], orders_due_today: 0 }) => new Response(JSON.stringify(data));
const unavailable = () => new Response(JSON.stringify({ detail: 'Section unavailable' }), { status: 400 });

beforeEach(() => {
  localStorage.setItem('adminUser', '{}');
  vi.stubGlobal('fetch', request);
  request.mockImplementation(async () => ok());
});

afterEach(() => {
  vi.useRealTimers();
  localStorage.removeItem('adminUser');
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

it('restores Analytics when a failed summary succeeds on retry', async () => {
  const summary = vi.fn()
    .mockRejectedValueOnce({ status: 422, message: 'Request validation failed' })
    .mockResolvedValueOnce({ quotes: { pending: 17 } });
  api.get.mockImplementation(async path => path.endsWith('/dashboard/summary') ? summary() : []);
  render(<MemoryRouter><AdminDashboard /></MemoryRouter>);
  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('heading', { name: 'Analytics' })).toBeInTheDocument();
  expect(screen.queryByText('Error loading dashboard')).toBeNull();
  expect(summary).toHaveBeenCalledTimes(2);
});

it.each([
  ['action-items', 'All Clear!'],
  ['summary', 'Orders Due Today'],
  ['resources', 'No resources configured'],
])('isolates a failed %s request and retries just that section', async (section, hidden) => {
  request.mockImplementation(async url => url.endsWith('/' + section) ? unavailable() : ok());
  render(<MemoryRouter><CommandCenter /></MemoryRouter>);
  expect(await screen.findByRole('alert')).toHaveTextContent('Section unavailable');
  expect(screen.queryByText(hidden)).toBeNull();
  for (const label of ['All Clear!', 'Orders Due Today', 'No resources configured']) {
    if (label !== hidden) expect(await screen.findByText(label)).toBeInTheDocument();
  }
  request.mockClear().mockImplementation(async () => ok());
  fireEvent.click(screen.getByRole('button', { name: 'Try Again' }));
  expect(await screen.findByText(hidden)).toBeInTheDocument();
  expect(screen.queryByRole('alert')).toBeNull();
  expect(request).toHaveBeenCalledTimes(1);
  expect(request.mock.calls[0][0]).toContain('/command-center/' + section);
});

it('does not report All Clear when the response is missing action items', async () => {
  request.mockImplementation(async url => url.endsWith('/action-items') ? ok({}) : ok());
  render(<MemoryRouter><CommandCenter /></MemoryRouter>);
  expect(await screen.findByRole('alert')).toHaveTextContent(/unexpected response/i);
  expect(screen.queryByText('All Clear!')).toBeNull();
  expect(screen.getByText('Orders Due Today')).toBeInTheDocument();
});

it('ignores a late failure after a newer successful refresh', async () => {
  const pending = Promise.withResolvers();
  request.mockImplementation(async url => url.endsWith('/resources') ? pending.promise : ok());
  render(<MemoryRouter><CommandCenter /></MemoryRouter>);
  await screen.findByText('All Clear!');
  request.mockImplementation(async () => ok());
  fireEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  await screen.findByText('No resources configured');
  await act(async () => pending.resolve(unavailable()));
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.getByText('No resources configured')).toBeInTheDocument();
});

it('keeps Refresh busy until the slowest section settles', async () => {
  render(<MemoryRouter><CommandCenter /></MemoryRouter>);
  await screen.findByText('All Clear!');
  const pending = Promise.withResolvers();
  vi.useFakeTimers();
  request.mockImplementation(async url => url.endsWith('/resources') ? pending.promise : ok());
  const refresh = screen.getByRole('button', { name: 'Refresh' });
  fireEvent.click(refresh);
  await act(async () => vi.advanceTimersByTimeAsync(600));
  expect(refresh).toBeDisabled();
  await act(async () => pending.resolve(ok()));
  expect(refresh).toBeEnabled();
});
