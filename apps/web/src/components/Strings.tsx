"use client";

import { type PointerEvent, useEffect, useRef } from "react";

const WIDTH = 1000;
const HEIGHT = 600;
const STEPS = 60;

/** Three instruments with seven strings each. */
const STRINGS = [0, 1, 2].flatMap((group) =>
  Array.from({ length: 7 }, (_, i) => ({
    left: HEIGHT * (0.3 + group * 0.225) + i * 9,
    right: HEIGHT * (0.12 + group * 0.225) + i * 12,
    swing: (group === 1 ? 22 : 10) * (1 - i * 0.1),
    phase: i * 0.5 + group,
    thickness: 1.6 + i * 0.35,
  })),
);

type StringShape = (typeof STRINGS)[number];

const heightAt = ({ left, right }: StringShape, across: number) => left + (right - left) * across;

function drawn(string: StringShape, swing: number, phase: number): string {
  const points = Array.from({ length: STEPS + 1 }, (_, step) => {
    const across = step / STEPS;
    const wave = Math.sin(Math.PI * across) * swing * Math.sin(across * 22 + phase);
    return `${(across * WIDTH).toFixed(1)} ${(heightAt(string, across) + wave).toFixed(1)}`;
  });
  return `M${points.join("L")}`;
}

/** The strings behind a music poster. Moving across them plucks them. */
export function Strings({ className }: { className?: string }) {
  const paths = useRef<(SVGPathElement | null)[]>([]);
  const energy = useRef(STRINGS.map(() => 0));
  const phases = useRef(STRINGS.map(({ phase }) => phase));
  const lastY = useRef<number | null>(null);
  const frame = useRef(0);

  useEffect(() => () => cancelAnimationFrame(frame.current), []);

  function vibrate() {
    let isMoving = false;
    STRINGS.forEach((string, i) => {
      const left = (energy.current[i] ?? 0) * 0.965;
      energy.current[i] = left > 0.01 ? left : 0;
      phases.current[i] = (phases.current[i] ?? 0) + left * 0.6;
      const swing = string.swing + left * 14;
      paths.current[i]?.setAttribute("d", drawn(string, swing, phases.current[i] ?? 0));
      isMoving ||= left > 0.01;
    });
    // Nothing runs while the strings are still.
    frame.current = isMoving ? requestAnimationFrame(vibrate) : 0;
  }

  function pluck({ clientX, clientY, currentTarget }: PointerEvent<SVGSVGElement>) {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const box = currentTarget.getBoundingClientRect();
    const across = (clientX - box.left) / box.width;
    const y = ((clientY - box.top) / box.height) * HEIGHT;
    const before = lastY.current ?? y;
    STRINGS.forEach((string, i) => {
      const height = heightAt(string, across);
      if ((height - before) * (height - y) < 0) energy.current[i] = 1;
    });
    lastY.current = y;
    if (!frame.current && energy.current.some(Boolean))
      frame.current = requestAnimationFrame(vibrate);
  }

  return (
    <svg
      viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
      preserveAspectRatio="none"
      aria-hidden
      className={className}
      onPointerMove={pluck}
      onPointerLeave={() => {
        lastY.current = null;
      }}
    >
      {/* Only a filled area notices the pointer between the strings. */}
      <rect width={WIDTH} height={HEIGHT} fill="transparent" />
      {STRINGS.map((string, i) => (
        <path
          key={i}
          ref={(path) => {
            paths.current[i] = path;
          }}
          d={drawn(string, string.swing, string.phase)}
          fill="none"
          stroke="currentColor"
          strokeWidth={string.thickness}
          vectorEffect="non-scaling-stroke"
        />
      ))}
    </svg>
  );
}
