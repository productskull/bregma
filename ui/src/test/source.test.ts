import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { ICONS } from "../components/Icon";

const root = join(import.meta.dirname, "../..");
const files = ["src", "public"]
  .flatMap((dir) =>
    readdirSync(join(root, dir), { recursive: true, encoding: "utf8" }).map((f) => join(dir, f)),
  )
  .filter((f) => /\.(tsx?|css|html|svg)$/.test(f) && !/\.test\.tsx?$/.test(f));

/** "file: match" for every place the pattern is found. */
const found = (pattern: RegExp, skip: string[] = []) =>
  files
    .filter((file) => !skip.includes(file))
    .flatMap((file) =>
      [...readFileSync(join(root, file), "utf8").matchAll(pattern)].map((m) => `${file}: ${m[0]}`),
    );

describe("source", () => {
  it("reads the files", () => {
    expect(files).toContain(join("src", "main.tsx"));
    expect(files).toContain(join("public", "signed-out.html"));
  });

  it("never turns text into HTML or code", () => {
    expect(found(/dangerouslySetInnerHTML|innerHTML|\beval\s*\(|new Function/g)).toEqual([]);
  });

  it("renders Markdown without raw HTML", () => {
    expect(found(/rehype-raw|allowDangerousHtml|<img[\s>]/g)).toEqual([]);
  });

  it("uses libraries that add no style element, which the CSP would refuse", () => {
    const libraries = ["core", "sortable", "utilities", "accessibility"];
    const code = libraries.flatMap((name) => {
      const dist = join(root, "node_modules/@dnd-kit", name, "dist");
      return readdirSync(dist, { recursive: true, encoding: "utf8" })
        .filter((file) => file.endsWith(".js"))
        .map((file) => readFileSync(join(dist, file), "utf8"));
    });
    expect(code.length).toBeGreaterThan(0);
    for (const text of code) {
      expect(text).not.toMatch(/createElement\(\s*["']style["']|insertRule|innerHTML/);
    }
  });

  it("loads nothing from elsewhere", () => {
    // The SVG namespace is a name, nothing is fetched from it.
    expect(found(/https?:\/\/(?!www\.w3\.org\/2000\/svg)[^\s"')]*/g)).toEqual([]);
  });

  it("keeps raw colours and pixels in tokens.css", () => {
    // Widths inside media and container queries cannot be variables.
    const raw = /(?<!\((?:min|max)-width:)(?<![\w&-])(#[0-9a-fA-F]{3,8}\b|\d*\.?\d+px\b)/g;
    // The server puts the accent of the workspace in place of the two tones of the logo.
    const own = [join("src", "styles", "tokens.css"), join("public", "favicon.svg")];
    expect(found(raw, own)).toEqual([]);
  });

  it("has no inline script or style in the pages", () => {
    const pages = ["index.html", "public/signed-out.html"];
    for (const page of pages) {
      const html = readFileSync(join(root, page), "utf8");
      expect(html).not.toMatch(/<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)/);
    }
  });
});

/** The rules of docs/UI.md that can be read from the source. When one fails, read the page, not only the test. */
describe("the look (docs/UI.md)", () => {
  const part = (name: string) => join("src", "components", `${name}.tsx`);
  const code = files.filter((file) => file.endsWith(".tsx"));
  const text = (file: string) => readFileSync(join(root, file), "utf8");

  it("draws icons in Icon.tsx and nowhere else", () => {
    expect(found(/<svg\b/g, [part("Icon"), part("Mark"), join("public", "favicon.svg")])).toEqual([]);
    const { dependencies, devDependencies } = JSON.parse(text("package.json"));
    const packages = Object.keys({ ...dependencies, ...devDependencies });
    expect(packages.filter((name) => /icon|lucide|feather|phosphor|awesome/i.test(name))).toEqual([]);
  });

  it("gives icons no colour of their own", () => {
    expect(text(part("Icon"))).not.toMatch(/\b(fill|stroke|color|style)=/);
    expect(found(/\.icon[^{}]*\{[^}]*\b(?:color|stroke|fill):(?!currentColor|none)[^;}]*/g)).toEqual([]);
  });

  it("uses every icon of the set", () => {
    const used = code.filter((file) => file !== part("Icon")).map(text).join("\n");
    const idle = Object.keys(ICONS).filter((name) => !new RegExp(`"${name}"`).test(used));
    expect(idle).toEqual([]);
  });

  it("uses no character in place of an icon", () => {
    // The days of the streak are marks in a row of text, with their words beside them.
    const signs = /[\u00d7\u2190-\u21ff\u22ee\u22ef\u2300-\u23ff\u2500-\u27bf\u2b00-\u2bff\u{1f300}-\u{1faff}]|(?:label="|>\s*)\+/gu;
    const own = files.filter((file) => !file.endsWith(".tsx"));
    expect(found(signs, [...own, join("src", "cards", "StreakLine.tsx")])).toEqual([]);
  });

  it("makes icon buttons only with the parts that ask for a name", () => {
    expect(found(/\bis-icon\b/g, [part("IconButton"), part("Popover"), ...files.filter((f) => f.endsWith(".css"))])).toEqual([]);
    const bare = /<button\b(?:(?!<\/button>)[\s\S])*?>\s*<Icon\b[^>]*\/>\s*<\/button>/g;
    expect(found(bare, [part("IconButton")])).toEqual([]);
  });

  it("draws the name of a control only in Tip, where nothing can cover it", () => {
    expect(found(/attr\(data-tip|\[data-tip\][^{,]*::(?:before|after)/g)).toEqual([]);
  });

  it("has the icon, not the word, for what has one everywhere", () => {
    expect(found(/>\s*(?:Close|Sync|Sync now|More|Filter|Add a filter)\s*<\/button>/g)).toEqual([]);
  });

  it("takes shadows from the tokens and keeps corners square", () => {
    const tokens = [join("src", "styles", "tokens.css")];
    expect(found(/box-shadow:(?!var\(--(?:ring|shadow-\w+)\)[;}]|none|inset 0 calc)[^;}]*/g, tokens)).toEqual([]);
    expect(found(/border-radius:(?!var\(--r-|0[;}])[^;}]*/g)).toEqual([]);
    expect(text(tokens[0]!)).toMatch(/--r-control:0;\s*--r-card:0;/);
  });
});
