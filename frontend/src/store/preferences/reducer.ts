import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import { combineReducers } from '@/store/combineReducers';
import type { AppAction } from '@/store/types';

import type {
  CombinedPreferencesStateSlice,
  PreferencesStateSlice,
} from './reducer.types';

/**
 * @description `wiki` mode and the `auto` shift until `hydrateMode` and `hydrateShift`
 * read the stored preferences after mount.
 * @note `index.html` has already applied the stored shift to the page by then, so the
 * colors never flash; only the toggle shows `auto` for that first render. The mode has
 * no pre-paint script: the first render is always the wiki view.
 */
export const initialPreferencesStateSlice: PreferencesStateSlice = {
  mode: 'wiki',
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
