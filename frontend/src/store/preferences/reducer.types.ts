import type { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import type { CombinedReducer } from '@/store/combineReducers';
import type { AppAction } from '@/store/types';
import type { Mode, Shift } from '@/types';

export type PreferencesStateSlice = {
  mode: Mode;
  shift: Shift;
};

export type PreferencesAction =
  | {
      type: typeof SET_MODE;
      payload: { preferences: { mode: Mode } };
    }
  | {
      type: typeof SET_SHIFT;
      payload: { preferences: { shift: Shift } };
    };

export type CombinedPreferencesStateSlice = CombinedReducer<
  PreferencesStateSlice,
  AppAction
>;
