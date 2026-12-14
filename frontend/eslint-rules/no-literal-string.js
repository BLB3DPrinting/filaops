/**
 * filaops/no-literal-string: user-visible text in JSX must come from t().
 *
 * Reports:
 *   - JSX text with a letter in it:            <h1>Settings</h1>
 *   - a string as a JSX child:                 <p>{"Saved"}</p>, {ok ? "Yes" : "No"}
 *   - a string in a user-visible attribute:    <input placeholder="Search" />
 *
 * Text with no letters (punctuation, numbers, symbols such as "·" or "%")
 * is allowed. Strings passed to functions, object keys, class names, ids and
 * other attributes are not checked: they are not shown as text.
 *
 * Which files this rule errors on is set in ./i18n-converted-paths.js, the
 * ratchet: a file or folder is listed there once its strings are converted.
 *
 * Written for FilaOps (no third-party plugin), so no new dependency.
 */

const LETTER = /\p{L}/u;

const VISIBLE_ATTRIBUTES = new Set([
  "alt",
  "aria-description",
  "aria-label",
  "aria-placeholder",
  "aria-roledescription",
  "aria-valuetext",
  "label",
  "placeholder",
  "title",
]);

function hasLetter(text) {
  return typeof text === "string" && LETTER.test(text);
}

/** String literals that an expression would render directly. */
function renderedStrings(node) {
  if (!node) return [];
  switch (node.type) {
    case "Literal":
      return hasLetter(node.value) ? [node] : [];
    case "TemplateLiteral":
      return node.quasis.some((q) => hasLetter(q.value.cooked)) ? [node] : [];
    case "ConditionalExpression":
      return [...renderedStrings(node.consequent), ...renderedStrings(node.alternate)];
    case "LogicalExpression":
      // a && "text", a || "text", a ?? "text": only the right side renders as text
      return renderedStrings(node.right);
    default:
      return [];
  }
}

export default {
  meta: {
    type: "suggestion",
    docs: {
      description: "Require t() for user-visible text in JSX",
    },
    schema: [],
    messages: {
      literal:
        "Literal text \"{{text}}\" in JSX. Put it in src/i18n/locales/en/<namespace>.json and render it with t().",
    },
  },
  create(context) {
    const report = (node, text) =>
      context.report({
        node,
        messageId: "literal",
        data: { text: String(text).trim().slice(0, 40) },
      });

    return {
      JSXText(node) {
        if (hasLetter(node.value)) report(node, node.value);
      },
      JSXExpressionContainer(node) {
        const parent = node.parent;
        if (!parent) return;
        const isChild = parent.type === "JSXElement" || parent.type === "JSXFragment";
        const isVisibleAttr =
          parent.type === "JSXAttribute" &&
          VISIBLE_ATTRIBUTES.has(String(parent.name && parent.name.name));
        if (!isChild && !isVisibleAttr) return;
        for (const literal of renderedStrings(node.expression)) {
          report(literal, literal.type === "Literal" ? literal.value : literal.quasis[0].value.cooked);
        }
      },
      JSXAttribute(node) {
        if (!VISIBLE_ATTRIBUTES.has(String(node.name && node.name.name))) return;
        if (node.value && node.value.type === "Literal" && hasLetter(node.value.value)) {
          report(node.value, node.value.value);
        }
      },
    };
  },
};
