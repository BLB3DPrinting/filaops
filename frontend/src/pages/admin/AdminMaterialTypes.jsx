import { useEffect, useState } from "react";
import Modal from "../../components/Modal";
import { useToast } from "../../components/Toast";
import { useCRUD } from "../../hooks/useCRUD";
import { useFormatCurrency } from "../../hooks/useFormatCurrency";
import {
  Badge,
  Button,
  Input,
  Select,
  Table,
  TableHeader,
  TableBody,
  TableRow,
  TableHead,
  TableCell,
  TableEmpty,
} from "../../components/ui";
import { apiFieldErrors, normalizeCode, toFormState, toPayload } from "./materialTypeForm";
import { useApi } from "../../hooks/useApi";

const ENDPOINT = "/api/v1/admin/material-types";

const PROCESS_OPTIONS = [
  { value: "FDM", label: "FDM" },
  { value: "RESIN", label: "Resin" },
  { value: "SLS", label: "SLS" },
];

// The standard processes plus any already used by a material type, so a
// process added through an import or the API can be picked here too.
const processOptionsFor = (materialTypes, current) => {
  const options = [...PROCESS_OPTIONS];
  for (const value of [...materialTypes.map((mt) => mt.process_type), current]) {
    if (value && !options.some((o) => o.value === value)) {
      options.push({ value, label: value });
    }
  }
  return options;
};

const DIAMETER_OPTIONS = [
  { value: "1.75", label: "1.75 mm" },
  { value: "2.85", label: "2.85 mm" },
];

const tempRange = (lo, hi) => {
  if (lo == null && hi == null) return "—";
  if (lo != null && hi != null) return `${lo}–${hi} °C`;
  return `${lo ?? hi} °C`;
};

