import { Canvas } from '@react-three/fiber';
import classNames from 'classnames';
import { useEffect, useRef } from 'react';

import type { HangarCage } from '@/hangar/types';
import { useDeckPalette } from '@/hangar/utils';

import { HangarSet } from './components';

import './styles.css';

export type HangarSceneProps = React.HTMLAttributes<HTMLDivElement> & {
  cages: HangarCage[];
  /** @description Called when the browser takes the canvas's WebGL context away. */
  onContextLost?: () => void;
};

/**
 * @description The hangar deck in 3D: one cage per entry in `cages`, in rows of six, under
 * an orbiting camera. It renders on demand, so a still deck costs no frames.
 * @note Takes props only: nothing inside the canvas reads the store or the router.
 */
export function HangarScene({
  cages,
  className,
  onContextLost,
  ...props
}: HangarSceneProps) {
  const palette = useDeckPalette();
  const wrapperRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const wrapper = wrapperRef.current;
    if (wrapper == null || onContextLost == null) return;
    function handleContextLost() {
      // NOTE: leaving the page tears the canvas down, and R3F then forces its context
      // lost while this listener may still be attached. A scene already out of the
      // page has lost nothing the visitor can see.
      if (!wrapper?.isConnected) return;
      onContextLost?.();
    }
    // NOTE: `webglcontextlost` does not bubble, so the wrapper listens in the capture
    // phase for the event on the canvas R3F renders inside it.
    wrapper.addEventListener('webglcontextlost', handleContextLost, { capture: true });
    return () => {
      wrapper.removeEventListener('webglcontextlost', handleContextLost, {
        capture: true,
      });
    };
  }, [onContextLost]);

  return (
    <div className={classNames('hangar-scene', className)} ref={wrapperRef} {...props}>
      <Canvas dpr={[1, 2]} frameloop="demand">
        <HangarSet cages={cages} palette={palette} />
      </Canvas>
    </div>
  );
}
