import type { Vector3Tuple } from 'three';

import type { DeckPalette } from '@/hangar/types';
import { metres, toSceneUnits } from '@/hangar/utils';

const SODIUM_INTENSITY = 6;
const SODIUM_RANGE_M = metres(60);

export type LightingProps = {
  palette: Pick<DeckPalette, 'floor' | 'sky' | 'sodium'>;
  sodiumPositions: Vector3Tuple[];
};

/**
 * @description Sodium point lights over the aisles, over a hemisphere and ambient fill
 * that keep every surface lit evenly, for a flat, "baked" look. No shadows.
 */
export function Lighting({ palette, sodiumPositions }: LightingProps) {
  return (
    <group name="lighting">
      <hemisphereLight
        args={[palette.sky, palette.floor, 1.4]}
        name="hemisphere-light"
      />
      <ambientLight intensity={0.25} name="ambient-light" />
      {sodiumPositions.map((position, index) => (
        <pointLight
          color={palette.sodium}
          decay={2}
          distance={toSceneUnits(SODIUM_RANGE_M)}
          intensity={SODIUM_INTENSITY}
          key={`sodium-${index}`}
          name={`sodium-light-${index}`}
          position={position}
        />
      ))}
    </group>
  );
}