export default function AdminMaterialTypes() {
  const toast = useToast();
  const formatCurrency = useFormatCurrency();
  const [editing, setEditing] = useState(null); // null | "new" | material type
  const [showInactive, setShowInactive] = useState(false);

  const { items, setItems, loading, error, create, update, remove, refresh } = useCRUD(
    ENDPOINT,
    { extractKey: null }
  );
  const materialTypes = items || [];
  const api = useApi();
  const [duplicates, setDuplicates] = useState([]);

  // Re-checked whenever the list changes, e.g. after a save or deactivation.
  useEffect(() => {
    let cancelled = false;
    api
      .get(`${ENDPOINT}/duplicates`)
      .then((groups) => !cancelled && setDuplicates(Array.isArray(groups) ? groups : []))
      .catch(() => !cancelled && setDuplicates([]));
    return () => {
      cancelled = true;
    };
  }, [api, items]);
  const shown = showInactive
    ? materialTypes
    : materialTypes.filter((mt) => mt.active);

  // Put the server's copy of a changed type into the list straight away, so
  // the row updates even if the follow-up refresh is slow or fails.
  const applySaved = (saved) => {
    if (!saved || saved.id == null) return;
    setItems((prev) => {
      const list = prev || [];
      return list.some((mt) => mt.id === saved.id)
        ? list.map((mt) => (mt.id === saved.id ? saved : mt))
        : [...list, saved];
    });
  };

  const run = async (action, message) => {
    try {
      applySaved(await action());
      toast.success(message);
      refresh().catch(() => {});
      return true;
    } catch (err) {
      toast.error(err.message);
      return false;
    }
  };

  // Returns { fieldErrors } for the modal to show beside its inputs, or
  // { failed } after a toast. The modal cannot be dismissed while this runs,
  // so closing here always closes the editor that started the save.
  const handleSave = async (payload) => {
    const isNew = editing === "new";
    try {
      applySaved(await (isNew ? create(payload) : update(editing.id, payload, "patch")));
    } catch (err) {
      const fieldErrors = apiFieldErrors(err);
      if (fieldErrors) return { fieldErrors };
      toast.error(err.message);
      return { failed: true };
    }
    toast.success(isNew ? "Material type created" : "Material type updated");
    setEditing(null);
    refresh().catch(() => {});
    return {};
  };

  const handleDeactivate = (mt) => {
    if (!confirm(`Deactivate material type "${mt.name}"? Items that use it keep it.`)) return;
    run(() => remove(mt.id), "Material type deactivated");
  };

  const handleReactivate = (mt) =>
    run(() => update(mt.id, { active: true }, "patch"), "Material type reactivated");

  if (loading && !materialTypes.length && !error) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-500"></div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Material Types</h1>
          <p className="text-gray-400 mt-1">
            The material catalog used for items, colors, quoting and the BOM
            material picker
          </p>
        </div>
        <Button variant="primary" onClick={() => setEditing("new")}>
          Add Material Type
        </Button>
      </div>

      {duplicates.length > 0 && (
        <div
          role="status"
          className="bg-amber-500/10 border border-amber-500/30 rounded-lg p-4 text-amber-300"
        >
          <p className="font-medium">These material types look like duplicates:</p>
          <ul className="list-disc ml-5 mt-1">
            {duplicates.map((group) => (
              <li key={group.map((mt) => mt.id).join("-")}>
                {group.map((mt) => `${mt.name} (${mt.code})`).join(", ")}
              </li>
            ))}
          </ul>
          <p className="text-sm mt-2">
            Nothing is merged automatically. Items keep the type they use;
            deactivate the one you no longer want offered.
          </p>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="flex items-center justify-between gap-4 bg-red-500/10 border border-red-500/30 rounded-lg p-4 text-red-400"
        >
          <span>Could not load material types: {error}</span>
          <Button variant="ghost" onClick={() => refresh().catch(() => {})}>
            Retry
          </Button>
        </div>
      )}

      <label className="flex items-center gap-2 text-gray-400">
        <input
          type="checkbox"
          checked={showInactive}
          onChange={(e) => setShowInactive(e.target.checked)}
          className="rounded bg-gray-800 border-gray-700 text-blue-500 focus:ring-blue-500"
        />
        Show inactive material types
      </label>

      <div className="overflow-x-auto">
        <Table className="min-w-[760px]">
          <TableHeader>
            <TableRow>
              <TableHead>Code</TableHead>
              <TableHead>Name</TableHead>
              <TableHead>Base</TableHead>
              <TableHead className="text-right">Density</TableHead>
              <TableHead className="text-right">Price / kg</TableHead>
              <TableHead>Nozzle</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Actions</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shown.length === 0 ? (
              <TableEmpty colSpan={8}>
                No material types. Click &quot;Add Material Type&quot; to create one.
              </TableEmpty>
            ) : (
              shown.map((mt) => (
                <TableRow key={mt.id} className={!mt.active ? "opacity-50" : ""}>
                  <TableCell className="font-mono">{mt.code}</TableCell>
                  <TableCell>{mt.name}</TableCell>
                  <TableCell>{mt.base_material}</TableCell>
                  <TableCell className="text-right">
                    {Number(mt.density)} g/cm³
                  </TableCell>
                  <TableCell className="text-right">
                    {formatCurrency(mt.base_price_per_kg)}
                  </TableCell>
                  <TableCell className="text-gray-400">
                    {tempRange(mt.nozzle_temp_min, mt.nozzle_temp_max)}
                  </TableCell>
                  <TableCell>
                    <div className="flex gap-1 flex-wrap">
                      <Badge variant={mt.active ? "success" : "neutral"}>
                        {mt.active ? "Active" : "Inactive"}
                      </Badge>
                      {mt.active && !mt.is_customer_visible && (
                        <Badge variant="neutral">Hidden from customers</Badge>
                      )}
                    </div>
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="flex items-center justify-end gap-3 text-sm">
                      <button
                        onClick={() => setEditing(mt)}
                        className="text-gray-400 hover:text-white"
                      >
                        Edit
                      </button>
                      {mt.active ? (
                        <button
                          onClick={() => handleDeactivate(mt)}
                          className="text-gray-400 hover:text-red-400"
                        >
                          Deactivate
                        </button>
                      ) : (
                        <button
                          onClick={() => handleReactivate(mt)}
                          className="text-gray-400 hover:text-green-400"
                        >
                          Reactivate
                        </button>
                      )}
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>

      {editing && (
        <MaterialTypeModal
          materialType={editing === "new" ? null : editing}
          knownTypes={materialTypes}
          onSave={handleSave}
          onClose={() => setEditing(null)}
        />
      )}
    </div>
  );
}

function MaterialTypeModal({ materialType, knownTypes = [], onSave, onClose }) {
  const isNew = !materialType;
  const [form, setForm] = useState(() => toFormState(materialType));
  const [errors, setErrors] = useState({});
  const [saving, setSaving] = useState(false);

  const set = (field) => (e) => {
    const value = e.target.type === "checkbox" ? e.target.checked : e.target.value;
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const field = (name, label, props = {}) => (
    <Input
      label={label}
      value={form[name]}
      onChange={set(name)}
      error={errors[name]}
      {...props}
    />
  );

  const handleSubmit = async (e) => {
    e.preventDefault();
    const result = toPayload(form, { isNew });
    if (result.errors) {
      setErrors(result.errors);
      return;
    }
    setErrors({});
    setSaving(true);
    let outcome = {};
    try {
      outcome = (await onSave(result.payload)) || {};
    } finally {
      setSaving(false);
    }
    if (outcome.fieldErrors) setErrors(outcome.fieldErrors);
  };

  const processOptions = processOptionsFor(knownTypes, form.process_type);

  const title = isNew ? "Add Material Type" : `Edit ${materialType.code}`;

  return (
    <Modal
      isOpen
      onClose={onClose}
      title={title}
      disableClose={saving}
      variant="workbench"
      className="w-full max-w-2xl mx-4 max-h-[90vh] overflow-y-auto"
    >
      <div className="p-6">
        <h2 className="text-xl font-bold text-ink mb-4">{title}</h2>
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {isNew
              ? field("code", "Code *", {
                  placeholder: "e.g. PLA_MATTE",
                  helpText: form.code && normalizeCode(form.code) !== form.code
                    ? `Saved as ${normalizeCode(form.code)}. Cannot be changed later`
                    : "Letters, digits and underscores. Cannot be changed later",
                  onChange: (e) =>
                    setForm((prev) => ({ ...prev, code: e.target.value.toUpperCase() })),
                })
              : field("code", "Code", {
                  // readOnly, not disabled: the shared Modal's focus trap does not
                  // skip disabled inputs, so a disabled first field breaks Tab.
                  readOnly: true,
                  "aria-readonly": true,
                  helpText: "Cannot be changed",
                })}
            {field("name", "Name *", { placeholder: "e.g. PLA Matte" })}
            {field("base_material", "Base material *", { placeholder: "e.g. PLA" })}
            <Select
              label="Process"
              options={processOptions}
              value={form.process_type}
              onChange={set("process_type")}
            />
            {field("density", "Density (g/cm³) *", {
              inputMode: "decimal",
              helpText: "Used to turn volume into weight, e.g. PLA 1.24",
            })}
            <Select
              label="Filament diameter"
              options={DIAMETER_OPTIONS}
              value={form.filament_diameter}
              onChange={set("filament_diameter")}
            />
            {field("base_price_per_kg", "Base price per kg *", { inputMode: "decimal" })}
            {/* price_multiplier is not shown: nothing computes a price with it
                yet. The stored value is kept and sent back unchanged. */}
            {field("nozzle_temp_min", "Nozzle min (°C)", { inputMode: "numeric" })}
            {field("nozzle_temp_max", "Nozzle max (°C)", { inputMode: "numeric" })}
            {field("bed_temp_min", "Bed min (°C)", { inputMode: "numeric" })}
            {field("bed_temp_max", "Bed max (°C)", { inputMode: "numeric" })}
            {field("volumetric_flow_limit", "Max flow (mm³/s)", {
              inputMode: "decimal",
              helpText: "Fastest the nozzle can melt this material",
            })}
            {field("strength_rating", "Strength (1–10)", {
              inputMode: "numeric",
              helpText: "1 = weakest, 10 = strongest; shown to customers comparing materials",
            })}
            {field("display_order", "Display order", {
              inputMode: "numeric",
              helpText: "Lower numbers list first",
            })}
          </div>
          {field("description", "Description")}
          <div className="flex flex-wrap gap-6 text-ink-2">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.requires_enclosure}
                onChange={set("requires_enclosure")}
              />
              Requires enclosure
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_customer_visible}
                onChange={set("is_customer_visible")}
              />
              Visible to customers
            </label>
          </div>
          <div className="flex justify-end gap-3 pt-4">
            <Button variant="ghost" type="button" onClick={onClose} disabled={saving}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={saving}>
              {isNew ? "Create Material Type" : "Save Changes"}
            </Button>
          </div>
        </form>
      </div>
    </Modal>
  );
}
