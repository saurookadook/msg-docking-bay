import { useThree } from '@react-three/fiber';
import { useLayoutEffect, useRef } from 'react';
import { Object3D, type InstancedMesh, type Vector3Tuple } from 'three';

import type { Nullable } from '@/types';

const UNIT_SCALE: Vector3Tuple = [1, 1, 1];

/** @description Where one instance of an instanced mesh sits, in scene units. */
export type InstanceTransform = {
  position: Vector3Tuple;
  scale?: Vector3Tuple;
  /** @description A turn about the vertical axis, in radians. */
  rotationY?: number;
};

/**
 * @description Writes `transforms` into an instanced mesh's matrices, then asks a
 * `frameloop="demand"` canvas for a frame.
 * @note Pass a memoized array: the matrices are rewritten whenever its identity changes.
 * @returns the ref to put on the `<instancedMesh>`
 */
export function useInstanceTransforms(
  transforms: InstanceTransform[],
): React.RefObject<Nullable<InstancedMesh>> {
  const meshRef = useRef<InstancedMesh>(null);
  const invalidate = useThree((state) => state.invalidate);

  useLayoutEffect(() => {
    const mesh = meshRef.current;
    if (mesh == null) return;
    const dummy = new Object3D();
    for (const [
      index,
      { position, rotationY = 0, scale = UNIT_SCALE },
    ] of transforms.entries()) {
      dummy.position.set(...position);
      dummy.rotation.set(0, rotationY, 0);
      dummy.scale.set(...scale);
      dummy.updateMatrix();
      mesh.setMatrixAt(index, dummy.matrix);
    }
    mesh.instanceMatrix.needsUpdate = true;
    mesh.computeBoundingSphere();
    invalidate();
  }, [invalidate, transforms]);

  return meshRef;
}
