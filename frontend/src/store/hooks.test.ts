import { act, renderHook } from '@testing-library/react';
import { describe, expect, it } from 'vitest';

import { stubMatchMedia, stubWebGL2 } from '@/utils/testing';

import { useHangarGate } from './hooks';

describe('store hooks', () => {
  describe('useHangarGate', () => {
    it('opens with WebGL2 and no reduced-motion preference', () => {
      stubWebGL2(true);
      stubMatchMedia(false);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: true });
    });

    it('opens when the browser has no matchMedia (no preference)', () => {
      stubWebGL2(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: true });
    });

    it('shuts for reduced motion', () => {
      stubWebGL2(true);
      stubMatchMedia(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: false, reason: 'reduced-motion' });
    });

    it('shuts without WebGL2, which wins over reduced motion', () => {
      stubWebGL2(false);
      stubMatchMedia(true);

      const { result } = renderHook(() => useHangarGate());

      expect(result.current).toEqual({ isOpen: false, reason: 'no-webgl2' });
    });

    it('probes WebGL2 once, not on every render', () => {
      const { getContext } = stubWebGL2(true);
      stubMatchMedia(false);

      const { rerender } = renderHook(() => useHangarGate());
      rerender();
      rerender();

      expect(getContext).toHaveBeenCalledOnce();
    });

    it('follows the reduced-motion preference as it changes', () => {
      stubWebGL2(true);
      const mediaQueryList = stubMatchMedia(false);
      const { result } = renderHook(() => useHangarGate());

      act(() => mediaQueryList.setMatches(true));
      expect(result.current).toEqual({ isOpen: false, reason: 'reduced-motion' });

      act(() => mediaQueryList.setMatches(false));
      expect(result.current).toEqual({ isOpen: true });
    });

    it('stops listening on unmount', () => {
      stubWebGL2(true);
      const mediaQueryList = stubMatchMedia(false);
      const { unmount } = renderHook(() => useHangarGate());

      unmount();

      expect(mediaQueryList.removeEventListener).toHaveBeenCalledWith(
        'change',
        mediaQueryList.addEventListener.mock.calls[0]?.[1],
      );
    });
  });
});
