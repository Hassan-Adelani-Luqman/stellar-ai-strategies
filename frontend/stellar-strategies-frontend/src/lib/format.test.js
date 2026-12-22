import { describe, expect, it } from 'vitest';
import {
  changeColor, formatChange, formatCompactUsd, formatNumber, formatPercent, formatPrice, formatUsd,
} from './format';

describe('format', () => {
  it('shows significant digits for sub-dollar prices and cents above a dollar', () => {
    expect(formatPrice(0.1114181)).toBe('$0.1114');
    expect(formatPrice(0.00001234)).toBe('$0.00001234');
    expect(formatPrice(60.5)).toBe('$60.50');
  });

  it('signs changes except zero', () => {
    expect(formatChange(0.0231)).toBe('+2.3%');
    expect(formatChange(-0.0231)).toBe('-2.3%');
    expect(formatChange(0)).toBe('0%');
  });

  it('formats other amounts', () => {
    expect(formatUsd(211.4)).toBe('$211.40');
    expect(formatCompactUsd(1_250_000)).toBe('$1.3M');
    expect(formatPercent(0.527)).toBe('52.7%');
    expect(formatNumber(1234.5)).toBe('1,234.5');
  });

  it('shows a dash for missing or non-finite values', () => {
    for (const format of [formatPrice, formatUsd, formatCompactUsd, formatPercent, formatChange, formatNumber]) {
      expect(format(null)).toBe('—');
      expect(format(undefined)).toBe('—');
      expect(format(Number.NaN)).toBe('—');
    }
  });

  it('colours gains, losses and no change', () => {
    expect(changeColor(0.1)).toBe('text-green-700');
    expect(changeColor(-0.1)).toBe('text-red-700');
    expect(changeColor(0)).toBe('text-gray-600');
    expect(changeColor(null)).toBe('text-gray-600');
  });
});
