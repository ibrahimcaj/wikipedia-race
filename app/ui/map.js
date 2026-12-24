// draw the graph and the current route.
const canvas = document.querySelector('#map canvas');
const context = canvas.getContext('2d');
let points, editions, background, shades, width, height, scale;
let marks = {};
let spokes = null;

const place = id => [points[2 * id] * scale + width / 2, points[2 * id + 1] * scale + height / 2];

export function startMap(positions, labels, onPick) {
  [points, editions] = [positions, labels];
  new ResizeObserver(resize).observe(canvas.parentElement);
  canvas.onclick = event => onPick(nearest(event.offsetX, event.offsetY));
}

export function showMarks(next) {
  marks = next;
  spokes = null;
  draw();
}

export function showLinks(id, links) {
  spokes = id === null ? null : { id, links };
  draw();
}

function nearest(x, y) {
  // eight pixels is close enough to count as a hit.
  let best = 64, found = null;
  for (let id = 0; id < points.length / 2; id++) {
    const dx = points[2 * id] * scale + width / 2 - x;
    const dy = points[2 * id + 1] * scale + height / 2 - y;
    const distance = dx * dx + dy * dy;
    if (distance <= best) [best, found] = [distance, id];
  }
  return found;
}

function eachPixel(ids, count, visit) {
  for (let i = 0; i < count; i++) {
    const id = ids ? ids[i] : i;
    const x = Math.floor(points[2 * id] * scale + width / 2);
    const y = Math.floor(points[2 * id + 1] * scale + height / 2);
    if (x >= 0 && x < width && y >= 0 && y < height) visit(y * width + x);
  }
}

function resize() {
  width = canvas.parentElement.clientWidth;
  height = canvas.parentElement.clientHeight;
  if (!width || !height) return;
  // sharp screens need more real pixels for thin lines.
  canvas.width = width * devicePixelRatio;
  canvas.height = height * devicePixelRatio;
  canvas.style.width = `${width}px`;
  canvas.style.height = `${height}px`;
  // one scale for both axes keeps the clouds round.
  scale = Math.min(width / 3, height / 2.35);
  const density = new Uint32Array(width * height);
  eachPixel(null, points.length / 2, pixel => density[pixel]++);
  // brighter pixels contain more articles.
  shades = new Uint32Array(density.length);
  density.forEach((count, pixel) => {
    const grey = count ? 34 + Math.min(155, 26 * Math.log1p(count)) : 0;
    shades[pixel] = 0xff000000 | grey << 16 | grey << 8 | grey;
  });
  background = document.createElement('canvas');
  [background.width, background.height] = [width, height];
  draw();
}

function line(ids, dash = []) {
  if (ids.length < 2) return;
  context.setLineDash(dash);
  context.beginPath();
  ids.forEach(id => context.lineTo(...place(id)));
  context.stroke();
  context.setLineDash([]);
  // the arrow shows which way the links go.
  const [[x0, y0], [x, y]] = ids.slice(-2).map(place);
  const angle = Math.atan2(y - y0, x - x0);
  context.beginPath();
  context.moveTo(x, y);
  for (const turn of [2.7, -2.7]) context.lineTo(x + 10 * Math.cos(angle + turn), y + 10 * Math.sin(angle + turn));
  context.fill();
}

function circle(id, radius, filled) {
  context.beginPath();
  context.arc(...place(id), radius, 0, 7);
  filled ? context.fill() : context.stroke();
}

function square(id, size) {
  const [x, y] = place(id);
  context.strokeRect(x - size, y - size, 2 * size, 2 * size);
}

function draw() {
  if (!background) return;
  const { route = [], backward = [], visits, current } = marks;
  // explored articles glow without changing the saved map.
  const layer = shades.slice();
  if (visits) eachPixel(visits, visits.length, pixel => layer[pixel] = 0xffffffff);
  background.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(layer.buffer), width, height), 0, 0);
  context.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
  context.imageSmoothingEnabled = false;
  context.drawImage(background, 0, 0, width, height);
  context.fillStyle = context.strokeStyle = 'white';
  if (spokes) {
    context.strokeStyle = '#909090';
    context.beginPath();
    for (const link of spokes.links) {
      context.moveTo(...place(spokes.id));
      context.lineTo(...place(link));
    }
    context.stroke();
    context.strokeStyle = 'white';
    square(spokes.id, 5);
  }
  if (route.length) {
    line(route);
    // too many dots would cover a long line.
    (route.length <= 32 ? route : [route[0], route.at(-1)]).forEach(id => circle(id, 3, true));
    circle(route[0], 7);
  }
  if (backward.length) {
    // the dashes lead out from the target.
    line([...backward].reverse(), [5, 3]);
    square(backward.at(-1), 4);
  }
  if (current != null) circle(current, 7);
  context.font = '13px system-ui';
  context.textAlign = 'center';
  for (const [lang, [x, y]] of Object.entries(editions))
    context.fillText(lang, x * scale + width / 2, y * scale + height / 2);
}
