/**
 * Formatting utilities for display
 */

/**
 * Format duration in minutes to human-readable string
 * @param {number} minutes - Duration in minutes
 * @returns {string} Formatted duration (e.g., "2h 30m", "45m", "1h")
 */
export function formatDuration(minutes) {
  if (!minutes || minutes <= 0) return '0m';

  const hours = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);

  if (hours === 0) return `${mins}m`;
  if (mins === 0) return `${hours}h`;
  return `${hours}h ${mins}m`;
}

/**
 * Parse datetime string, ensuring UTC interpretation
 * Backend sends UTC times without 'Z' suffix, so we need to add it
 * @param {string|Date} datetime - ISO datetime string or Date object
 * @returns {Date} Date object
 */
export function parseDateTime(datetime) {
  if (!datetime) return null;
  if (datetime instanceof Date) return datetime;

  // If string doesn't have timezone info, assume UTC and add 'Z'
  let dateStr = datetime;
  if (typeof dateStr === 'string' && !dateStr.endsWith('Z') && !dateStr.includes('+') && !dateStr.includes('-', 10)) {
    dateStr = dateStr + 'Z';
  }
  return new Date(dateStr);
}

/**
 * Convert a datetime to the local wall-time string a `datetime-local` input
 * expects ("YYYY-MM-DDTHH:mm").
 *
 * `datetime-local` inputs hold LOCAL wall time by definition — never feed
 * them `Date.toISOString().slice(0, 16)`, which is UTC and renders shifted
 * by the user's timezone offset. String inputs go through `parseDateTime`,
 * so naive-UTC server strings (no 'Z' suffix) land at the correct local time.
 *
 * @param {string|Date} datetime - ISO datetime string (naive strings assumed UTC) or Date object
 * @returns {string} Local wall-time value for datetime-local inputs (e.g., "2026-06-12T14:42"), or "" if unparseable
 */
export function toLocalInputValue(datetime) {
  const d = parseDateTime(datetime);
  if (!d || Number.isNaN(d.getTime())) return "";
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/**
 * Format datetime to time string
 * @param {string|Date} datetime - ISO datetime string or Date object
 * @returns {string} Formatted time (e.g., "2:30 PM")
 */
export function formatTime(datetime) {
  if (!datetime) return '';

  const date = parseDateTime(datetime);
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

/**
 * Format datetime to date string
 * @param {string|Date} datetime - ISO datetime string or Date object
 * @returns {string} Formatted date (e.g., "Jan 15, 2025")
 */
export function formatDate(datetime) {
  if (!datetime) return '';

  const date = parseDateTime(datetime);
  return date.toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' });
}

/**
 * Parse a date-only value ("YYYY-MM-DD") as a LOCAL calendar date.
 *
 * `new Date("2026-01-15")` is UTC midnight by spec, which renders as
 * Jan 14 anywhere west of UTC. Date-only fields (order, expected, received
 * dates) have no time of day, so build the Date from its parts instead.
 * Values carrying a time are handed to `parseDateTime`.
 *
 * @param {string|Date} value - "YYYY-MM-DD", a datetime string, or a Date
 * @returns {Date|null} Date at local midnight, or null if empty/unparseable
 */
export function parseDateOnly(value) {
  if (!value) return null;
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value).trim());
  const d = m ? new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3])) : parseDateTime(value);
  return d && !Number.isNaN(d.getTime()) ? d : null;
}

/**
 * Format a date-only value for display in the user's locale, without the
 * UTC shift `new Date("YYYY-MM-DD")` causes.
 *
 * @param {string|Date} value - "YYYY-MM-DD", a datetime string, or a Date
 * @param {Intl.DateTimeFormatOptions} [options] - passed to toLocaleDateString
 * @param {string} [fallback=""] - returned when the value is empty or unparseable
 * @returns {string}
 */
export function formatDateOnly(value, options, fallback = '') {
  const d = parseDateOnly(value);
  return d ? d.toLocaleDateString(undefined, options) : fallback;
}

/**
 * Format datetime to relative string
 * @param {string|Date} datetime - ISO datetime string or Date object
 * @returns {string} Relative time (e.g., "5 minutes ago", "in 2 hours")
 */
export function formatRelativeTime(datetime) {
  if (!datetime) return '';

  const date = parseDateTime(datetime);
  const now = new Date();
  const diffMs = date.getTime() - now.getTime();
  const diffMins = Math.round(diffMs / 60000);

  if (Math.abs(diffMins) < 1) return 'just now';
  if (diffMins < 0) {
    // Past
    const absMins = Math.abs(diffMins);
    if (absMins < 60) return `${absMins}m ago`;
    const hours = Math.floor(absMins / 60);
    if (hours < 24) return `${hours}h ago`;
    const days = Math.floor(hours / 24);
    return `${days}d ago`;
  } else {
    // Future
    if (diffMins < 60) return `in ${diffMins}m`;
    const hours = Math.floor(diffMins / 60);
    if (hours < 24) return `in ${hours}h`;
    const days = Math.floor(hours / 24);
    return `in ${days}d`;
  }
}
