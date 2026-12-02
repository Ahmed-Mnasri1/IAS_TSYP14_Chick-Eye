// Technical proposal slides: build the 130-bird dot grid (83 flagged = 64 %, the fixed "still for 30 s" rule).
const grid = document.getElementById("t-dots");
if (grid) {
  // Fixed scatter (seeded shuffle), so the flagged birds look spread through the flock.
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const order = [...Array(130).keys()].sort(() => rnd() - 0.5);
  const flagged = new Set(order.slice(0, 83));
  for (let i = 0; i < 130; i++) {
    const d = document.createElement("i");
    if (flagged.has(i)) d.className = "on";
    d.style.setProperty("--i", i);
    grid.appendChild(d);
  }
}
