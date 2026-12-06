import { useMemo } from 'react';
import type { Material } from 'three';

import {
  CAGE_SIZE_M,
  CATWALK_HEIGHT_M,
  metres,
  toSceneUnits,
  UNIT_BOX_GEOMETRY,
  useInstanceTransforms,
  type DeckExtents,
  type InstanceTransform,
} from '@/hangar/utils';

const WALKWAY_DEPTH_M = metres(2.4);
const WALKWAY_THICKNESS_M = metres(0.4);

export type CatwalksProps = {
  extents: DeckExtents;
  material: Material;
};

/**
 * @description A catwalk along the back of each row at gantry height, joined to the
 * cages' side rails, drawn as a single instanced mesh.
 */
export function Catwalks({ extents, material }: CatwalksProps) {
  const { rowWidth, rowZs } = extents;
  const transforms = useMemo(() => {
    const y = toSceneUnits(CATWALK_HEIGHT_M);
    const zOffset = toSceneUnits(metres(CAGE_SIZE_M.depth / 2 + WALKWAY_DEPTH_M / 2));
    return rowZs.map((z): InstanceTransform => ({
      position: [0, y, z - zOffset],
      scale: [
        rowWidth,
        toSceneUnits(WALKWAY_THICKNESS_M),
        toSceneUnits(WALKWAY_DEPTH_M),
      ],
    }));
  }, [rowWidth, rowZs]);
  const meshRef = useInstanceTransforms(transforms);

  return (
    <instancedMesh
      args={[UNIT_BOX_GEOMETRY, undefined, transforms.length]}
      material={material}
      name="catwalks"
      ref={meshRef}
    />
  );
}
