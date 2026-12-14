/**
 * Pseudo-localisation for the `en-XA` development locale.
 *
 * Every English string becomes accented, padded and bracketed text, for
 * example "Save" -> "[Šåṽé ··]". Text that still shows plain English on an
 * en-XA screen was never extracted; text cut off or wrapping badly shows a
 * layout that won't fit a longer language. Interpolation placeholders
 * ({{name}}), nesting ($t(key)) and component tags (<0>, <strong>) are kept
 * as they are, so the strings still work.
 */

const ACCENTED = {
  a: "å", b: "ƀ", c: "ç", d: "ð", e: "é", f: "ƒ", g: "ĝ", h: "ĥ", i: "î",
  j: "ĵ", k: "ķ", l: "ļ", m: "ɱ", n: "ñ", o: "ö", p: "þ", q: "ǫ", r: "ŕ",
  s: "š", t: "ţ", u: "û", v: "ṽ", w: "ŵ", x: "ẋ", y: "ý", z: "ž",
  A: "Å", B: "Ɓ", C: "Ç", D: "Ð", E: "É", F: "Ƒ", G: "Ĝ", H: "Ĥ", I: "Î",
  J: "Ĵ", K: "Ķ", L: "Ļ", M: "Ṁ", N: "Ñ", O: "Ö", P: "Þ", Q: "Ǫ", R: "Ŕ",
  S: "Š", T: "Ţ", U: "Û", V: "Ṽ", W: "Ŵ", X: "Ẋ", Y: "Ý", Z: "Ž",
};

// Placeholders, nesting and tags pass through untouched.
const PROTECTED = /(\{\{[^}]*\}\}|\$t\([^)]*\)|<\/?[A-Za-z0-9]+[^>]*>)/;

// Longer languages run about 30-40% longer than English.
const PAD_RATIO = 0.35;

export function pseudoLocalize(text) {
  if (typeof text !== "string" || text === "") return text;
  let letters = 0;
  const body = text
    .split(PROTECTED)
    .map((part, i) => {
      if (i % 2 === 1) return part; // a protected token
      return part.replace(/[A-Za-z]/g, (ch) => {
        letters += 1;
        return ACCENTED[ch] || ch;
      });
    })
    .join("");
  const pad = "·".repeat(Math.max(1, Math.ceil(letters * PAD_RATIO)));
  return `[${body} ${pad}]`;
}

/** Pseudo-localise every string in a nested resource object. */
export function pseudoResources(value) {
  if (typeof value === "string") return pseudoLocalize(value);
  if (Array.isArray(value)) return value.map(pseudoResources);
  if (value && typeof value === "object") {
    return Object.fromEntries(
      Object.entries(value).map(([key, inner]) => [key, pseudoResources(inner)]),
    );
  }
  return value;
}
