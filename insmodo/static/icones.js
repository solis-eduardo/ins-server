// Ícones próprios (traços simples em 24x24), para não levar arte do jogo no zip.
const TRACOS = {
  ambush: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M12 9a3 3 0 100 6 3 3 0 000-6z",
  checkpoint: "M5 21V4 M5 4h13l-3 4 3 4H5",
  conquer: "M3 18l2-11 4 5 3-7 3 7 4-5 2 11z M4 21h16",
  elimination: "M12 3a8 8 0 00-5 14v4h10v-4a8 8 0 00-5-14z M9 11h.1 M15 11h.1 M10 21v-2 M14 21v-2",
  firefight: "M12 3c1 4 6 6 6 11a6 6 0 01-12 0c0-3 2-4 3-6 0 2 1 3 2 3 1-2 1-5 1-8z",
  hunt: "M12 5a7 7 0 100 14 7 7 0 000-14z M12 2v6 M12 16v6 M2 12h6 M16 12h6",
  occupy: "M12 3a9 9 0 100 18 9 9 0 000-18z M12 8a4 4 0 100 8 4 4 0 000-8z M12 12h.1",
  outpost: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z",
  push: "M4 12h15 M13 6l6 6-6 6 M4 6v12",
  skirmish: "M5 4l14 14 M19 4L5 18 M4 15l5 5 M20 15l-5 5",
  strike: "M11 8a7 7 0 100 14 7 7 0 000-14z M15 10l3-3 M18 7l3-4 M18 7l-2-4 M18 7l4 1",
  survival: "M12 20S3 15 3 9a4.5 4.5 0 019-1 4.5 4.5 0 019 1c0 6-9 11-9 11z",
  training: "M2 9l10-5 10 5-10 5z M6 11v5c3 3 9 3 12 0v-5 M22 9v6",
  coop: "M9 5a3 3 0 100 6 3 3 0 000-6z M3 20c0-8 12-8 12 0 M16 6a3 3 0 010 5 M18 14c2 1 3 3 3 6",
  coop_hardcore: "M12 3a8 8 0 00-5 14v4h10v-4a8 8 0 00-5-14z M9 11h.1 M15 11h.1 M12 14v2",
  coop_elite: "M12 3l3 6 6 1-4.5 4.500L18 21l-6-3-6 3 1.5-6.500L3 10l6-1z",
  pvp_tactical: "M12 3a9 9 0 100 18 9 9 0 000-18z M12 1v7 M12 16v7 M1 12h7 M16 12h7",
  pvp_sustained: "M7 8a4 4 0 100 8c4 0 6-8 10-8a4 4 0 110 8c-4 0-6-8-10-8z",
  comp: "M7 4h10v5a5 5 0 01-10 0z M7 6H3c0 4 2 5 4 5 M17 6h4c0 4-2 5-4 5 M12 14v4 M8 21h8",
};

function icone(id) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("class", "icone");
  svg.setAttribute("aria-hidden", "true");
  const traco = document.createElementNS(ns, "path");
  traco.setAttribute("d", TRACOS[id] || "M12 5a7 7 0 100 14 7 7 0 000-14z");
  svg.append(traco);
  return svg;
}
