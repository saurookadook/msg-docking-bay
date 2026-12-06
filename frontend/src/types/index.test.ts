import { describe, expectTypeOf, it } from 'vitest';

import type { AppParams, HangarGateReason } from '.';

describe('AppParams', () => {
  it('names one optional slug param per entity kind', () => {
    expectTypeOf<AppParams>().toEqualTypeOf<{
      characterSlug?: string;
      mechanicalDesignerSlug?: string;
      mobileSuitSlug?: string;
      organizationSlug?: string;
      workSlug?: string;
    }>();
  });
});

describe('HangarGateReason', () => {
  it('names each reason the hangar gate can shut for', () => {
    expectTypeOf<HangarGateReason>().toEqualTypeOf<
      'context-lost' | 'no-webgl2' | 'reduced-motion'
    >();
  });
});
