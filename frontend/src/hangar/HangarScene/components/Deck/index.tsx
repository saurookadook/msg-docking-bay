import { useMemo } from 'react';
import type { Material } from 'three';

import {
  CAGE_SIZE_M,
  metres,
  toSceneUnits,
  UNIT_BOX_GEOMETRY,
  useInstanceTransforms,
  WALL_HEIGHT_M,
  type DeckExtents,
  type InstanceTransform,
} from '@/hangar/utils';

const FLOOR_THICKNESS_M = metres(1);
const WALL_THICKNESS_M = metres(1.5);
const STRIPE_DEPTH_M = metres(1.6);
const STRIPE_LIFT_M = metres(0.02);
const BAR_PITCH_M = metres(2.4);
const BAR_WIDTH_M = metres(0.7);

export type DeckProps = {
  extents: DeckExtents;
  materials: { floor: Material; hazard: Material; hazardInk: Material; wall: Material };
};

/**
 * @description The deck floor, its back and side walls, and a yellow-and-black hazard
 * stripe painted along the front of each row. The front stays open to the camera.
 */
export function Deck({ extents, materials }: DeckProps) {
  const { depth, rowWidth, rowZs, width } = extents;
  const floorThickness = toSceneUnits(FLOOR_THICKNESS_M);
  const wallHeight = toSceneUnits(WALL_HEIGHT_M);
  const wallThickness = toSceneUnits(WALL_THICKNESS_M);
  const stripeZOffset = toSceneUnits(metres(CAGE_SIZE_M.depth / 2 + 2));

  const strips = useMemo(() => {
    const stripeLift = toSceneUnits(STRIPE_LIFT_M);
    return rowZs.map((z): InstanceTransform => ({
      position: [0, stripeLift, z + stripeZOffset],
      scale: [rowWidth, stripeLift, toSceneUnits(STRIPE_DEPTH_M)],
    }));
  }, [rowWidth, rowZs, stripeZOffset]);
  const bars = useMemo(() => {
    const barPitch = toSceneUnits(BAR_PITCH_M);
    const stripeLift = toSceneUnits(STRIPE_LIFT_M);
    const barCount = Math.floor(rowWidth / barPitch);
    const firstX = -((barCount - 1) * barPitch) / 2;
    return rowZs.flatMap((z) =>
      Array.from({ length: barCount }, (_, index): InstanceTransform => ({
        position: [firstX + index * barPitch, stripeLift * 2, z + stripeZOffset],
        // NOTE: a bar turned 45° spans the strip's depth when it is √2 times as long.
        rotationY: Math.PI / 4,
        scale: [
          toSceneUnits(STRIPE_DEPTH_M) * Math.SQRT2,
          stripeLift,
          toSceneUnits(BAR_WIDTH_M),
        ],
      })),
    );
  }, [rowWidth, rowZs, stripeZOffset]);

  const stripsRef = useInstanceTransforms(strips);
  const barsRef = useInstanceTransforms(bars);

  return (
    <group name="deck">
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={materials.floor}
        name="deck-floor"
        position={[0, -(floorThickness / 2), 0]}
        scale={[width, floorThickness, depth]}
      />
      <mesh
        geometry={UNIT_BOX_GEOMETRY}
        material={materials.wall}
        name="deck-wall-back"
        position={[0, wallHeight / 2, -(depth / 2)]}
        scale={[width, wallHeight, wallThickness]}
      />
      {[-1, 1].map((side) => (
        <mesh
          geometry={UNIT_BOX_GEOMETRY}
          key={`wall-${side}`}
          material={materials.wall}
          name={side < 0 ? 'deck-wall-left' : 'deck-wall-right'}
          position={[(side * width) / 2, wallHeight / 2, 0]}
          scale={[wallThickness, wallHeight, depth]}
        />
      ))}
      <instancedMesh
        args={[UNIT_BOX_GEOMETRY, undefined, strips.length]}
        material={materials.hazard}
        name="hazard-strips"
        ref={stripsRef}
      />
      <instancedMesh
        args={[UNIT_BOX_GEOMETRY, undefined, bars.length]}
        material={materials.hazardInk}
        name="hazard-bars"
        ref={barsRef}
      />
    </group>
  );
}
