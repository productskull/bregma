import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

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

  it("loads nothing from elsewhere", () => {
    // The SVG namespace is a name, nothing is fetched from it.
    expect(found(/https?:\/\/(?!www\.w3\.org\/2000\/svg)[^\s"')]*/g)).toEqual([]);
  });

  it("keeps raw colours and pixels in tokens.css", () => {
    // Widths inside media and container queries cannot be variables.
    const raw = /(?<!\((?:min|max)-width:)(?<![\w&-])(#[0-9a-fA-F]{3,8}\b|\d*\.?\d+px\b)/g;
    expect(found(raw, [join("src", "styles", "tokens.css")])).toEqual([]);
  });

  it("has no inline script or style in the pages", () => {
    const pages = ["index.html", "public/signed-out.html"];
    for (const page of pages) {
      const html = readFileSync(join(root, page), "utf8");
      expect(html).not.toMatch(/<style|\sstyle=|\son\w+=|<script(?![^>]*\ssrc=)/);
    }
  });
});
