const DASH = '—';

const usdLarge = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 2,
});
const usdSmall = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', maximumSignificantDigits: 4,
});
const usdCompact = new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD', notation: 'compact', maximumFractionDigits: 1,
});
const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1 });
const signedPercent = new Intl.NumberFormat('en-US', {
  style: 'percent', maximumFractionDigits: 1, signDisplay: 'exceptZero',
});
const plainNumber = new Intl.NumberFormat('en-US', { maximumFractionDigits: 7 });

const isNumber = (value) => typeof value === 'number' && Number.isFinite(value);

// Prices of small-cap Stellar assets can be fractions of a cent, so show significant digits.
export const formatPrice = (value) =>
  !isNumber(value) ? DASH : Math.abs(value) >= 1 ? usdLarge.format(value) : usdSmall.format(value);

export const formatUsd = (value) => (isNumber(value) ? usdLarge.format(value) : DASH);

export const formatCompactUsd = (value) => (isNumber(value) ? usdCompact.format(value) : DASH);

export const formatPercent = (value) => (isNumber(value) ? percent.format(value) : DASH);

export const formatChange = (value) => (isNumber(value) ? signedPercent.format(value) : DASH);

export const formatNumber = (value) => (isNumber(value) ? plainNumber.format(value) : DASH);

export const formatTime = (iso) =>
  iso ? new Date(iso).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : DASH;

export const changeColor = (value) =>
  !isNumber(value) || value === 0 ? 'text-gray-600' : value > 0 ? 'text-green-700' : 'text-red-700';
