import { render, screen } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import { mockSmallHangarCages } from '@/__mocks__/hangarMocks';
import { stubResizeObserver } from '@/utils/testing';

import { HangarScene } from '.';

function getCanvas(container: HTMLElement): HTMLCanvasElement {
  const canvas = container.querySelector('canvas');
  if (canvas == null) throw new Error('No canvas rendered');
  return canvas;
}

describe('HangarScene', () => {
  beforeEach(() => {
    stubResizeObserver();
  });

  it('renders a canvas inside its wrapper, merging the class name', () => {
    const { container } = render(
      <HangarScene
        cages={mockSmallHangarCages}
        label="Deck"
        className="deck"
        id="hangar"
      />,
    );
    const wrapper = container.querySelector('#hangar');

    expect(wrapper).toHaveClass('hangar-scene', 'deck');
    expect(wrapper).toContainElement(getCanvas(container));
  });

  it('names its canvas as an image', () => {
    const { container } = render(
      <HangarScene cages={mockSmallHangarCages} label="Deck" />,
    );

    expect(screen.getByRole('img', { name: 'Deck' })).toBe(getCanvas(container));
    expect(container.firstElementChild).not.toHaveAttribute('role');
  });

  it('renames its canvas when the label changes', () => {
    const { container, rerender } = render(
      <HangarScene cages={mockSmallHangarCages} label="Deck" />,
    );

    rerender(<HangarScene cages={mockSmallHangarCages} label="Deck 02" />);

    expect(screen.getByRole('img', { name: 'Deck 02' })).toBe(getCanvas(container));
  });

  describe('when the WebGL context is lost', () => {
    it("calls 'onContextLost'", () => {
      const onContextLost = vi.fn();
      const { container } = render(
        <HangarScene
          cages={mockSmallHangarCages}
          label="Deck"
          onContextLost={onContextLost}
        />,
      );

      getCanvas(container).dispatchEvent(new Event('webglcontextlost'));

      expect(onContextLost).toHaveBeenCalledOnce();
    });

    it("does nothing without 'onContextLost'", () => {
      const { container } = render(
        <HangarScene cages={mockSmallHangarCages} label="Deck" />,
      );

      expect(() =>
        getCanvas(container).dispatchEvent(new Event('webglcontextlost')),
      ).not.toThrow();
    });

    it('ignores a context lost after the scene left the page, as on unmount', () => {
      const onContextLost = vi.fn();
      const { container } = render(
        <HangarScene
          cages={mockSmallHangarCages}
          label="Deck"
          onContextLost={onContextLost}
        />,
      );
      const canvas = getCanvas(container);

      container.remove();
      canvas.dispatchEvent(new Event('webglcontextlost'));

      expect(onContextLost).not.toHaveBeenCalled();
    });

    it('stops listening once unmounted', () => {
      const onContextLost = vi.fn();
      const { container, unmount } = render(
        <HangarScene
          cages={mockSmallHangarCages}
          label="Deck"
          onContextLost={onContextLost}
        />,
      );
      const canvas = getCanvas(container);

      unmount();
      canvas.dispatchEvent(new Event('webglcontextlost'));

      expect(onContextLost).not.toHaveBeenCalled();
    });
  });
});
