import { act, renderHook, waitFor } from '@testing-library/react';
import { Color } from 'three';
import { describe, expect, it, vi } from 'vitest';

import { stubMatchMedia } from '@/utils/testing';

import { DECK_PALETTE_TOKENS, readDeckPalette, useDeckPalette } from './useDeckPalette';

/** @description Makes every token read as `color`, as a browser resolves it. */
function stubComputedColor(color: string) {
  return vi
    .spyOn(window, 'getComputedStyle')
    .mockImplementation(() => ({ color }) as CSSStyleDeclaration);
}

const fallbackPalette = Object.fromEntries(
  Object.entries(DECK_PALETTE_TOKENS).map(([key, { fallback }]) => [
    key,
    new Color(fallback),
  ]),
);

describe('useDeckPalette', () => {
  describe("'readDeckPalette' function", () => {
    it('falls back to the constant colours when the tokens do not resolve', () => {
      // NOTE: jsdom gives back `var(--…)` as written, and loads no stylesheet.
      expect(readDeckPalette()).toEqual(fallbackPalette);
    });

    it('falls back when a read comes back empty', () => {
      stubComputedColor('');

      expect(readDeckPalette()).toEqual(fallbackPalette);
    });

    it('reads each token through a probe as a three.js colour, then removes the probe', () => {
      const getComputedStyle = stubComputedColor('rgb(1, 2, 3)');

      const palette = readDeckPalette();

      expect(Object.keys(palette)).toEqual(Object.keys(DECK_PALETTE_TOKENS));
      for (const color of Object.values(palette)) {
        expect(color).toBeInstanceOf(Color);
        expect(color.getHex()).toBe(0x010203);
      }
      expect(getComputedStyle).toHaveBeenCalledTimes(
        Object.keys(DECK_PALETTE_TOKENS).length,
      );
      expect(getComputedStyle.mock.calls[0][0]).toBeInstanceOf(HTMLSpanElement);
      expect(document.body.querySelector('span')).toBeNull();
    });
  });

  describe('when the shift changes', () => {
    it('re-reads the palette', async () => {
      stubComputedColor('rgb(1, 2, 3)');
      const { result } = renderHook(() => useDeckPalette());
      stubComputedColor('rgb(4, 5, 6)');

      document.documentElement.dataset.shift = 'day';

      await waitFor(() => expect(result.current.steel.getHex()).toBe(0x040506));
    });

    it('keeps the same palette when no colour changed', async () => {
      const getComputedStyle = stubComputedColor('rgb(1, 2, 3)');
      const { result } = renderHook(() => useDeckPalette());
      const firstPalette = result.current;
      getComputedStyle.mockClear();

      document.documentElement.dataset.shift = 'night';

      await waitFor(() => expect(getComputedStyle).toHaveBeenCalled());
      expect(result.current).toBe(firstPalette);
    });
  });

  describe('when the OS colour scheme changes', () => {
    it('re-reads the palette', () => {
      const mediaQueryList = stubMatchMedia(false);
      stubComputedColor('rgb(1, 2, 3)');
      const { result } = renderHook(() => useDeckPalette());
      stubComputedColor('rgb(7, 8, 9)');

      act(() => {
        mediaQueryList.setMatches(true);
      });

      expect(window.matchMedia).toHaveBeenCalledWith('(prefers-color-scheme: dark)');
      expect(result.current.hazard.getHex()).toBe(0x070809);
    });
  });

  describe('when it unmounts', () => {
    it('stops listening to the shift and the OS scheme', async () => {
      const mediaQueryList = stubMatchMedia(false);
      const { unmount } = renderHook(() => useDeckPalette());
      const getComputedStyle = stubComputedColor('rgb(1, 2, 3)');

      unmount();
      document.documentElement.dataset.shift = 'day';
      await Promise.resolve();

      expect(mediaQueryList.removeEventListener).toHaveBeenCalledWith(
        'change',
        mediaQueryList.addEventListener.mock.calls[0][1],
      );
      expect(getComputedStyle).not.toHaveBeenCalled();
    });
  });
});
