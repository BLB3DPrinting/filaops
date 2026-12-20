import { act, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import AdminDashboard from '../admin/AdminDashboard';
import CommandCenter from '../CommandCenter';

const api = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../../hooks/useApi', () => ({ useApi: () => api }));
vi.mock('../../hooks/useFormatCurrency', () => ({ useFormatCurrency: () => String }));
vi.mock('../../components/Toast', () => ({ useToast: () => ({}) }));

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

it('restores Analytics and the sales trend after a failed summary and trend', async () => {
  const summary = vi.fn()
    .mockRejectedValueOnce({ status: 422, message: 'Request validation failed' })
    .mockResolvedValueOnce({ quotes: { pending: 17 } });
  const trend = vi.fn().mockRejectedValueOnce(new Error('Trend failed')).mockResolvedValueOnce({});
  api.get.mockImplementation(async path => {
    if (path.endsWith('/dashboard/summary')) return summary();
    if (path.includes('/sales-trend?period=MTD')) return trend();
    return [];
  });
  render(<MemoryRouter><AdminDashboard /></MemoryRouter>);
  fireEvent.click(await screen.findByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('heading', { name: 'Analytics' })).toBeInTheDocument();
  expect(screen.queryByText('Error loading dashboard')).toBeNull();
  expect(summary).toHaveBeenCalledTimes(2);
  expect(trend).toHaveBeenCalledTimes(2);
});

it('keeps the sales period selector available after a trend error', async () => {
  api.get.mockImplementation(async path => {
    if (path.endsWith('period=ALL')) throw new Error('All periods unavailable');
    if (path.endsWith('period=MTD')) return { total_orders: 13 };
    return [];
  });
  render(<MemoryRouter><AdminDashboard /></MemoryRouter>);
  await screen.findByText('13 orders');
  fireEvent.click(screen.getByRole('button', { name: 'All' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('All periods unavailable');
  expect(screen.queryByText('No data for this period')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Month' }));
  expect(await screen.findByText('13 orders')).toBeInTheDocument();
  expect(screen.queryByRole('alert')).toBeNull();
});

it.each([
  ['recent-orders', 'No recent orders'],
  ['purchase-orders', 'No pending purchase orders'],
  ['invoices/summary', 'No overdue invoices'],
])('does not show a failed %s request as empty data', async (path, emptyText) => {
  api.get.mockImplementation(async url => {
    if (url.includes(path)) throw new Error('Read failed');
    return [];
  });
  render(<MemoryRouter><AdminDashboard /></MemoryRouter>);
  expect(await screen.findByRole('alert')).toHaveTextContent('Read failed');
  expect(screen.queryByText(emptyText)).toBeNull();
  api.get.mockClear().mockResolvedValue([]);
  fireEvent.click(screen.getByRole('button', { name: /retry/i }));
  expect(await screen.findByText(emptyText)).toBeInTheDocument();
  expect(api.get).toHaveBeenCalledTimes(1);
});

it('lets a slow machine read finish before polling it again', async () => {
  vi.useFakeTimers();
  const pending = Promise.withResolvers();
  request.mockImplementation(async url => url.endsWith('/resources') ? pending.promise : ok());
  render(<MemoryRouter><CommandCenter /></MemoryRouter>);
  await act(async () => vi.advanceTimersByTimeAsync(40000));
  const machineReads = () => request.mock.calls.filter(([url]) => url.endsWith('/resources'));
  expect(machineReads()).toHaveLength(1);
  await act(async () => pending.resolve(ok()));
  expect(screen.getByText('No resources configured')).toBeInTheDocument();
  await act(async () => vi.advanceTimersByTimeAsync(20000));
  expect(machineReads()).toHaveLength(2);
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
