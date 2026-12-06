import type { Material } from 'three';

import {
  CRANE_RAIL_HEIGHT_M,
  metres,
  toSceneUnits,
  UNIT_BOX_GEOMETRY,
  type DeckExtents,
} from '@/hangar/utils';

const RAIL_SIZE_M = metres(1.2);
const BRIDGE_DEPTH_M = metres(2.4);
const HOIST_SIZE_M = metres(3);
const CABLE_LENGTH_M = metres(6);
const CABLE_WIDTH_M = metres(0.25);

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
  const rail = toSceneUnits(RAIL_SIZE_M);
  const hoistSize = toSceneUnits(HOIST_SIZE_M);
  const cableLength = toSceneUnits(CABLE_LENGTH_M);
  const cableWidth = toSceneUnits(CABLE_WIDTH_M);
  const railY = toSceneUnits(CRANE_RAIL_HEIGHT_M);
  const railX = width / 2 - rail;
  const bridgeZ = depth / 4;
  const hoistY = railY - rail / 2 - hoistSize / 2;

  return (
    <group name="crane">
      {[-1, 1].map((side) => (
        <mesh
          geometry={UNIT_BOX_GEOMETRY}
          key={`rail-${side}`}
          material={material}
          name={side < 0 ? 'crane-rail-left' : 'crane-rail-right'}
          position={[side * railX, railY, 0]}
          scale={[rail, rail, depth]}
        />
      ))}
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-bridge"
        position={[0, railY + rail, bridgeZ]}
        scale={[railX * 2 + rail, rail, toSceneUnits(BRIDGE_DEPTH_M)]}
      />
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-hoist"
        position={[0, hoistY, bridgeZ]}
        scale={[hoistSize, hoistSize, hoistSize]}
      />
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={material}
        name="crane-cable"
        position={[0, hoistY - hoistSize / 2 - cableLength / 2, bridgeZ]}
        scale={[cableWidth, cableLength, cableWidth]}
      />
    </group>
  );
}
