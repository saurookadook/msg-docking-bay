import { describe, expect, it } from 'vitest';

import { createHangarCageMock } from '@/__mocks__/hangarMocks';
import {
  mockRx782Gundam,
  mockRx782GundamBaseSheet,
  mockRx782GundamDetail,
  mockZakuII,
} from '@/__mocks__/mobileSuitMocks';
import type { MobileSuitDetailEntity } from '@/api';
import type { DetailState } from '@/store';

import { cageReadout, toCages } from './toCages';

function loaded(detail: MobileSuitDetailEntity): DetailState<MobileSuitDetailEntity> {
  return { detail, errorMessage: null, isNotFound: false, requestInProgress: false };
}

const noHeightSheet = {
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
          [mockRx782Gundam.slug]: {
            detail: null,
            errorMessage: null,
            isNotFound: false,
            requestInProgress: true,
          },
        },
      });

      expect(cage?.status).toBe('pending');
    });

    it("marks a cage 'offline' when its detail failed", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: {
            detail: null,
            errorMessage: 'Not found',
            isNotFound: true,
            requestInProgress: false,
          },
        },
      });

      expect(cage?.status).toBe('offline');
    });

    it("gives a 'ready' cage the first sheet's overall height", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: loaded({
            ...mockRx782GundamDetail,
            spec_sheets: [
              { ...noHeightSheet, head_height_m: 17, overall_height_m: 18.5 },
              { ...noHeightSheet, overall_height_m: 22 },
            ],
          }),
        },
      });

      expect(cage).toMatchObject({ heightM: 18.5, status: 'ready' });
    });

    it('falls back to the head height', () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: { [mockRx782Gundam.slug]: loaded(mockRx782GundamDetail) },
      });

      expect(cage).toMatchObject({ heightM: 18, status: 'ready' });
    });

    it("marks a cage 'no-data' when its first sheet has no height", () => {
      const [cage] = toCages({
        cards: [mockRx782Gundam],
        detailsBySlug: {
          [mockRx782Gundam.slug]: loaded({
            ...mockRx782GundamDetail,
            spec_sheets: [noHeightSheet, mockRx782GundamBaseSheet],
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
          [mockRx782Gundam.slug]: loaded({ ...mockRx782GundamDetail, spec_sheets: [] }),
        },
      });

      expect(cage?.status).toBe('no-data');
    });
  });

  describe('cageReadout', () => {
    it('reads a ready cage as its height in metres', () => {
      expect(cageReadout(createHangarCageMock({ heightM: 18 }))).toBe('18 m');
      expect(cageReadout(createHangarCageMock({ heightM: 17.456 }))).toBe('17.46 m');
    });

    it('reads every other status in words', () => {
      expect(
        (['pending', 'offline', 'no-data'] as const).map((status) =>
          cageReadout(createHangarCageMock({ heightM: undefined, status })),
        ),
      ).toEqual(['Scanning', 'Offline', 'No height on file']);
    });

    it('reads a ready cage without a height as having none on file', () => {
      expect(cageReadout(createHangarCageMock({ heightM: undefined }))).toBe(
        'No height on file',
      );
    });
  });
});
