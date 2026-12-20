import { useState, useEffect, useCallback, useRef } from 'react';
import { API_URL } from '../config/api';
import { errorMessageFromResponse, messageForCaughtError } from '../lib/responseError';

const validSection = {
  'action-items': data => Array.isArray(data?.items),
  summary: data => Number.isInteger(data?.orders_due_today),
  resources: data => Array.isArray(data?.resources),
};

async function fetchSection(path) {
  if (!localStorage.getItem('adminUser')) throw new Error('Not authenticated');
  const res = await fetch(`${API_URL}/api/v1/command-center/${path}`, {
    credentials: 'include',
  });
  if (!res.ok) throw new Error(await errorMessageFromResponse(res, 'Could not load data'));
  const data = await res.json().catch(() => null);
  if (!validSection[path](data)) throw new Error('Unexpected response. Try again.');
  return data;
}

// Each section owns its reads. A slow poll must not overwrite a newer retry.
function useSection(path, autoRefresh, refreshInterval) {
  const [state, setState] = useState({ data: null, loading: true, error: null });
  const latest = useRef(null);

  const load = useCallback(async () => {
    const request = Symbol();
    latest.current = request;
    try {
      const data = await fetchSection(path);
      if (request === latest.current) setState({ data, loading: false, error: null });
    } catch (err) {
      if (request === latest.current) {
        setState({ data: null, loading: false, error: messageForCaughtError(err) });
      }
    } finally {
      if (request === latest.current) latest.current = null;
    }
  }, [path]);

  useEffect(() => {
    load();
    if (autoRefresh && refreshInterval > 0) {
      const timer = setInterval(() => {
        // Polls yield to pending reads. Manual refresh can still supersede them.
        if (!latest.current) load();
      }, refreshInterval);
      return () => clearInterval(timer);
    }
  }, [load, autoRefresh, refreshInterval]);

  const refetch = useCallback(() => {
    // Keep healthy sections visible. Only a failed section needs a skeleton.
    setState(previous => previous.error ? { data: null, loading: true, error: null } : previous);
    return load();
  }, [load]);

  return { ...state, refetch };
}

export function useActionItems(autoRefresh = false, refreshInterval = 60000) {
  const { data, ...state } = useSection('action-items', autoRefresh, refreshInterval);
  return { ...state, items: data?.items || [], counts: data?.counts_by_type || {} };
}

export function useSummary(autoRefresh = false, refreshInterval = 60000) {
  const { data, ...state } = useSection('summary', autoRefresh, refreshInterval);
  return { ...state, summary: data };
}

export function useResourceStatuses(autoRefresh = false, refreshInterval = 30000) {
  const { data, ...state } = useSection('resources', autoRefresh, refreshInterval);
  return { ...state, resources: data?.resources || [], summary: data?.summary || {} };
}

export function useCommandCenter(autoRefresh = true, refreshInterval = 60000) {
  const actions = useActionItems(autoRefresh, refreshInterval);
  const today = useSummary(autoRefresh, refreshInterval);
  const machines = useResourceStatuses(autoRefresh, refreshInterval / 2);
  const { refetch: fetchActions } = actions;
  const { refetch: fetchSummary } = today;
  const { refetch: fetchMachines } = machines;

  const refetch = useCallback(() => Promise.all([
    fetchActions(), fetchSummary(), fetchMachines(),
  ]), [fetchActions, fetchSummary, fetchMachines]);

  return {
    sections: { actions, today, machines },
    actionItems: actions.items,
    actionCounts: actions.counts,
    summary: today.summary,
    resources: machines.resources,
    resourceSummary: machines.summary,
    loading: actions.loading || today.loading || machines.loading,
    error: actions.error || today.error || machines.error,
    refetch,
  };
}

export default useCommandCenter;
