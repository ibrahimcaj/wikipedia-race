// draw all articles and the route on the mao.
const canvas = document.querySelector('#map canvas');
const pen = canvas.getContext('2d');
const photo = document.createElement('canvas');
let points, editions, shades, width, height, scale;
let marks = {};

// turn an article id into a spot on the scrern.
const spot = id => [points[2 * id] * scale + width / 2, points[2 * id + 1] * scale + height / 2];

export function startMap(positions, labels, onPick) {
  [points, editions] = [positions, labels];
  new ResizeObserver(resize).observe(canvas.parentElement);
  canvas.onclick = event => onPick(nearest(event.offsetX, event.offsetY));
}

export function showMarks(next) {
  marks = next;
  draw();
}

function nearest(x, y) {
  // a click must be 8 pixels or closrr.
  let best = 8, found = null;
  for (let id = 0; id < points.length / 2; id++) {
    const [a, b] = spot(id);
    const distance = Math.hypot(a - x, b - y);
    if (distance <= best) [best, found] = [distance, id];
  }
  return found;
}

function pixel(id) {
  const [x, y] = spot(id).map(Math.floor);
  return x >= 0 && x < width && y >= 0 && y < height ? y * width + x : -1;
}

function resize() {
  ({ clientWidth: width, clientHeight: height } = canvas.parentElement);
  // sharp screens have more pixwls.
  canvas.width = width * devicePixelRatio;
  canvas.height = height * devicePixelRatio;
  canvas.style.width = `${width}px`;
  [photo.width, photo.height] = [width, height];
  scale = Math.min(width / 3, height / 2.35);
  // count the articles on each pixel, more means brightet.
  const count = new Uint32Array(width * height);
  for (let id = 0; id < points.length / 2; id++) count[pixel(id)]++;
  shades = count.map(n => {
    const grey = n && 34 + Math.min(155, 26 * Math.log1p(n));
    return 0xff000000 | grey << 16 | grey << 8 | grey;
  });
  draw();
}

function line(ids, dash = []) {
  if (ids.length < 2) return;
  pen.setLineDash(dash);
  pen.beginPath();
  ids.forEach(id => pen.lineTo(...spot(id)));
  pen.stroke();
  pen.setLineDash([]);
  // the arrow shows the direvtion.
  const [[a, b], [x, y]] = ids.slice(-2).map(spot);
  const angle = Math.atan2(y - b, x - a);
  pen.beginPath();
  pen.moveTo(x, y);
  for (const turn of [2.7, -2.7]) pen.lineTo(x + 10 * Math.cos(angle + turn), y + 10 * Math.sin(angle + turn));
  pen.fill();
}

function circle(id, size, action = 'stroke') {
  pen.beginPath();
  pen.arc(...spot(id), size, 0, 7);
  pen[action]();
}

function square(id, size) {
  const [x, y] = spot(id);
  pen.strokeRect(x - size, y - size, 2 * size, 2 * size);
}

function draw() {
  if (!shades) return;
  const { route = [], backward = [], visits = [], current, picked, links } = marks;
  // paint the tested articles whote on a copy.
  const layer = shades.slice();
  visits.forEach(id => layer[pixel(id)] = 0xffffffff);
  photo.getContext('2d').putImageData(new ImageData(new Uint8ClampedArray(layer.buffer), width, height), 0, 0);
  pen.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
  pen.imageSmoothingEnabled = false;
  pen.drawImage(photo, 0, 0);
  if (links) {
    pen.strokeStyle = '#909090';
    pen.beginPath();
    for (const id of links) {
      pen.moveTo(...spot(picked));
      pen.lineTo(...spot(id));
    }
    pen.stroke();
  }
  pen.fillStyle = pen.strokeStyle = 'white';
  if (links) square(picked, 5);
  line(route);
  if (route.length) circle(route[0], 7);
  // too many dots would hide a Long line.
  (route.length <= 32 ? route : [route[0], route.at(-1)]).forEach(id => circle(id, 3, 'fill'));
  // the dashes come from the tarhet.
  line(backward.toReversed(), [5, 3]);
  if (backward.length) square(backward.at(-1), 4);
  if (current != null) circle(current, 7);
  pen.textAlign = 'center';
  pen.font = '13px system-ui';
  for (const [lang, [x, y]] of Object.entries(editions)) pen.fillText(lang, x * scale + width / 2, y * scale + height / 2);
}
