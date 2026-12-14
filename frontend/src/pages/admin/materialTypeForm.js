/**
 * Form state <-> API payload for the Material Types admin page.
 */

// Form fields kept as strings while editing; converted on save.
const DECIMAL_FIELDS = [
  "density",
  "base_price_per_kg",
  "price_multiplier",
  "volumetric_flow_limit",
];
const INTEGER_FIELDS = [
  "nozzle_temp_min",
  "nozzle_temp_max",
  "bed_temp_min",
  "bed_temp_max",
  "strength_rating",
  "display_order",
];
const REQUIRED_FIELDS = {
  name: "Name",
  base_material: "Base material",
  density: "Density",
  base_price_per_kg: "Base price per kg",
};

/**
 * Standard form of a material type code, matching the server:
 * "abs gf" / "ABS-GF" -> "ABS_GF".
 */
export function normalizeCode(raw) {
  return String(raw ?? "")
    .trim()
    .toUpperCase()
    .replace(/[\s\-.]+/g, "_")
    .replace(/_+/g, "_")
    .replace(/^_+|_+$/g, "");
}

const asText = (v) => (v === null || v === undefined ? "" : String(v));

export function toFormState(mt) {
  return {
    code: mt?.code ?? "",
    name: mt?.name ?? "",
    base_material: mt?.base_material ?? "",
    process_type: mt?.process_type ?? "FDM",
    density: asText(mt?.density),
    filament_diameter: mt ? String(Number(mt.filament_diameter)) : "1.75",
    base_price_per_kg: asText(mt?.base_price_per_kg),
    price_multiplier: mt ? asText(mt.price_multiplier) : "1.00",
    volumetric_flow_limit: asText(mt?.volumetric_flow_limit),
    nozzle_temp_min: asText(mt?.nozzle_temp_min),
    nozzle_temp_max: asText(mt?.nozzle_temp_max),
    bed_temp_min: asText(mt?.bed_temp_min),
    bed_temp_max: asText(mt?.bed_temp_max),
    requires_enclosure: Boolean(mt?.requires_enclosure),
    is_customer_visible: mt ? Boolean(mt.is_customer_visible) : true,
    strength_rating: asText(mt?.strength_rating),
    display_order: mt ? asText(mt.display_order) : "100",
    description: mt?.description ?? "",
  };
}

/**
 * Turn the form into an API payload, or return { errors } for the fields
 * the user must fix. The server validates again; this only catches the
 * obvious cases before a round trip.
 */
export function toPayload(form, { isNew }) {
  const errors = {};
  for (const [field, label] of Object.entries(REQUIRED_FIELDS)) {
    if (!String(form[field] ?? "").trim()) errors[field] = `${label} is required`;
  }
  if (isNew && !/^[A-Z0-9][A-Z0-9_]*$/.test(normalizeCode(form.code))) {
    errors.code = "Use letters, digits and underscores (e.g. PLA_MATTE)";
  }

  const payload = {
    name: form.name.trim(),
    base_material: form.base_material.trim().toUpperCase(),
    process_type: form.process_type,
    filament_diameter: Number(form.filament_diameter),
    requires_enclosure: form.requires_enclosure,
    is_customer_visible: form.is_customer_visible,
    description: form.description.trim() || null,
  };
  for (const f of DECIMAL_FIELDS) {
    const raw = String(form[f] ?? "").trim();
    if (raw === "") {
      payload[f] = null;
    } else if (!Number.isFinite(Number(raw))) {
      errors[f] = "Enter a number";
    } else {
      payload[f] = raw;
    }
  }
  for (const f of INTEGER_FIELDS) {
    const raw = String(form[f] ?? "").trim();
    if (raw === "") {
      payload[f] = null;
    } else if (!Number.isInteger(Number(raw))) {
      errors[f] = "Enter a whole number";
    } else {
      payload[f] = Number(raw);
    }
  }
  if (payload.price_multiplier === null) payload.price_multiplier = "1.00";
  if (payload.display_order === null) payload.display_order = 100;

  for (const [lo, hi, label] of [
    ["nozzle_temp_min", "nozzle_temp_max", "Nozzle"],
    ["bed_temp_min", "bed_temp_max", "Bed"],
  ]) {
    if (payload[lo] != null && payload[hi] != null && payload[lo] > payload[hi]) {
      errors[lo] = `${label} minimum is above the maximum`;
    }
  }

  if (isNew) payload.code = normalizeCode(form.code);
  return Object.keys(errors).length ? { errors } : { payload };
}

/**
 * Map a FastAPI 422 response (`detail` is a list of `{loc, msg}`) to
 * `{ field: message }` for the form's inputs. Returns null for any other
 * error, which the page shows as a toast.
 */
export function apiFieldErrors(err) {
  const detail = err?.payload?.detail;
  if (!Array.isArray(detail)) return null;
  const errors = {};
  for (const item of detail) {
    const loc = Array.isArray(item?.loc) ? item.loc : [];
    const field = loc[0] === "body" ? loc[1] : undefined;
    if (typeof field === "string" && !(field in errors)) {
      errors[field] = item.msg || "Invalid value";
    }
  }
  return Object.keys(errors).length ? errors : null;
}
