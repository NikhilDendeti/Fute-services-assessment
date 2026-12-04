import { ImageResponse } from "next/og";

export const alt = "Briefline: one approved brief, every team aligned";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

const PAPER = "#f1eee8";
const RED = "#c8192f";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", width: "100%", height: "100%", background: "#151513", padding: 72, color: PAPER }}>
        <div style={{ display: "flex", alignItems: "center" }}>
          <svg width="88" height="112" viewBox="12 6 40 52">
            <rect x="22" y="10" width="20" height="6" fill={PAPER} />
            <rect x="36" y="10" width="6" height="22" fill={PAPER} />
            <rect x="22" y="29" width="26" height="6" fill={PAPER} />
            <rect x="42" y="32" width="6" height="22" fill={PAPER} />
            <rect x="22" y="48" width="26" height="6" fill={PAPER} />
            <rect x="16" y="10" width="6" height="44" fill={RED} />
          </svg>
          <div style={{ display: "flex", marginLeft: 28, fontSize: 84, fontWeight: 700, letterSpacing: -2 }}>
            <span>Brief</span>
            <span style={{ color: RED }}>line</span>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ display: "flex", fontSize: 64, lineHeight: 1.1, fontWeight: 700, maxWidth: 940 }}>One approved brief. Every team aligned.</div>
          <div style={{ display: "flex", marginTop: 24, fontSize: 28, color: "#d6cfc5", maxWidth: 900 }}>
            AI finds what changed, with evidence. A reviewer approves. Design, marketing and sales are told what it means for them.
          </div>
        </div>
      </div>
    ),
    { ...size },
  );
}
