import type { Material } from 'three';

import {
  CRANE_RAIL_HEIGHT_M,
  type DeckExtents,
  metres,
  toSceneUnits,
  UNIT_BOX_GEOMETRY,
} from '@/hangar/utils';

const RAIL = toSceneUnits(metres(1.2));
const BRIDGE_DEPTH = toSceneUnits(metres(2.4));
const HOIST_SIZE = toSceneUnits(metres(3));
const CABLE_LENGTH = toSceneUnits(metres(6));
const CABLE_WIDTH = toSceneUnits(metres(0.25));

export type CraneProps = {
  extents: DeckExtents;
  material: Material;
};

/**
 * @description An overhead gantry crane: two rails along the side walls, a bridge
 * spanning them over the front rows, and a hoist hanging from the bridge's middle.
 */
export function Crane({ extents, material }: CraneProps) {
  const { depth, width } = extents;
  const railY = toSceneUnits(CRANE_RAIL_HEIGHT_M);
  const railX = width / 2 - RAIL;
  const bridgeZ = depth / 4;
  const hoistY = railY - RAIL / 2 - HOIST_SIZE / 2;

  return (
    <group name="crane">
      {[-1, 1].map((side) => (
        <mesh
          geometry={UNIT_BOX_GEOMETRY}
          key={`rail-${side}`}
          material={material}
          name={side < 0 ? 'crane-rail-left' : 'crane-rail-right'}
          position={[side * railX, railY, 0]}
          scale={[RAIL, RAIL, depth]}
        />
      ))}
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-bridge"
        position={[0, railY + RAIL, bridgeZ]}
        scale={[railX * 2 + RAIL, RAIL, BRIDGE_DEPTH]}
      />
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-hoist"
        position={[0, hoistY, bridgeZ]}
        scale={[HOIST_SIZE, HOIST_SIZE, HOIST_SIZE]}
      />
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-cable"
        position={[0, hoistY - HOIST_SIZE / 2 - CABLE_LENGTH / 2, bridgeZ]}
        scale={[CABLE_WIDTH, CABLE_LENGTH, CABLE_WIDTH]}
      />
    </group>
  );
}
