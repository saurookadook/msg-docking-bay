import type { HangarCage, HangarCageStatus } from '@/hangar';

/** @description A cage holding a suit, `ready` at 18 m unless the overrides say otherwise. */
export function createHangarCageMock(overrides: Partial<HangarCage> = {}): HangarCage {
  return {
    slug: 'rx-78-2-gundam',
    name: 'Gundam',
    modelNumber: 'RX-78-2',
    status: 'ready',
    heightM: 18,
    ...overrides,
  };
}

const MOCK_STATUS_CYCLE: HangarCageStatus[] = [
  'ready',
  'ready',
  'pending',
  'ready',
  'offline',
  'no-data',
];

/**
 * @description A full 24-cage deck: mostly `ready` suits from 12 m to 40 m, with some
 * cages `pending`, `offline` and `no-data` in every row.
 */
export const mockHangarCages: HangarCage[] = Array.from({ length: 24 }, (_, index) => {
  const status = MOCK_STATUS_CYCLE[index % MOCK_STATUS_CYCLE.length];
  return createHangarCageMock({
    slug: `mock-suit-${index + 1}`,
    name: `Mock Suit ${index + 1}`,
    modelNumber: `MS-${String(index + 1).padStart(2, '0')}`,
    status,
    heightM: status === 'ready' ? 12 + ((index * 7) % 29) : undefined,
  });
});

/** @description A small deck: one cage in each state. */
export const mockSmallHangarCages: HangarCage[] = [
  createHangarCageMock(),
  createHangarCageMock({
    slug: 'ms-06-zaku-ii',
    name: 'Zaku II',
    modelNumber: 'MS-06',
    heightM: 17.5,
  }),
  createHangarCageMock({
    slug: 'msm-07-zgok',
    name: "Z'Gok",
    modelNumber: 'MSM-07',
    status: 'pending',
    heightM: undefined,
  }),
  createHangarCageMock({
    slug: 'ms-09-dom',
    name: 'Dom',
    modelNumber: 'MS-09',
    status: 'offline',
    heightM: undefined,
  }),
  createHangarCageMock({
    slug: 'rgm-79-gm',
    name: 'GM',
    modelNumber: 'RGM-79',
    status: 'no-data',
    heightM: undefined,
  }),
];
