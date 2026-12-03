/**
 * Regulation-era timeline content: one entry per rule era, each with a
 * plain-language blurb and params for an abstract, original side-view car
 * silhouette (no liveries, no logos -- just shape). Shapes are built
 * geometrically from these params, not traced from any photo.
 */
const ERAS = [
  {
    year: 2011,
    label: "2011",
    title: "DRS and high-wear tires",
    text: "A flap drivers could open on straights (DRS) made passing easier, while tires designed to wear out fast forced more pit stops and varied strategy.",
    car: { noseH: 8, noseLen: 34, bodyW: 46, rearWingH: 30, rearWingW: 22, frontWingW: 30, tireR: 9 },
  },
  {
    year: 2014,
    label: "2014",
    title: "Hybrid turbo engines",
    text: "Cars switched to 1.6-litre turbo engines paired with hybrid electric systems, trading some outright power for far better fuel efficiency.",
    car: { noseH: 2, noseLen: 40, bodyW: 46, rearWingH: 26, rearWingW: 24, frontWingW: 32, tireR: 9 },
  },
  {
    year: 2017,
    label: "2017",
    title: "Wider, faster cars",
    text: "Wider bodies, bigger wings, and fatter tires added huge amounts of downforce and grip, making cars dramatically faster through corners.",
    car: { noseH: 10, noseLen: 32, bodyW: 58, rearWingH: 32, rearWingW: 30, frontWingW: 40, tireR: 11 },
  },
  {
    year: 2022,
    label: "2022",
    title: "Ground-effect cars",
    text: "A return to shaped underfloor tunnels (ground effect) let cars generate grip without relying as much on wings, meant to let cars follow each other more closely.",
    car: { noseH: 6, noseLen: 36, bodyW: 50, rearWingH: 34, rearWingW: 26, frontWingW: 34, tireR: 10 },
  },
  {
    year: 2026,
    label: "2026",
    title: "Smaller, electric-leaning cars",
    text: "Cars shrink and lighten, front and rear wings can now change shape on track (active aero), and DRS is replaced by an electric Overtake Mode. Power is split almost evenly between the combustion engine and an electric motor, running on 100% sustainable fuel -- changes the FIA has tied directly to its goal of Net Zero carbon by 2030.",
    car: { noseH: 4, noseLen: 30, bodyW: 42, rearWingH: 22, rearWingW: 20, frontWingW: 26, tireR: 8 },
  },
];

/** Build an abstract side-view car silhouette SVG string from era params. */
function carSilhouette(p, color) {
  const groundY = 90;
  const noseX = 10;
  const tailX = 190;
  const bodyTop = groundY - p.bodyW * 0.9;
  const noseY = groundY - p.noseH - p.bodyW * 0.5;
  const cockpitX = noseX + p.noseLen + 30;

  return `
  <svg viewBox="0 0 200 100" class="era-car" aria-hidden="true">
    <g fill="none" stroke="${color}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round">
      <line x1="2" y1="${groundY}" x2="198" y2="${groundY}" stroke-width="1.2" stroke-dasharray="2,3" opacity="0.4"/>
      <!-- rear wing -->
      <line x1="${tailX - 4}" y1="${groundY - p.rearWingH}" x2="${tailX - 4}" y2="${groundY - p.bodyW * 0.55}" />
      <rect x="${tailX - 4 - p.rearWingW / 2}" y="${groundY - p.rearWingH - 6}" width="${p.rearWingW}" height="6" rx="1.5" fill="${color}" stroke="none"/>
      <!-- body -->
      <path d="M ${noseX} ${noseY}
               L ${noseX + p.noseLen} ${groundY - p.bodyW * 0.4}
               Q ${cockpitX} ${bodyTop} ${cockpitX + 20} ${bodyTop}
               L ${tailX - 10} ${groundY - p.bodyW * 0.55}
               L ${tailX} ${groundY - p.bodyW * 0.45}
               L ${tailX} ${groundY - p.tireR * 1.6}
               L ${noseX + p.noseLen} ${groundY - p.tireR * 1.6}
               Z" fill="${color}" opacity="0.92" stroke="none"/>
      <!-- cockpit halo -->
      <path d="M ${cockpitX - 2} ${bodyTop} Q ${cockpitX + 10} ${bodyTop - 10} ${cockpitX + 22} ${bodyTop}" stroke="${color}" fill="none"/>
      <!-- front wing -->
      <rect x="${noseX - p.frontWingW / 2 + 6}" y="${groundY - 7}" width="${p.frontWingW}" height="5" rx="1.5" fill="${color}" stroke="none"/>
    </g>
    <g fill="none" stroke="${color}" stroke-width="2.4">
      <circle cx="${noseX + p.noseLen + 6}" cy="${groundY - p.tireR}" r="${p.tireR}"/>
      <circle cx="${tailX - 12}" cy="${groundY - p.tireR}" r="${p.tireR}"/>
    </g>
  </svg>`;
}
