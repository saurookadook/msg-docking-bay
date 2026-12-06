import { describe, expect, it } from 'vitest';

import { createHangarCageMock, createLitCageMock } from '@/__mocks__/hangarMocks';
import {
  mockRx782Gundam,
  mockRx782GundamBaseSheet,
  mockRx782GundamDetail,
  mockZakuII,
} from '@/__mocks__/mobileSuitMocks';
import type { MobileSuitDetailEntity } from '@/api';
import type { DetailState } from '@/store';

import { metres } from './layout';
import { cageReadout, toCages } from './toCages';

/**
 * @description An idle detail state (no detail, no error, no request in flight), with
 * `overrides` applied over it.
 */
function detailStateWith(
  overrides: Partial<DetailState<MobileSuitDetailEntity>>,
): DetailState<MobileSuitDetailEntity> {
  return {
    detail: null,
    errorMessage: null,
    isNotFound: false,
    requestInProgress: false,
    ...overrides,
  };
}

const mockNoHeightSheet = {
  ...mockRx782GundamBaseSheet,
  head_height_m: null,
  overall_height_m: null,
};

describe('toCages', () => {
  describe('toCages', () => {
    it('maps each card to a cage, in order, with its name and model number', () => {
      expect(
        toCages({ cards: [mockZakuII, mockRx782Gundam], detailsBySlug: {} }),
      ).toEqual([
        {
          modelNumber: 'MS-06F',
          name: 'Zaku II',
          slug: 'ms-06f-zaku-ii',
          status: 'pending',
        },
        {
          modelNumber: 'RX-78-2',
          name: 'Gundam',
          slug: 'rx-78-2-gundam',
          status: 'pending',
        },
      ]);
    });

    it("marks a cage 'pending' while its detail loads", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({ requestInProgress: true }),
        },
      });

      expect(cage?.status).toBe('pending');
    });

    it("marks a cage 'offline' when its detail failed", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({
            errorMessage: 'Not found',
            isNotFound: true,
          }),
        },
      });

      expect(cage?.status).toBe('offline');
    });

    it("gives a 'ready' cage the first sheet's overall height", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({
            detail: {
              ...mockRx782GundamDetail,
              spec_sheets: [
                { ...mockNoHeightSheet, head_height_m: 17, overall_height_m: 18.5 },
                { ...mockNoHeightSheet, overall_height_m: 22 },
              ],
            },
          }),
        },
      });

      expect(cage).toMatchObject({ heightM: 18.5, status: 'ready' });
    });

    it('falls back to the head height', () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({ detail: mockRx782GundamDetail }),
        },
      });

      expect(cage).toMatchObject({ heightM: 18, status: 'ready' });
    });

    it("marks a cage 'no-data' when its first sheet has no height", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({
            detail: {
              ...mockRx782GundamDetail,
              spec_sheets: [mockNoHeightSheet, mockRx782GundamBaseSheet],
            },
          }),
        },
      });

      expect(cage).toEqual(expect.objectContaining({ status: 'no-data' }));
      expect(cage).not.toHaveProperty('heightM');
    });

    it("marks a cage 'no-data' when its suit has no sheet", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: detailStateWith({
            detail: { ...mockRx782GundamDetail, spec_sheets: [] },
          }),
        },
      });

      expect(cage?.status).toBe('no-data');
    });
  });

  describe('cageReadout', () => {
    it('reads a ready cage as its height in metres', () => {
      expect(cageReadout(createHangarCageMock({ heightM: metres(18) }))).toBe('18 m');
      expect(cageReadout(createHangarCageMock({ heightM: metres(17.456) }))).toBe(
        '17.46 m',
      );
    });

    it('reads every other status in words', () => {
      expect(
        (['pending', 'offline', 'no-data'] as const).map((status) =>
          cageReadout(createLitCageMock({ status })),
        ),
      ).toEqual(['Scanning', 'Offline', 'No height on file']);
    });
  });
});
