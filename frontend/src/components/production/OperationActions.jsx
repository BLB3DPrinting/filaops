/**
 * OperationActions - Action buttons for an operation
 *
 * Shows Start/Complete/Skip buttons based on operation status.
 * Handles API calls and validation.
 */
import { useEffect, useRef, useState } from 'react';
import { API_URL } from '../../config/api';
import { errorMessageFromResponse, messageForCaughtError } from '../../lib/responseError';

/**
 * Start button with blocking check
 */
function StartActions({ operation, productionOrderId, onSuccess, onError, onSkipClick }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const pendingCheck = useRef(null);

  // A check for a row that has gone away must not launch a new Start.
  useEffect(() => () => pendingCheck.current?.abort(), []);

  const handleStart = async () => {
    const check = new AbortController();
    pendingCheck.current = check;
    setError('');
    setLoading(true);
    try {
      // First check if operation can start (blocking issues)
      const checkRes = await fetch(
        `${API_URL}/api/v1/production-orders/${productionOrderId}/operations/${operation.id}/can-start`,
        { credentials: 'include', signal: check.signal }
      );

      const checkFailure = 'Could not verify whether this operation can start';
      if (!checkRes.ok) {
        throw new Error(await errorMessageFromResponse(checkRes, checkFailure));
      }
      const checkData = await checkRes.json().catch(() => null);
      if (check.signal.aborted) return;
      if (typeof checkData?.can_start !== 'boolean') {
        throw new Error(checkFailure);
      }
      if (!checkData.can_start) {
        const issues = Array.isArray(checkData.blocking_issues) ? checkData.blocking_issues : [];
        const shortages = issues
          .filter(issue => issue?.product_sku && issue.quantity_short != null)
          .map(issue => `${issue.product_sku} needs ${issue.quantity_short}${issue.unit ? ' ' + issue.unit : ''} more`)
          .join(', ');
        throw new Error(shortages || 'Materials not available');
      }

      // Only the check is cancellable. Never retry a Start automatically.
      pendingCheck.current = null;
      const res = await fetch(
        `${API_URL}/api/v1/production-orders/${productionOrderId}/operations/${operation.id}/start`,
        {
          method: 'POST',
          credentials: 'include',
          headers: {
            'Content-Type': 'application/json'
          },
          body: JSON.stringify({
            resource_id: operation.resource_id || null
          })
        }
      );

      if (!res.ok) {
        throw new Error(await errorMessageFromResponse(res, 'Failed to start operation', {
          resource_id: 'Resource',
        }));
      }

      onSuccess?.('Operation started');
    } catch (err) {
      if (check.signal.aborted) return;
      const message = messageForCaughtError(err, 'Failed to start operation');
      setError(message);
      onError?.(message);
    } finally {
      pendingCheck.current = null;
      setLoading(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          handleStart();
        }}
        disabled={loading}
        className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium bg-[var(--orange)] text-white border border-transparent rounded-lg hover:bg-[var(--orange-press)] disabled:opacity-50 transition-colors"
      >
        {loading ? (
          <>
            <div className="animate-spin rounded-full h-3.5 w-3.5 border-b-2 border-white"></div>
            Checking...
          </>
        ) : (
          <>
            <svg className="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 20 20">
              <path d="M6.3 2.841A1.5 1.5 0 004 4.11v11.78a1.5 1.5 0 002.3 1.269l9.344-5.89a1.5 1.5 0 000-2.538L6.3 2.84z" />
            </svg>
            Start
          </>
        )}
      </button>
      <SkipButton disabled={loading} onClick={() => onSkipClick?.(operation)} />
      {error && (
        <div role="alert" className="basis-full break-words text-sm text-[var(--status-red)]">
          {error}
        </div>
      )}
    </>
  );
}

/**
 * Complete button - opens completion modal
 */
function CompleteButton({ operation, onClick }) {
  const maxQty = Number(operation.quantity_input) || 1;

  return (
    <button
      onClick={(e) => {
        e.stopPropagation();
        onClick?.();
      }}
      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium bg-[var(--orange)] text-white border border-transparent rounded-lg hover:bg-[var(--orange-press)] transition-colors"
    >
      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
      </svg>
      Complete ({maxQty})
    </button>
  );
}

/**
 * Skip button (opens modal)
 */
function SkipButton({ onClick, disabled }) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={(e) => {
        e.stopPropagation();
        onClick?.();
      }}
      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium bg-[var(--paper-sunk)] text-[var(--ink-2)] border border-[var(--rule-hair)] rounded-lg hover:text-[var(--ink)] transition-colors"
    >
      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M18.364 18.364A9 9 0 005.636 5.636m12.728 12.728A9 9 0 015.636 5.636m12.728 12.728L5.636 5.636" />
      </svg>
      Skip
    </button>
  );
}

/**
 * Scrap button (opens modal) - for running operations
 */
function ScrapButton({ onClick }) {
  return (
    <button
      onClick={(e) => {
        e.stopPropagation();
        onClick?.();
      }}
      className="inline-flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium bg-[var(--status-red-tint)] text-[var(--status-red)] border border-[var(--status-red)]/30 rounded-lg hover:bg-[var(--status-red)]/20 transition-colors"
    >
      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
      </svg>
      Scrap
    </button>
  );
}

/**
 * Main component - shows appropriate buttons based on status
 */
export default function OperationActions({
  operation,
  productionOrderId,
  onSuccess,
  onError,
  onSkipClick,
  onScrapClick,
  onCompleteClick
}) {
  if (!operation) return null;

  const { status } = operation;

  // No actions for completed or skipped
  if (['complete', 'skipped'].includes(status)) {
    return null;
  }

  return (
    <div className="flex flex-wrap items-center gap-2 mt-2">
      {/* Pending/Queued: Start and Skip */}
      {['pending', 'queued'].includes(status) && (
        <StartActions
          key={`${productionOrderId}:${operation.id}`}
          operation={operation}
          productionOrderId={productionOrderId}
          onSuccess={onSuccess}
          onError={onError}
          onSkipClick={onSkipClick}
        />
      )}

      {/* Running: Complete and Scrap */}
      {status === 'running' && (
        <>
          <CompleteButton
            operation={operation}
            onClick={() => onCompleteClick?.(operation)}
          />
          <ScrapButton onClick={() => onScrapClick?.(operation)} />
        </>
      )}
    </div>
  );
}
