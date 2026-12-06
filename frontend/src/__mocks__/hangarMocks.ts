import type {
  CageLampStatus,
  HangarCage,
  HangarCageStatus,
  HangarCageSuit,
  LitHangarCage,
  ReadyHangarCage,
} from '@/hangar';
import { metres } from '@/hangar/utils';

import { createSuitHeightMock } from './hangarDeckMocks';

const MOCK_CAGE_SUIT: HangarCageSuit = {
  slug: 'rx-78-2-gundam',
  name: 'Gundam',
  modelNumber: 'RX-78-2',
};

/** @description A cage holding a suit, `ready` at 18 m unless the overrides say otherwise. */
export function createHangarCageMock(
  overrides: Partial<ReadyHangarCage> = {},
): ReadyHangarCage {
  return { ...MOCK_CAGE_SUIT, status: 'ready', heightM: metres(18), ...overrides };
}

/** @description A cage whose lamp shows `status`, with no suit standing in it. */
export function createLitCageMock({
  status,
  ...overrides
}: Partial<HangarCageSuit> & { status: CageLampStatus }): LitHangarCage {
  return { ...MOCK_CAGE_SUIT, ...overrides, status };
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
  const suit: HangarCageSuit = {
    slug: `mock-suit-${index + 1}`,
    name: `Mock Suit ${index + 1}`,
    modelNumber: `MS-${String(index + 1).padStart(2, '0')}`,
  };
  return status === 'ready'
    ? createHangarCageMock({ ...suit, heightM: metres(createSuitHeightMock(index)) })
    : createLitCageMock({ ...suit, status });
});

/** @description A small deck: one cage in each state. */
export const mockSmallHangarCages: HangarCage[] = [
  createHangarCageMock(),
  createHangarCageMock({
    slug: 'ms-06-zaku-ii',
    name: 'Zaku II',
    modelNumber: 'MS-06',
    heightM: metres(17.5),
  }),
  createLitCageMock({
    slug: 'msm-07-zgok',
    name: "Z'Gok",
    modelNumber: 'MSM-07',
    status: 'pending',
  }),
  createLitCageMock({
    slug: 'ms-09-dom',
    name: 'Dom',
    modelNumber: 'MS-09',
    status: 'offline',
  }),
  createLitCageMock({
    slug: 'rgm-79-gm',
    name: 'GM',
    modelNumber: 'RGM-79',
    status: 'no-data',
  }),
];
