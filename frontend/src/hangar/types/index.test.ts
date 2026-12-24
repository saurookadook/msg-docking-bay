import { describe, expectTypeOf, it } from 'vitest';

import type { Metres, ReadyHangarCage, SceneUnits } from '.';

describe('Metres', () => {
  it('reads as a number, but takes no plain number or scene-unit length', () => {
    expectTypeOf<Metres>().toExtend<number>();
    expectTypeOf<number>().not.toExtend<Metres>();
    expectTypeOf<SceneUnits>().not.toExtend<Metres>();
  });
});

describe('SceneUnits', () => {
  it('reads as a number, but takes no plain number or length in metres', () => {
    expectTypeOf<SceneUnits>().toExtend<number>();
    expectTypeOf<number>().not.toExtend<SceneUnits>();
    expectTypeOf<Metres>().not.toExtend<SceneUnits>();
  });
});

describe('ReadyHangarCage', () => {
  it('holds its height in metres', () => {
    expectTypeOf<ReadyHangarCage['heightM']>().toEqualTypeOf<Metres>();
  });
});
