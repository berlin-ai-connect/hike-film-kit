(() => {
  const d = window.HIKE,
    route = d.track;
  const gl = document
    .querySelector("#terrain")
    .getContext("webgl", {
      alpha: false,
      antialias: true,
      preserveDrawingBuffer: true,
    });
  if (!gl)
    throw new Error(
      "This renderer needs WebGL. Enable hardware or SwiftShader in Chromium.",
    );
  const ink = document.querySelector("#overlay").getContext("2d");
  const program = gl.createProgram();
  function shader(type, code) {
    const s = gl.createShader(type);
    gl.shaderSource(s, code);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS))
      throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(program, s);
  }
  shader(
    gl.VERTEX_SHADER,
    `attribute vec3 pos, color; attribute vec2 uv;
    uniform vec4 angle; uniform vec4 cam; varying vec3 c; varying vec2 t;
    void main(){float x=dot(pos.xy,angle.xy), y=dot(pos.xy,vec2(-angle.y,angle.x));
    float projected=y*angle.w+pos.z*angle.z; float depth=-y*angle.z+pos.z*angle.w;
    gl_Position=vec4((cam.x*x+cam.y)/960.-1.,1.-(cam.z-cam.x*projected)/540.,-depth/cam.w,1.);
    t=uv;c=color;}`,
  );
  shader(
    gl.FRAGMENT_SHADER,
    `precision mediump float; uniform sampler2D image; uniform float useTexture;
    varying vec3 c; varying vec2 t; void main(){gl_FragColor=vec4(c*mix(vec3(1.),texture2D(image,t).rgb,useTexture),1.);}`,
  );
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS))
    throw new Error(gl.getProgramInfoLog(program));
  gl.useProgram(program);
  const loc = Object.fromEntries(
    ["angle", "cam", "useTexture"].map((k) => [
      k,
      gl.getUniformLocation(program, k),
    ]),
  );
  const locations = ["pos", "uv", "color"].map((k) =>
    gl.getAttribLocation(program, k),
  );
  function buffer(target, data) {
    const b = gl.createBuffer();
    gl.bindBuffer(target, b);
    gl.bufferData(target, data, gl.STATIC_DRAW);
    return b;
  }
  function attach(b) {
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    [3, 2, 3].forEach((n, i) => {
      gl.enableVertexAttribArray(locations[i]);
      gl.vertexAttribPointer(
        locations[i],
        n,
        gl.FLOAT,
        false,
        32,
        [0, 12, 20][i],
      );
    });
  }
  const verts = [],
    indices = [],
    n = d.n,
    spacing = d.side / (n - 1);
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const k = j * n + i,
        u = i / (n - 1),
        v = j / (n - 1);
      const dx =
        (d.h[j * n + Math.min(n - 1, i + 1)] -
          d.h[j * n + Math.max(0, i - 1)]) /
        (2 * spacing);
      const dy =
        (d.h[Math.max(0, j - 1) * n + i] -
          d.h[Math.min(n - 1, j + 1) * n + i]) /
        (2 * spacing);
      const light =
        0.78 +
        0.3 *
          Math.max(0, (dx * 0.42 + dy * 0.34 + 0.77) / Math.hypot(dx, dy, 1));
      verts.push(
        (u - 0.5) * d.side,
        (0.5 - v) * d.side,
        d.h[k],
        u,
        v,
        light,
        light,
        light,
      );
      if (i + 1 < n && j + 1 < n)
        indices.push(k, k + 1, k + n, k + 1, k + n + 1, k + n);
    }
  const terrain = buffer(gl.ARRAY_BUFFER, new Float32Array(verts));
  const elements = buffer(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices));
  const models = [];
  for (const poi of d.pois)
    for (let i = 0; i < poi.pos.length; i += 3) {
      const [a, b, c] = poi.pos.slice(i, i + 3),
        sub = (x, y) => x.map((v, j) => v - y[j]),
        u = sub(b, a),
        v = sub(c, a);
      const normal = [
        u[1] * v[2] - u[2] * v[1],
        u[2] * v[0] - u[0] * v[2],
        u[0] * v[1] - u[1] * v[0],
      ];
      const light =
        0.73 +
        0.27 *
          Math.max(
            0,
            (-0.35 * normal[0] - 0.3 * normal[1] + 0.8 * normal[2]) /
              (Math.hypot(...normal) || 1),
          );
      for (let j = i; j < i + 3; j++)
        models.push(
          ...poi.pos[j],
          0,
          0,
          ...poi.color[j].map((k) => (k / 255) * light),
        );
    }
  const modelBuffer = buffer(gl.ARRAY_BUFFER, new Float32Array(models));
  gl.enable(gl.DEPTH_TEST);
  gl.clearColor(0.065, 0.13, 0.15, 1);
  gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
  for (const p of [gl.TEXTURE_WRAP_S, gl.TEXTURE_WRAP_T])
    gl.texParameteri(gl.TEXTURE_2D, p, gl.CLAMP_TO_EDGE);
  for (const p of [gl.TEXTURE_MAG_FILTER, gl.TEXTURE_MIN_FILTER])
    gl.texParameteri(gl.TEXTURE_2D, p, gl.LINEAR);
  const azimuth = -0.78,
    pitch = 0.72,
    ca = Math.cos(azimuth),
    sa = Math.sin(azimuth),
    ce = Math.cos(pitch),
    se = Math.sin(pitch);
  const project = ([x, y, z]) => [
    x * ca + y * sa,
    (-x * sa + y * ca) * se + z * ce,
  ];
  const extent = [Infinity, Infinity, -Infinity, -Infinity];
  for (const p of route) {
    const [x, y] = project(p);
    extent[0] = Math.min(extent[0], x);
    extent[1] = Math.min(extent[1], y);
    extent[2] = Math.max(extent[2], x);
    extent[3] = Math.max(extent[3], y);
  }
  const [left, bottom, right, top] = extent,
    hasCards = d.pauses.length > 0;
  const homeScale = Math.min(
    (hasCards ? 1010 : 1380) / Math.max(right - left, 1),
    645 / Math.max(top - bottom, 1),
    2000 / d.side,
  );
  const tx = hasCards ? 675 : 960,
    ty = 520;
  const depthRange = Math.max(
    d.side * 3,
    d.h.reduce((max, z) => Math.max(max, Math.abs(z)), 0) * 3 + 100,
  );
  const total = route.at(-1)[4];
  const moving = d.duration - d.pauses.reduce((s, v) => s + v[1], 0);
  let loaded = false;
  const mix = (a, b, u) => a + (b - a) * u;
  function draw(time) {
    if (!loaded) return;
    let elapsed = time;
    for (const [start, len] of d.pauses)
      elapsed -= Math.max(0, Math.min(time - start, len));
    const fraction = Math.max(0, Math.min(1, elapsed / moving));
    const dist = total * fraction;
    let lo = 0,
      hi = route.length - 1;
    while (lo < hi) {
      const mid = (lo + hi + 1) >> 1;
      if (route[mid][4] <= dist) lo = mid;
      else hi = mid - 1;
    }
    const a = route[lo],
      b = route[Math.min(lo + 1, route.length - 1)];
    const u = b[5] === a[5] ? (dist - a[4]) / (b[4] - a[4] || 1) : 0;
    const here = a.slice(0, 4).map((v, i) => mix(v, b[i], u));
    const scale = homeScale * (1 + 0.045 * Math.sin(fraction * Math.PI) ** 2);
    const offsetX = tx - ((left + right) / 2) * scale,
      offsetY = ty + ((top + bottom) / 2) * scale;
    const screen = (p) => {
      const [x, y] = project(p);
      return [offsetX + scale * x, offsetY - scale * y];
    };
    gl.uniform4f(loc.angle, ca, sa, ce, se);
    gl.uniform4f(loc.cam, scale, offsetX, offsetY, depthRange);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    attach(terrain);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, elements);
    gl.uniform1f(loc.useTexture, 1);
    gl.drawElements(gl.TRIANGLES, indices.length, gl.UNSIGNED_SHORT, 0);
    if (models.length) {
      attach(modelBuffer);
      gl.uniform1f(loc.useTexture, 0);
      gl.drawArrays(gl.TRIANGLES, 0, models.length / 8);
    }
    ink.clearRect(0, 0, 1920, 1080);
    function trace(last, color, width, partial) {
      ink.beginPath();
      let segment = null;
      for (let i = 0; i <= last; i++) {
        const p = route[i],
          xy = screen(p);
        if (segment !== p[5]) ink.moveTo(...xy);
        else ink.lineTo(...xy);
        segment = p[5];
      }
      if (partial) ink.lineTo(...screen(here));
      ink.strokeStyle = color;
      ink.lineWidth = width;
      ink.lineJoin = "round";
      ink.lineCap = "round";
      ink.stroke();
    }
    trace(route.length - 1, "rgba(250,246,224,.65)", 2, false);
    trace(lo, "#1b302e", 9, true);
    trace(lo, "#ffc574", 4.5, true);
    ink.beginPath();
    ink.arc(...screen(here), 8, 0, 2 * Math.PI);
    ink.fillStyle = "#fff7df";
    ink.fill();
    ink.lineWidth = 3;
    ink.strokeStyle = "#293b36";
    ink.stroke();
    const grad = ink.createLinearGradient(0, 0, 0, 200);
    grad.addColorStop(0, "#102329");
    grad.addColorStop(1, "rgba(16,35,41,0)");
    ink.fillStyle = grad;
    ink.fillRect(0, 0, 1920, 200);
    function text(str, x, y, font, color) {
      ink.font = font;
      ink.fillStyle = color;
      ink.fillText(str, x, y);
    }
    text(d.title, 64, 101, "bold 60px Arial", "#fff4dd");
    ink.fillStyle = "#13272d";
    ink.fillRect(0, 920, 1920, 160);
    text("DISTANCE", 65, 969, "22px Arial", "#b5c9c4");
    text(
      (dist / 1000).toFixed(2) + " km",
      64,
      1033,
      "bold 48px Arial",
      "#fff4dd",
    );
    text("ELEVATION", 530, 969, "22px Arial", "#b5c9c4");
    text(Math.round(here[3]) + " m", 529, 1033, "bold 48px Arial", "#fff4dd");
    // Wrap the provider credit within its own column even on long source names.
    ink.font = "20px Arial";
    let line = "",
      y = 971;
    for (const word of d.credit.split(" ")) {
      if (ink.measureText(line + " " + word).width > 765) {
        text(line, 1080, y, "20px Arial", "#c7d5cd");
        y += 25;
        line = "";
      }
      line += (line ? " " : "") + word;
    }
    text(line, 1080, y, "20px Arial", "#c7d5cd");
  }
  const texture = new Image();
  const ready = new Promise((resolve, reject) => {
    texture.onload = () => {
      gl.texImage2D(
        gl.TEXTURE_2D,
        0,
        gl.RGB,
        gl.RGB,
        gl.UNSIGNED_BYTE,
        texture,
      );
      loaded = true;
      draw(0);
      resolve();
    };
    texture.onerror = () => reject(Error("Missing terrain texture"));
  });
  window.__hf = window.__hf || {};
  window.__hf.buildReady = ready;
  texture.src = "assets/surface.jpg";
  const driver = { time: 0 };
  const tl = gsap.timeline({ paused: true });
  tl.to(
    driver,
    {
      time: d.duration,
      duration: d.duration,
      ease: "none",
      onUpdate: () => draw(driver.time),
    },
    0,
  );
  window.__timelines = window.__timelines || {};
  window.__timelines.main = tl;
  window.addEventListener("hf-seek", (e) => draw(e.detail.time));
})();
