import { describe, it, expect } from "vitest";
import {
  languageForLocale,
  localeForLanguage,
  languageOptions,
  PSEUDO_LANGUAGE,
} from "../languages";
import { pseudoLocalize, pseudoResources } from "../pseudo";
import { en, NAMESPACES } from "../locales/en";

describe("languageForLocale", () => {
  it("maps a shipped language's locales to it", () => {
    expect(languageForLocale("en-US")).toBe("en");
    expect(languageForLocale("en-GB")).toBe("en");
  });
  it("falls back to English for languages that do not ship yet", () => {
    expect(languageForLocale("fr-CA")).toBe("en");
    expect(languageForLocale("zh-CN")).toBe("en");
  });
  it("falls back to English for empty input", () => {
    expect(languageForLocale(null)).toBe("en");
    expect(languageForLocale("")).toBe("en");
  });
});

describe("localeForLanguage", () => {
  it("keeps a locale that already belongs to the language", () => {
    expect(localeForLanguage("en", "en-GB")).toBe("en-GB");
  });
  it("uses the language's default locale otherwise", () => {
    expect(localeForLanguage("en", "fr-FR")).toBe("en-US");
  });
});

describe("languageOptions", () => {
  it("offers only shipped languages in a production build", () => {
    expect(languageOptions({ includeDev: false }).map((l) => l.code)).toEqual(["en"]);
  });
  it("adds the pseudo-locale in dev and test builds", () => {
    expect(languageOptions({ includeDev: true }).map((l) => l.code)).toEqual([
      "en",
      PSEUDO_LANGUAGE,
    ]);
  });
});

describe("pseudoLocalize", () => {
  it("accents, pads and brackets text", () => {
    const out = pseudoLocalize("Save");
    expect(out).toMatch(/^\[Šåṽé ·+\]$/);
  });
  it("keeps placeholders and component tags intact", () => {
    const out = pseudoLocalize("Hello {{name}}, see <0>{{count}} items</0>");
    expect(out).toContain("{{name}}");
    expect(out).toContain("{{count}}");
    expect(out).toContain("<0>");
    expect(out).toContain("</0>");
    expect(out).not.toMatch(/Hello/);
  });
  it("covers every English string", () => {
    const pseudo = pseudoResources(en);
    const walk = (a, b) => {
      for (const key of Object.keys(a)) {
        if (typeof a[key] === "string") {
          expect(b[key]).not.toBe(a[key]);
        } else {
          walk(a[key], b[key]);
        }
      }
    };
    walk(en, pseudo);
  });
});

describe("English resources", () => {
  it("has a file for every namespace", () => {
    for (const ns of NAMESPACES) expect(en[ns]).toBeTypeOf("object");
  });
});
