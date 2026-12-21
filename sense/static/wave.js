// A family of crossing, tapered ribbons. No audio leaves the window for visualization.
export function animate(canvas, state) {
  const ctx = canvas.getContext("2d");
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let w, h, color, last = 0, t = 0, strength = 0;
  function size() {
    const dpi = Math.min(2, Math.max(1.5, devicePixelRatio));
    w = canvas.clientWidth;
    h = canvas.clientHeight;
    canvas.width = Math.round(w * dpi);
    canvas.height = Math.round(h * dpi);
    ctx.scale(dpi, dpi);
    color = ctx.createLinearGradient(0, 0, w, 0);
    for (const [stop, hex] of [
      [0, "#7be7fa00"], [.1, "#51ccef80"], [.28, "#01c0ec"], [.44, "#1769ff"],
      [.56, "#3944ff"], [.71, "#8c5bff"], [.87, "#ce85faae"], [1, "#d29dff00"]
    ]) color.addColorStop(stop, hex);
    draw();
  }
  function draw() {
    if (!w || !h) return;
    ctx.clearRect(0, 0, w, h);
    const center = .50 * h;
    const gain = h * (.32 + .115 * strength);
    const dx = Math.max(1.8, w / 540);
    const count = w > 700 ? 66 : 45;
    ctx.strokeStyle = color;
    for (let layer = 0; layer < 3; layer++) {
      const phase = [0, 2.67, -1.6][layer] + .5 * Math.sin(t * .81 + layer);
      for (let i = 0; i <= count; i++) {
        const f = i / count;
        const bend = f - .5;
        const tilt = Math.sin(f * 3.14159);
        ctx.beginPath();
        ctx.lineWidth = i % 9 === 0 ? 1.05 : .74;
        ctx.globalAlpha = [.41,.31,.16][layer] * (1 - .58 * tilt);
        for (let x = 0; x <= w + dx; x += dx) {
          const u = x / w - .5;
          const envelope = Math.exp(-u * u * (layer === 2 ? 11 : 20));
          const freq = u * (17 + layer * 1.5);
          const fold = Math.sin(freq + phase + bend * (1.66 + Math.cos(u * 11 + t) * .78));
          const secondary = Math.cos(25 * u - t * .46 + f * 3 + layer);
          const amp = [1.01,.77,.94][layer];
          const shape = amp * fold * (.89 + bend * .42) + .21 * secondary + bend * .38;
          ctx.lineTo(x, center + gain * shape * envelope + Math.sin(u * 9 + phase) * h * .04);
        }
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
  }
  function frame(ms) {
    requestAnimationFrame(frame);
    if (!w || reduced.matches || document.hidden || ms-last < (state.mic ? 32 : 54)) return;
    strength = .78 * strength + .22 * Math.min(1, state.level * 10);
    t += Math.min(90, ms-last) * (state.mic ? .003 : .00083);
    last = ms;
    draw();
  }
  new ResizeObserver(size).observe(canvas);
  requestAnimationFrame(frame);
}
