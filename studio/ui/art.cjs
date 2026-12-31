const fs = require("fs"),
  sharp = require("sharp");
(async () => {
  let dir = "../assets/",
    mark = fs.readFileSync(dir + "mark.svg", "utf8");
  const variants = {
    mark,
    light: mark.replace("url(#p)", "#f5efdc").replace("#fff4d8", "#273d36"),
    mono: mark.replace("url(#p)", "black").replaceAll(/#\w{6}/g, "white"),
    fold: fs.readFileSync(dir + "fold.svg", "utf8"),
  };
  for (const [name, svg] of Object.entries(variants)) {
    fs.writeFileSync(dir + name + ".svg", svg);
    if (name === "mark") fs.writeFileSync("public/mark.svg", svg);
    for (let n of [16, 24, 32, 48, 64, 128, 256, 512])
      await sharp(Buffer.from(svg), { density: 700 })
        .resize(n)
        .png()
        .toFile(dir + name + n + ".png");
  }
  fs.writeFileSync(
    dir + "wordmark.svg",
    mark
      .replace("0 0 64 64", "0 0 334 64")
      .replace(
        "</svg>",
        '<text x="78" y="48" font-family="Segoe UI, sans-serif" font-size="48" letter-spacing="-2" font-weight="600" fill="#273d36">Fuzzle Clips</text></svg>',
      ),
  );
})();
