import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import { combineReducers } from '@/store/combineReducers';
import type { AppAction } from '@/store/types';

import type {
  CombinedPreferencesStateSlice,
  PreferencesStateSlice,
} from './reducer.types';

/**
 * @description No mode and the `auto` shift until `hydrateMode` and `hydrateShift` load
 * the preferences after mount.
 * @note `index.html` has already applied the stored shift to the page by then, so the
 * colors never flash; only the toggle shows `auto` for that first render. Until the
 * mode lands, `useMode` reads it from the root loader's landing, so the first render
 * already shows the right view.
 */
export const initialPreferencesStateSlice: PreferencesStateSlice = {
  mode: null,
  shift: 'auto',
};

const mode: CombinedPreferencesStateSlice['mode'] = [
  (stateSlice, action) => {
    switch (action.type) {
      case SET_MODE:
        return action.payload.preferences.mode;
      default:
        return stateSlice;
    }
  },
  initialPreferencesStateSlice.mode,
];

const shift: CombinedPreferencesStateSlice['shift'] = [
  (stateSlice, action) => {
    switch (action.type) {
      case SET_SHIFT:
        return action.payload.preferences.shift;
      default:
        return stateSlice;
    }
  },
  initialPreferencesStateSlice.shift,
];

export default combineReducers<PreferencesStateSlice, AppAction>({
  mode,
  shift,
});
