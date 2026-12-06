import { describe, expect, it, vi } from 'vitest';

import { HANGAR_NOTICE_SS_KEY, MODE_LS_KEY, SHIFT_LS_KEY } from '@/constants';
import { SET_MODE, SET_SHIFT } from '@/store/actionTypes';
import { pageReload } from '@/utils';

import {
  dropHangarMode,
  hydrateMode,
  hydrateShift,
  setMode,
  setShift,
} from './actions';

describe('preferences actions', () => {
  describe('setMode', () => {
    it('stores and dispatches the mode', () => {
      const dispatch = vi.fn();

      setMode({ dispatch, mode: 'hangar' });

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"hangar"');
      expect(dispatch).toHaveBeenCalledWith({
        type: SET_MODE,
        payload: { preferences: { mode: 'hangar' } },
      });
    });
  });

  describe('dropHangarMode', () => {
    it('stores and dispatches wiki, stores the reason, then reloads', () => {
      const reload = vi.spyOn(pageReload, 'reload').mockImplementation(() => {});
      const dispatch = vi.fn();

      dropHangarMode({ dispatch, reason: 'context-lost' });

      expect(localStorage.getItem(MODE_LS_KEY)).toBe('"wiki"');
      expect(sessionStorage.getItem(HANGAR_NOTICE_SS_KEY)).toBe('"context-lost"');
      expect(dispatch).toHaveBeenCalledWith({
        type: SET_MODE,
        payload: { preferences: { mode: 'wiki' } },
      });
      expect(reload).toHaveBeenCalledOnce();
    });
  });

  describe('hydrateMode', () => {
    it('dispatches the stored mode without writing storage', () => {
      localStorage.setItem(MODE_LS_KEY, JSON.stringify('hangar'));
      const setItem = vi.spyOn(Storage.prototype, 'setItem');
      const dispatch = vi.fn();

      hydrateMode({ dispatch });

      expect(setItem).not.toHaveBeenCalled();
      expect(dispatch).toHaveBeenCalledWith({
        type: SET_MODE,
        payload: { preferences: { mode: 'hangar' } },
      });
    });

    it('dispatches wiki when no mode is stored', () => {
      const dispatch = vi.fn();

      hydrateMode({ dispatch });

      expect(dispatch).toHaveBeenCalledWith({
        type: SET_MODE,
        payload: { preferences: { mode: 'wiki' } },
      });
    });
  });

  describe('setShift', () => {
    it('applies, stores and dispatches the shift', () => {
      const dispatch = vi.fn();

      setShift({ dispatch, shift: 'day' });

      expect(document.documentElement).toHaveAttribute('data-shift', 'day');
      expect(localStorage.getItem(SHIFT_LS_KEY)).toBe('"day"');
      expect(dispatch).toHaveBeenCalledWith({
        type: SET_SHIFT,
        payload: { preferences: { shift: 'day' } },
      });
    });
  });

  describe('hydrateShift', () => {
    it('dispatches and applies the stored shift without writing storage', () => {
      localStorage.setItem(SHIFT_LS_KEY, JSON.stringify('night'));
      const setItem = vi.spyOn(Storage.prototype, 'setItem');
      const dispatch = vi.fn();

      hydrateShift({ dispatch });

      expect(document.documentElement).toHaveAttribute('data-shift', 'night');
      expect(setItem).not.toHaveBeenCalled();
      expect(dispatch).toHaveBeenCalledWith({
        type: SET_SHIFT,
        payload: { preferences: { shift: 'night' } },
      });
    });
  });
});
