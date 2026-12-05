import { describe, expect, it } from 'vitest';

import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';

import preferencesReducer, { initialPreferencesStateSlice } from './reducer';

describe('preferencesReducer', () => {
  it('starts in wiki mode on the auto shift', () => {
    expect(initialPreferencesStateSlice).toEqual({ mode: 'wiki', shift: 'auto' });
  });

  it('records the mode it is given', () => {
    expect(
      preferencesReducer(initialPreferencesStateSlice, {
        type: SET_MODE,
        payload: { preferences: { mode: 'hangar' } },
      }),
    ).toEqual({ mode: 'hangar', shift: 'auto' });
  });

  it('records the shift it is given', () => {
    expect(
      preferencesReducer(initialPreferencesStateSlice, {
        type: SET_SHIFT,
        payload: { preferences: { shift: 'night' } },
      }),
    ).toEqual({ mode: 'wiki', shift: 'night' });
  });
});
