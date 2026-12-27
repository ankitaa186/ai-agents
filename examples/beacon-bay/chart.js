/* Artwork in 1400 × 900 chart coordinates. Controls share the same anchor points. */
const Chart = (() => {
  "use strict";
  const points = { home: [330, 505], a: [560, 250], b: [1040, 320], c: [835, 595] };
  const sea = document.querySelector("#sea");
  let seed = 421;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;

  // Subdivide each headland at several scales to give the rocks a broken edge.
  function coastline(vertices, roughness) {
    const path = [];
    function segment([x, y], [u, v]) {
      if (Math.hypot(u - x, v - y) < 8) {
        path.push([Math.round(x), Math.round(y)]);
        return;
      }
      const bend = (random() - .5) * roughness;
      const mid = [(x + u) / 2 + (v - y) * bend, (y + v) / 2 - (u - x) * bend];
      segment([x, y], mid);
      segment(mid, [u, v]);
    }
    vertices.forEach((p, i) => segment(p, vertices[(i + 1) % vertices.length]));
    return "M" + path.join(" ") + "Z";
  }

  const land = [
    [[-80,205],[56,249],[91,293],[164,311],[142,340],[175,376],[222,391],
     [205,427],[232,466],[298,491],[291,519],[225,542],[204,583],[169,574],
     [118,624],[139,678],[73,712],[47,766],[-80,790]],
    [[510,-80],[595,24],[621,65],[705,85],[742,137],[786,146],[825,109],
     [887,105],[944,60],[1030,35],[1090,-80]],
    [[1480,112],[1360,166],[1321,218],[1263,225],[1239,279],[1190,320],
     [1212,345],[1281,338],[1294,388],[1358,425],[1332,492],[1401,533],[1480,529]],
    [[410,965],[540,816],[600,817],[669,772],[735,780],[818,731],[867,763],
     [932,768],[984,822],[1029,826],[1068,891],[1124,966]],
    [[401,234],[438,198],[474,187],[491,211],[462,246],[417,255]],
    [[1083,497],[1092,455],[1135,432],[1172,452],[1157,483],[1119,482]],
    [[1040,531],[1057,496],[1075,510],[1063,537]],
    [[957,679],[990,652],[1004,662],[995,695],[962,699]],
    [[149,660],[169,636],[203,632],[185,666],[151,675]],
    [[303,408],[320,394],[332,404],[325,421],[309,420]],
    [[485,265],[500,249],[507,261],[495,274]],
    [[893,143],[923,131],[937,142],[910,159]]
  ];

  let art = `<defs>
    <radialGradient id="water" cx="50%" cy="46%" r="68%">
      <stop stop-color="#104158"/><stop offset=".6" stop-color="#0a2c41"/><stop offset="1" stop-color="#051828"/>
    </radialGradient>
    <linearGradient id="rock" x2=".3" y2="1">
      <stop stop-color="#287079"/><stop offset="1" stop-color="#174951"/>
    </linearGradient>
    <pattern id="grid" width="140" height="112.5" patternUnits="userSpaceOnUse">
      <path d="M140 0H0V112.5" stroke="#95dfe9" opacity=".16" fill="none"/>
      <path d="M0 6V0H6M134 0h6v6M0 106.5v6h6M134 112.5h6v-6" fill="none" stroke="#9ae9eb" opacity=".32"/>
    </pattern>
    <pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse">
      <path d="M-2 2L2-2M0 6L6 0M4 8L8 4" stroke="#8bddbf" stroke-width=".65" opacity=".28"/>
    </pattern>
  </defs>
  <rect width="1400" height="900" fill="url(#water)"/>
  <rect width="1400" height="900" fill="url(#grid)"/>`;

  // Fine depth soundings, wavelets, and intersecting rhumb lines.
  art += '<g stroke="#85c4ce" stroke-width=".8" opacity=".12">';
  for (let i = 0; i < 12; i++) {
    art += `<path d="M-1100 700H3500" transform="rotate(${i * 15} 1225 700)"/>`;
  }
  art += '</g><g fill="#8cc2c9" opacity=".39" font-family="monospace" font-size="11">';
  for (let i = 0; i < 78; i++) {
    const x = Math.round((i % 13 + .2 + random() * .6) * 108);
    const y = Math.round((Math.floor(i / 13) + .15 + random() * .7) * 150);
    if (i % 3) art += `<text x="${x}" y="${y}">${Math.floor(random() * 43 + 5)}<tspan dy="3" font-size="8">${i%9}</tspan></text>`;
    else art += `<path d="M${x} ${y}q4 -4 8 0t8 0t8 0m-19 5q4 -4 8 0t8 0" stroke="#60b5bf" fill="none"/>`;
  }
  art += "</g>";

  const shapes = land.map((vertices, i) => {
    const coast = coastline(vertices, .42);
    const shelf = coastline(vertices, .15);
    const large = i < 4;
    const width = large ? 160 : i < 8 ? 84 : 34;
    art += `<defs><path id="s${i}" d="${shelf}"/><path id="r${i}" d="${coast}"/>
      <clipPath id="clip${i}"><use href="#r${i}"/></clipPath></defs>
      <g fill="none" stroke-linejoin="round">
        <use href="#s${i}" stroke="#469eaa" stroke-width="${width}" opacity=".08"/>
        <use href="#s${i}" stroke="#54a7ad" stroke-width="${width * .56}" opacity=".12"/>
        <use href="#r${i}" stroke="#5bc4bd" stroke-width="${width * .22}" opacity=".17"/>
      </g>`;
    return { vertices, width };
  });
  shapes.forEach(({vertices, width}, i) => {
    // Draw nested bathymetric contours with rounded joins.
    const [cx, cy] = [0, 1].map(k => vertices.reduce((n, p) => n + p[k], 0) / vertices.length);
    for (const scale of [1.25, 1.54, 1.85]) {
      const contour = vertices.map(([x, y]) => {
        const size = Math.hypot(x - cx, y - cy);
        const offset = (scale - 1) * width * .86 + size;
        return [Math.round(cx + (x - cx) * offset / size), Math.round(cy + (y - cy) * offset / size)];
      });
      const mid = (a,b) => a.map((v,k) => (v + b[k]) / 2);
      let d = "M" + mid(contour.at(-1), contour[0]);
      contour.forEach((p, n) => { d += "Q" + p + " " + mid(p, contour[(n+1)%contour.length]); });
      art += `<path d="${d}Z" fill="none" stroke="#74c9cd" opacity=".36" stroke-width="1.2" stroke-dasharray="${scale === 1.54 ? "1 5" : "0"}" stroke-linecap="round"/>`;
    }
  });

  land.forEach((vertices, i) => {
    art += `<use href="#r${i}" fill="url(#rock)" stroke="#9ad8c2" stroke-width="2.1" stroke-linejoin="round"/>
      <g clip-path="url(#clip${i})" stroke-linejoin="round">
        <use href="#r${i}" fill="url(#hatch)" stroke="#84c7ac" stroke-width="12" opacity=".45"/>
        <use href="#s${i}" fill="none" stroke="#092e38" stroke-width="32" opacity=".26"/>
        <use href="#r${i}" fill="none" stroke="#ace3c0" stroke-width="3" opacity=".82"/>
      </g>`;
    if (i >= 4) return;
    const xs = vertices.map(p => p[0]), ys = vertices.map(p => p[1]);
    art += `<g clip-path="url(#clip${i})" stroke="#84bbb0" opacity=".46" fill="none">`;
    for (let k = 0; k < 70; k++) {
      const x = Math.round(Math.min(...xs) + random() * (Math.max(...xs)-Math.min(...xs)));
      const y = Math.round(Math.min(...ys) + random() * (Math.max(...ys)-Math.min(...ys)));
      art += `<path d="M${x} ${y}l8 -11 7 11m-7 -11v10m4 -5 5 -7 10 13"/>`;
    }
    art += "</g>";
  });

  art += '<g fill="none" stroke="#96d5d0" stroke-width="1.4" stroke-dasharray="5 7" opacity=".64">';
  Object.keys(points).forEach((at, i, all) => {
    for (const to of all.slice(i + 1)) {
      const tidal = window.Beacon.cost({ at, mission: "tide" }, to) === 2;
      art += `<path class="${tidal ? "tidal" : ""}" d="M${points[at]}L${points[to]}"/>`;
    }
  });
  art += '</g><g stroke="#abdbce" opacity=".45">';
  for (let i = 0; i <= 140; i++) {
    const len = i % 14 === 0 ? 14 : i % 7 === 0 ? 9 : 4;
    art += `<path d="M${i*10} 0v${len}M${i*10} 900v-${len}"/>`;
    if (i <= 90) art += `<path d="M0 ${i*10}h${len}M1400 ${i*10}h-${len}"/>`;
  }
  sea.innerHTML = art + '</g><g id="wake"></g>';

  let rose = '<svg viewBox="-80 -80 160 160" fill="none" stroke="currentColor"><circle r="53"/><circle r="47"/><circle r="34"/>';
  for (let i = 0; i < 72; i++) rose += `<path transform="rotate(${i * 5})" d="M0 -47v${i%3 === 0 ? -6 : -3}"/>`;
  for (let i = 0; i < 8; i++) {
    const tip = i % 2 ? 36 : 60;
    rose += `<g transform="rotate(${i*45})"><path fill="#0a2938" d="M-7 -7L0 -${tip} 7 -7 0 0Z"/><path fill="currentColor" d="M0 0L0 -${tip} 7 -7Z"/></g>`;
  }
  document.querySelector("#compass").innerHTML = rose + `<circle r="4" fill="currentColor"/>
    <g text-anchor="middle" font-family="serif" font-size="14" fill="currentColor" stroke="none">
      <text y="-65">N</text><text y="75">S</text><text x="69" y="5">E</text><text x="-69" y="5">W</text>
    </g></svg>`;
  return { points };
})();
