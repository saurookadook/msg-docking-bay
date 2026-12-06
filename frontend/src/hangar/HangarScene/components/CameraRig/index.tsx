import { OrbitControls, PerspectiveCamera } from '@react-three/drei';

import type { CameraRig as CameraRigLayout } from '@/hangar/utils';

export type CameraRigProps = {
  rig: CameraRigLayout;
};

/**
 * @description The deck's camera and its orbit controls: no damping, no panning, and
 * never below the deck. drei's controls invalidate a `frameloop="demand"` canvas on
 * every change.
 */
export function CameraRig({ rig }: CameraRigProps) {
  const { maxDistance, maxPolarAngle, minDistance, position, target } = rig;

  return (
    <>
      <PerspectiveCamera
        far={maxDistance * 4}
        fov={40}
        makeDefault
        name="deck-camera"
        near={0.1}
        position={position}
      />
      <OrbitControls
        enableDamping={false}
        enablePan={false}
        maxDistance={maxDistance}
        maxPolarAngle={maxPolarAngle}
        minDistance={minDistance}
        target={target}
      />
    </>
  );
}
