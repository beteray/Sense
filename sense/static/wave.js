// A family of crossing, tapered ribbons. No audio leaves the window for visualization.
export function animate(canvas, state) {
  const ctx = canvas.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let w,
    h,
    color,
    last = 0,
    t = 0,
    strength = 0;
  function size() {
    const dpi = Math.min(2, Math.max(1.5, devicePixelRatio));
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.round(w * dpi);
    canvas.height = Math.round(h * dpi);
    ctx.scale(dpi, dpi);
    color = ctx.createLinearGradient(0, 0, w, 0);
    for (const [stop, hex] of [
      [0, "#7be7fa00"],
      [0.1, "#51ccef80"],
      [0.28, "#01c0ec"],
      [0.44, "#1769ff"],
      [0.56, "#3944ff"],
      [0.71, "#8c5bff"],
      [0.87, "#ce85faae"],
      [1, "#d29dff00"],
    ])
      color.addColorStop(stop, hex);
    draw();
  }
  function draw() {
    if (!w || !h) return;
    ctx.clearRect(0, 0, w, h);
    const center = 0.5 * h;
    const gain = h * (0.32 + 0.115 * strength);
    const dx = Math.max(1.8, w / 540);
    const count = w > 700 ? 66 : 45;
    ctx.strokeStyle = color;
    for (let layer = 0; layer < 3; layer++) {
      const phase = [0, 2.67, -1.6][layer] + 0.5 * Math.sin(t * 0.81 + layer);
      for (let i = 0; i <= count; i++) {
        const f = i / count;
        const bend = f - 0.5;
        const tilt = Math.sin(f * 3.14159);
        ctx.beginPath();
        ctx.lineWidth = i % 9 === 0 ? 1.05 : 0.74;
        ctx.globalAlpha = [0.41, 0.31, 0.16][layer] * (1 - 0.58 * tilt);
        for (let x = 0; x <= w + dx; x += dx) {
          const u = x / w - 0.5;
          const envelope = Math.exp(-u * u * (layer === 2 ? 11 : 20));
          const freq = u * (17 + layer * 1.5);
          const fold = Math.sin(freq + phase + bend * (1.66 + Math.cos(u * 11 + t) * 0.78));
          const secondary = Math.cos(25 * u - t * 0.46 + f * 3 + layer);
          const amp = [1.01, 0.77, 0.94][layer];
          const shape = amp * fold * (0.89 + bend * 0.42) + 0.21 * secondary + bend * 0.38;
          ctx.lineTo(x, center + gain * shape * envelope + Math.sin(u * 9 + phase) * h * 0.04);
        }
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
  }
  function frame(ms) {
    requestAnimationFrame(frame);
    if (!w || reduced.matches || document.hidden || ms - last < (state.mic ? 32 : 54)) return;
    strength = 0.78 * strength + 0.22 * Math.min(1, state.level * 10);
    t += Math.min(90, ms - last) * (state.mic ? 0.003 : 0.00083);
    last = ms;
    draw();
  }
  new ResizeObserver(size).observe(canvas);
  requestAnimationFrame(frame);
}
