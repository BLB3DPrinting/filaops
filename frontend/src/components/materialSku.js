export const SKU_MAX_LENGTH = 50;

// Characters as the server counts them (Python len), not UTF-16 units.
const codePoints = (value) => Array.from(value).length;

// The SKU the server gives a new item when none is typed. Kept in step with
// material_sku() in backend/app/services/material_service.py: the process is
// normalized like a code (FDM if empty), and when the full form passes 50
// characters the shorter MAT-{type}-{color} is used. Empty when neither fits.
export function defaultMaterialSku(processType, typeCode, colorCode) {
  const process =
    String(processType ?? "")
      .trim()
      .toUpperCase()
      .replace(/[\s\-.]+/g, "_")
      .replace(/_+/g, "_")
      .replace(/^_+|_+$/g, "") || "FDM";
  const full = `MAT-${process}-${typeCode}-${colorCode}`;
  if (codePoints(full) <= SKU_MAX_LENGTH) return full;
  const legacy = `MAT-${typeCode}-${colorCode}`;
  return codePoints(legacy) <= SKU_MAX_LENGTH ? legacy : "";
}
