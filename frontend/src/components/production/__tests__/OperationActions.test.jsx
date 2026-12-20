import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import OperationActions from '../OperationActions';

const request = vi.fn();
const onSuccess = vi.fn();
const onError = vi.fn();
const reply = (body, status = 200) => new Response(JSON.stringify(body), { status });
const start = () => fireEvent.click(screen.getByRole('button', { name: 'Start' }));

beforeEach(() => {
  vi.stubGlobal('fetch', request);
  render(
    <OperationActions
      operation={{ id: 7, status: 'queued', resource_id: 3 }}
      productionOrderId={12}
      onSuccess={onSuccess}
      onError={onError}
    />
  );
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

it('shows material shortages and rechecks before starting on the next attempt', async () => {
  request.mockResolvedValueOnce(reply({
    can_start: false,
    blocking_issues: [{ product_sku: 'PLA', quantity_short: 2.5, unit: 'g' }],
  }));
  start();
  expect(await screen.findByRole('alert')).toHaveTextContent(/PLA.*2.5 g/);
  expect(request).toHaveBeenCalledTimes(1);
  expect(onSuccess).not.toHaveBeenCalled();

  const check = Promise.withResolvers();
  request.mockReturnValueOnce(check.promise).mockResolvedValueOnce(reply({ status: 'running' }));
  start();
  expect(screen.queryByRole('alert')).toBeNull();
  expect(screen.getByRole('button', { name: /Checking/ })).toBeDisabled();
  check.resolve(reply({ can_start: true }));
  await waitFor(() => expect(onSuccess).toHaveBeenCalledTimes(1));
  expect(request).toHaveBeenCalledTimes(3);
  expect(request.mock.calls[1][0]).toMatch(/production-orders\/12\/operations\/7\/can-start$/);
  expect(request.mock.calls[2][0]).toMatch(/production-orders\/12\/operations\/7\/start$/);
  expect(request.mock.calls[2][1]).toMatchObject({ method: 'POST', body: '{"resource_id":3}' });
});

it('does not start a removed operation when its check resolves late', async () => {
  const check = Promise.withResolvers();
  request.mockReturnValueOnce(check.promise);
  start();
  expect(screen.getByRole('button', { name: 'Skip' })).toBeDisabled();
  cleanup();
  await act(async () => check.resolve(reply({ can_start: true })));
  expect(request).toHaveBeenCalledTimes(1);
  expect(onError).not.toHaveBeenCalled();
});

it.each([
  [400, { detail: 'Operation unavailable' }, 'Operation unavailable'],
  [200, { can_start: 'false' }, 'Could not verify'],
  [200, { can_start: false, blocking_issues: [] }, 'Materials not available'],
])('stops after an unsuccessful check (%i, %j)', async (status, body, message) => {
  request.mockResolvedValueOnce(reply(body, status));
  start();
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(request).toHaveBeenCalledTimes(1);
  expect(onSuccess).not.toHaveBeenCalled();
});

it.each([
  [422, { message: 'Request validation failed', details: { errors: [
    { field: 'resource_id', message: 'invalid resource' },
  ] } }, 'Resource: Invalid resource'],
  [422, { detail: [{ loc: ['body', 'resource_id'], msg: 'invalid resource' }] }, 'Resource: Invalid resource'],
  [400, { detail: 'Previous operation incomplete' }, 'Previous operation incomplete'],
])('displays a rejected Start (%i, %j) once without repeating the POST', async (status, body, message) => {
  request.mockResolvedValueOnce(reply({ can_start: true })).mockResolvedValueOnce(reply(body, status));
  start();
  expect(await screen.findByRole('alert')).toHaveTextContent(message);
  expect(onError).toHaveBeenCalledWith(message);
  expect(onSuccess).not.toHaveBeenCalled();
  expect(request).toHaveBeenCalledTimes(2);
  expect(screen.getByRole('button', { name: 'Start' })).toBeEnabled();
});
