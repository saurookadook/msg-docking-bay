import { useMemo } from 'react';
import type { Material } from 'three';

import {
  CAGE_FRAME_GEOMETRY,
  type CageSlot,
  type InstanceTransform,
  useInstanceTransforms,
} from '@/hangar/utils';

export type CagesProps = {
  slots: CageSlot[];
  material: Material;
};

/** @description One maintenance cage frame per slot, drawn as a single instanced mesh. */
export function Cages({ material, slots }: CagesProps) {
  const transforms = useMemo(
    () => slots.map(({ position }): InstanceTransform => ({ position })),
    [slots],
  );
  const meshRef = useInstanceTransforms(transforms);

  return (
    <instancedMesh
      args={[CAGE_FRAME_GEOMETRY, undefined, transforms.length]}
      material={material}
      name="cage-frames"
      ref={meshRef}
    />
  );
}
