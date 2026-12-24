import { Canvas } from '@react-three/fiber';
import classNames from 'classnames';
import { useCallback } from 'react';

import type { HangarCage } from '@/hangar/types';
import { useDeckPalette } from '@/hangar/utils';
import type { Nullable } from '@/types';

import { HangarSet } from './components';

import './styles.css';

export type HangarSceneProps = Omit<
  React.HTMLAttributes<HTMLDivElement>,
  'aria-label' | 'role'
> & {
  cages: HangarCage[];
  /** @description The scene's name as an image to assistive technology. */
  label: string;
  /** @description Called when the browser takes the canvas's WebGL context away. */
  onContextLost: () => void;
};

/**
 * @description The hangar deck in 3D: one cage per entry in `cages`, in rows of six, under
 * an orbiting camera. It renders on demand, so a still deck costs no frames. Its canvas is
 * an image named `label` to assistive technology.
 * @note Takes props only: nothing inside the canvas reads the store or the router.
 */
export function HangarScene({
  cages,
  className,
  label,
  onContextLost,
  ...props
}: HangarSceneProps) {
  const palette = useDeckPalette();

  // NOTE: R3F renders the canvas itself and puts `Canvas`'s HTML props on its own
  // wrapper, so the role and name go on through the ref R3F hands the canvas to.
  const nameCanvas = useCallback(
    (canvas: Nullable<HTMLCanvasElement>) => {
      if (canvas == null) return;
      canvas.setAttribute('role', 'img');
      canvas.setAttribute('aria-label', label);
    },
    [label],
  );

  // NOTE: a ref callback listens from the commit that mounts the wrapper, as R3F makes
  // the context; an effect would leave a gap between the two.
  const listenForContextLoss = useCallback(
    (wrapper: HTMLDivElement) => {
      function handleContextLost() {
        // NOTE: leaving the page tears the canvas down, and R3F then forces its context
        // lost while this listener may still be attached. A scene already out of the
        // page has lost nothing the visitor can see.
        if (!wrapper.isConnected) return;
        onContextLost();
      }
      // NOTE: `webglcontextlost` does not bubble, so the wrapper listens in the capture
      // phase for the event on the canvas R3F renders inside it.
      wrapper.addEventListener('webglcontextlost', handleContextLost, {
        capture: true,
      });
      return () => {
        wrapper.removeEventListener('webglcontextlost', handleContextLost, {
          capture: true,
        });
      };
    },
    [onContextLost],
  );

  return (
    <div
      className={classNames('hangar-scene', className)}
      ref={listenForContextLoss}
      {...props}
    >
      <Canvas dpr={[1, 2]} frameloop="demand" ref={nameCanvas}>
        <HangarSet cages={cages} palette={palette} />
      </Canvas>
    </div>
  );
}
