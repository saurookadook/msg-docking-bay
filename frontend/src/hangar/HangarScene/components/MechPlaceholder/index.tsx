import type { Material, Vector3Tuple } from 'three';

import type { Metres } from '@/hangar/types';
import { toSceneUnits, UNIT_BOX_GEOMETRY } from '@/hangar/utils';

export type MechPlaceholderProps = {
  heightM: Metres;
  material: Material;
  /** @description The centre of its cage's floor, in scene units. */
  position: Vector3Tuple;
  /** @note The suit's slug, which keys its cage and names its mesh. */
  slug: string;
};

/**
 * @description A box standing in a cage at the suit's real height, until F8's procedural
 * mechs replace it. Every placeholder shares one geometry and one material.
 */
export function MechPlaceholder({
  heightM,
  material,
  position,
  slug,
}: MechPlaceholderProps) {
  const height = toSceneUnits(heightM);
  const [x, y, z] = position;

  return (
    <mesh
      geometry={UNIT_BOX_GEOMETRY}
      material={material}
      name={`mech-placeholder-${slug}`}
      position={[x, y + height / 2, z]}
      scale={[height * 0.4, height, height * 0.25]}
    />
  );
}
