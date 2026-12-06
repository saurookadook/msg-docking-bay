import { describe, expect, expectTypeOf, it } from 'vitest';

import type { Metres, SceneUnits } from '@/hangar/types';
import { REFERENCE_HEIGHT_M } from '@/utils';

import {
  CAGE_SIZE_M,
  CAGE_SPACING_M,
  cageSlots,
  CRANE_RAIL_HEIGHT_M,
  deckCameraLayout,
  deckExtents,
  HANGAR_ROW_SIZE,
  metres,
  ROW_SPACING_M,
  sodiumLightPositions,
  toSceneUnits,
} from './layout';

describe('layout', () => {
  it('fits the 18 m reference suit in a cage, with room between cages', () => {
    expect(CAGE_SIZE_M.height).toBeGreaterThan(REFERENCE_HEIGHT_M);
    expect(CRANE_RAIL_HEIGHT_M).toBeGreaterThan(CAGE_SIZE_M.height);
    expect(CAGE_SPACING_M).toBeGreaterThan(CAGE_SIZE_M.width);
    expect(ROW_SPACING_M).toBeGreaterThan(CAGE_SIZE_M.depth);
  });

  describe('toSceneUnits', () => {
    it('converts metres to tenths', () => {
      expect(toSceneUnits(metres(18))).toBeCloseTo(1.8);
    });

    it('takes metres and gives scene units', () => {
      expectTypeOf(toSceneUnits).parameter(0).toEqualTypeOf<Metres>();
      expectTypeOf(toSceneUnits).returns.toEqualTypeOf<SceneUnits>();
    });
  });

  describe('deckExtents', () => {
    it('sizes a full deck of 24 cages as 4 rows of 6', () => {
      const extents = deckExtents(24);

      expect(extents).toMatchObject({ count: 24, rows: 4, columns: HANGAR_ROW_SIZE });
      expect(extents.rowWidth).toBeCloseTo(toSceneUnits(metres(5 * 16 + 14)));
      expect(extents.width).toBeCloseTo(toSceneUnits(metres(5 * 16 + 14 + 24)));
      expect(extents.depth).toBeCloseTo(toSceneUnits(metres(3 * 28 + 12 + 24)));
    });

    it('lists the rows front to back, centred on the origin', () => {
      expect(deckExtents(24).rowZs.map((z) => Number(z.toFixed(2)))).toEqual([
        4.2, 1.4, -1.4, -4.2,
      ]);
    });

    it('narrows a deck with fewer cages than a row', () => {
      expect(deckExtents(3)).toMatchObject({ rows: 1, columns: 3, rowZs: [0] });
    });

    it('keeps one row of floor for an empty deck', () => {
      expect(deckExtents(0)).toMatchObject({ rows: 1, columns: 1 });
    });
  });

  describe('cageSlots', () => {
    it('gives one slot per cage, filling rows of 6 front first, left to right', () => {
      const slots = cageSlots(deckExtents(8));

      expect(slots).toHaveLength(8);
      expect(slots.map(({ column, row }) => [row, column])).toEqual([
        [0, 0],
        [0, 1],
        [0, 2],
        [0, 3],
        [0, 4],
        [0, 5],
        [1, 0],
        [1, 1],
      ]);
    });

    it('spaces the cages evenly, centred, and stands them on the floor', () => {
      const slots = cageSlots(deckExtents(6));

      expect(slots[0].position[0]).toBeCloseTo(
        toSceneUnits(metres(-2.5 * CAGE_SPACING_M)),
      );
      expect(slots[5].position[0]).toBeCloseTo(
        toSceneUnits(metres(2.5 * CAGE_SPACING_M)),
      );
      expect(slots.every(({ position }) => position[1] === 0)).toBe(true);
    });

    it('lines a short last row up under the full rows', () => {
      const slots = cageSlots(deckExtents(8));

      expect(slots[6].position[0]).toBe(slots[0].position[0]);
      expect(slots[6].position[2]).toBeLessThan(slots[0].position[2]);
    });
  });

  describe('sodiumLightPositions', () => {
    it('hangs two lights over the aisle in front of each row', () => {
      const positions = sodiumLightPositions(deckExtents(24));
      const { rowZs } = deckExtents(24);

      expect(positions).toHaveLength(8);
      expect(positions[0][0]).toBeLessThan(0);
      expect(positions[1][0]).toBeGreaterThan(0);
      expect(positions[0][2]).toBeGreaterThan(rowZs[0]);
    });
  });

  describe('deckCameraLayout', () => {
    it('starts within its distance limits, above the deck', () => {
      const { maxDistance, maxPolarAngle, minDistance, position, target } =
        deckCameraLayout(deckExtents(24));
      const distance = Math.hypot(
        position[0] - target[0],
        position[1] - target[1],
        position[2] - target[2],
      );
      const polarAngle = Math.acos((position[1] - target[1]) / distance);

      expect(distance).toBeGreaterThan(minDistance);
      expect(distance).toBeLessThan(maxDistance);
      expect(polarAngle).toBeLessThan(maxPolarAngle);
      expect(maxPolarAngle).toBeLessThan(Math.PI / 2);
    });

    it('stands further back from a bigger deck', () => {
      expect(deckCameraLayout(deckExtents(24)).position[2]).toBeGreaterThan(
        deckCameraLayout(deckExtents(6)).position[2],
      );
    });
  });
});
