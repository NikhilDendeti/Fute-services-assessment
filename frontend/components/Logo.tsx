// Briefline logo. The mark is a geometric "B": two window-frame bowls hanging off a red spine.
// The red spine is the "line" in Briefline: the one approved line every team reads from.
// Geometry is axis-aligned rectangles on a 64 x 64 grid (also used by scripts/make_icons.py).

type Variant = "ink" | "paper" | "tile";

const INK = "#151513";
const PAPER = "#f1eee8";
const RED = "#c8192f";

const BARS = [
  { x: 22, y: 10, w: 20, h: 6 }, // top bar
  { x: 36, y: 10, w: 6, h: 22 }, // top bowl, right side
  { x: 22, y: 29, w: 26, h: 6 }, // middle bar
  { x: 42, y: 32, w: 6, h: 22 }, // bottom bowl, right side
  { x: 22, y: 48, w: 26, h: 6 }, // bottom bar
];
const LINE = { x: 16, y: 10, w: 6, h: 44 }; // the red spine

export function LogoMark({ size = 32, variant = "ink", className = "" }: { size?: number; variant?: Variant; className?: string }) {
  const glyph = variant === "ink" ? INK : PAPER;
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label="Briefline" className={className}>
      {variant === "tile" && <rect width="64" height="64" fill={INK} />}
      {BARS.map((b) => (
        <rect key={`${b.x}-${b.y}`} x={b.x} y={b.y} width={b.w} height={b.h} fill={glyph} />
      ))}
      <rect x={LINE.x} y={LINE.y} width={LINE.w} height={LINE.h} fill={RED} />
    </svg>
  );
}

/** Mark + "Brief" in ink and "line" in red, set in the brand serif. */
export function Wordmark({ size = 24, variant = "ink" }: { size?: number; variant?: "ink" | "paper" }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <LogoMark size={size * 1.25} variant={variant} />
      <span className="display leading-none" style={{ fontSize: size, color: variant === "ink" ? INK : PAPER }}>
        Brief<span style={{ color: RED }}>line</span>
      </span>
    </span>
  );
}
