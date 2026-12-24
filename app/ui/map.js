// draw all articles and the route on the mao.
const canvas = document.querySelector('canvas');
const pen = canvas.getContext('2d');
const photo = pen.createImageData(canvas.width, canvas.height);
// one number is one pixrl.
const colors = new Uint32Array(photo.data.buffer);
let points, editions, empty, last;

const spot = (x, y) => [x * 360 + 540, y * 360 + 425];
const place = id => spot(points[2 * id], points[2 * id + 1]);

function pixel(id) {
  const [x, y] = place(id).map(Math.floor);
  return y * canvas.width + x;
}

export function startMap(allPoints, allEditions, onPick) {
  [points, editions] = [allPoints, allEditions];
  // gray but see through, more articles make a pixel Brighter.
  colors.fill(0x00c0c0c0);
  for (let id = 0; id < points.length / 2; id++) {
    const alpha = 4 * pixel(id) + 3;
    photo.data[alpha] = Math.max(photo.data[alpha], 70) + 4;
  }
  empty = colors.slice();
  canvas.onclick = event => {
    const zoom = canvas.width / canvas.clientWidth;
    onPick(nearest(event.offsetX * zoom, event.offsetY * zoom));
  };
}

function nearest(x, y) {
  let best = Infinity, found;
  for (let id = 0; id < points.length / 2; id++) {
    const [a, b] = place(id);
    const distance = (a - x) ** 2 + (b - y) ** 2;
    if (distance < best) [best, found] = [distance, id];
  }
  return found;
}

function line(ids, dash) {
  pen.setLineDash(dash);
  pen.beginPath();
  ids.forEach(id => pen.lineTo(...place(id)));
  pen.stroke();
}

function ring(id) {
  pen.setLineDash([]);
  pen.beginPath();
  pen.arc(...place(id), 12, 0, 7);
  pen.stroke();
}

export function draw(path, back, visits, current) {
  last = [path, back, visits, current];
  // start clean, then make the tested articles whote.
  colors.set(empty);
  visits.forEach(id => colors[pixel(id)] = 0xffffffff);
  pen.putImageData(photo, 0, 0);
  pen.strokeStyle = pen.fillStyle = 'white';
  pen.lineWidth = 2;
  line(path, []);
  line(back, [10, 6]);
  ring(current);
  pen.font = '26px system-ui';
  pen.textAlign = 'center';
  for (const lang in editions) pen.fillText(lang, ...spot(...editions[lang]));
}

export function drawLinks(id, links) {
  // draw the map again so the old selection is gonr.
  draw(...last);
  pen.strokeStyle = 'gray';
  links.forEach(link => line([id, link], []));
  ring(id);
}
