import type { Material, Vector3Tuple } from 'three';

import type { CageLampStatus } from '@/hangar/types';
import { CAGE_SIZE_M, LAMP_GEOMETRY, metres, toSceneUnits } from '@/hangar/utils';

export type CageLampProps = {
  /** @description The lamp material for `status`, shared by every lamp in that state. */
  material: Material;
  /** @description The centre of its cage's floor, in scene units. */
  position: Vector3Tuple;
  /** @note The suit's slug, which keys its cage and names its mesh. */
  slug: string;
  status: CageLampStatus;
};

/**
 * @description A status lamp on the front of an empty cage's top beam: amber while the
 * suit loads (`pending`), red when it failed to load (`offline`), dim grey when it has no
 * height (`no-data`).
 * @note A `ready` cage has no lamp: its suit standing in it is the signal.
 */
export function CageLamp({ material, position, slug, status }: CageLampProps) {
  const [x, y, z] = position;

  return (
    <mesh
      geometry={LAMP_GEOMETRY}
      material={material}
      name={`cage-lamp-${slug}`}
      position={[
        x,
        y + toSceneUnits(metres(CAGE_SIZE_M.height + 1)),
        z + toSceneUnits(metres(CAGE_SIZE_M.depth / 2)),
      ]}
      userData={{ status }}
    />
  );
}
