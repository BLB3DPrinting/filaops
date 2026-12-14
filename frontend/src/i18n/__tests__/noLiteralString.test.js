// @vitest-environment node
/**
 * The i18n ratchet: the filaops/no-literal-string rule itself, and the real
 * ESLint config erroring on a new literal in a converted path.
 */
import { describe, it, expect } from "vitest";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { ESLint, RuleTester } from "eslint";
import rule from "../../../eslint-rules/no-literal-string.js";
import { I18N_CONVERTED_PATHS } from "../../../eslint-rules/i18n-converted-paths.js";
import fs from "node:fs";

const frontendDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");

RuleTester.describe = describe;
RuleTester.it = it;

const tester = new RuleTester({
  languageOptions: {
    ecmaVersion: "latest",
    sourceType: "module",
    parserOptions: { ecmaFeatures: { jsx: true } },
  },
});

tester.run("no-literal-string", rule, {
  valid: [
    'const a = <p>{t("x")}</p>;',
    "const a = <p> · </p>;",
    "const a = <p>{count}%</p>;",
    'const a = <div className="text-sm" id="main" />;',
    'const a = <input placeholder={t("search")} />;',
    'const a = <option value="en-US">{label}</option>;',
    'toast.error("not JSX, not checked");',
  ],
  invalid: [
    { code: "const a = <p>Settings</p>;", errors: [{ messageId: "literal" }] },
    { code: 'const a = <p>{"Saved"}</p>;', errors: [{ messageId: "literal" }] },
    { code: 'const a = <p>{ok ? "Yes" : "No"}</p>;', errors: 2 },
    { code: 'const a = <p>{busy && "Saving..."}</p>;', errors: 1 },
    { code: 'const a = <input placeholder="Search" />;', errors: 1 },
    { code: 'const a = <img alt="Logo" />;', errors: 1 },
    { code: 'const a = <button title={"Close"} />;', errors: 1 },
    { code: "const a = <p>{`Hello`}</p>;", errors: 1 },
  ],
});

describe("ratchet config", () => {
  it("errors on a new literal in a converted file", async () => {
    const eslint = new ESLint({ cwd: frontendDir });
    const [result] = await eslint.lintText(
      "export default function X() { return <p>New literal</p>; }\n",
      { filePath: path.join(frontendDir, "src/components/nav/NewThing.jsx") },
    );
    const hits = result.messages.filter((m) => m.ruleId === "filaops/no-literal-string");
    expect(hits).toHaveLength(1);
    expect(hits[0].severity).toBe(2);
  });

  it("leaves unconverted files alone, so the lint:ci warning budget is unchanged", async () => {
    const eslint = new ESLint({ cwd: frontendDir });
    const [result] = await eslint.lintText(
      "export default function X() { return <p>Not converted yet</p>; }\n",
      { filePath: path.join(frontendDir, "src/pages/admin/SomeUnconvertedPage.jsx") },
    );
    expect(result.messages.filter((m) => m.ruleId === "filaops/no-literal-string")).toEqual([]);
  });

  it("lists only paths that exist, so a rename cannot drop a file from the ratchet", () => {
    for (const entry of I18N_CONVERTED_PATHS) {
      const fixed = entry.split("*")[0].replace(/\/$/, "");
      expect(fs.existsSync(path.join(frontendDir, fixed)), entry).toBe(true);
    }
  });
});
