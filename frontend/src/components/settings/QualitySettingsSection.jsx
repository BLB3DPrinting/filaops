/**
 * QualitySettingsSection — the QC rigor "dial" (#784 QMS).
 *
 * The whole Quality module is selectable. This reads the resolved policy from
 * GET /quality/policy and writes the `quality_mode` + `quality_gate_action`
 * system settings (admin-only). Casual shops can leave it off/basic; regulated
 * shops turn on full inspection with a configurable inspection gate.
 *
 * Self-contained (own fetch/save + type="button" controls), mirroring
 * AiSettingsSection, so it composes cleanly inside the AdminSettings form.
 */
import { useState, useEffect } from "react";
import { useTranslation } from "react-i18next";
import { API_URL } from "../../config/api";
import { useToast } from "../Toast";

const MODES = [
  {
    value: "off",
    labelKey: "quality.modes.off.label",
    descKey: "quality.modes.off.desc",
  },
  {
    value: "basic",
    labelKey: "quality.modes.basic.label",
    descKey: "quality.modes.basic.desc",
  },
  {
    value: "full",
    labelKey: "quality.modes.full.label",
    descKey: "quality.modes.full.desc",
  },
];

// What the inspection gate does when a PASS is recorded against an incomplete
// or out-of-spec inspection. Only meaningful in full mode.
const GATE_ACTIONS = [
  { value: "off", labelKey: "quality.gate.off.label", descKey: "quality.gate.off.desc" },
  { value: "warn", labelKey: "quality.gate.warn.label", descKey: "quality.gate.warn.desc" },
  { value: "block", labelKey: "quality.gate.block.label", descKey: "quality.gate.block.desc" },
];

export default function QualitySettingsSection() {
  const { t } = useTranslation("settings");
  const toast = useToast();
  const [mode, setMode] = useState("basic");
  const [gateAction, setGateAction] = useState("warn");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const fetchPolicy = async () => {
    try {
      const res = await fetch(`${API_URL}/api/v1/quality/policy`, {
        credentials: "include",
      });
      if (res.ok) {
        const data = await res.json();
        setMode(data.mode || "basic");
        setGateAction(data.gate_action || "warn");
      }
    } catch (error) {
      console.error("Failed to load quality policy:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchPolicy();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const putSetting = async (key, value) => {
    const res = await fetch(`${API_URL}/api/v1/system/settings/${key}`, {
      method: "PUT",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ value }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `Failed to save ${key}`);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      await putSetting("quality_mode", mode);
      await putSetting("quality_gate_action", gateAction);
      toast.success(t("quality.saved"));
    } catch (error) {
      toast.error(error.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="bg-gray-800 rounded-lg p-6 text-gray-400">
        {t("quality.loading")}
      </div>
    );
  }

  return (
    <div className="bg-gray-800 rounded-lg p-6">
      <h2 className="text-xl font-semibold text-white mb-1">{t("quality.title")}</h2>
      <p className="text-sm text-gray-400 mb-4">
        {t("quality.intro")}
      </p>

      {/* Mode selector — radio cards */}
      <div className="space-y-3">
        {MODES.map((m) => (
          <label
            key={m.value}
            className={`flex items-start gap-3 p-4 rounded-lg border-2 cursor-pointer transition-colors ${
              mode === m.value
                ? "border-blue-600 bg-blue-900/20"
                : "border-gray-600 bg-gray-700/40 hover:border-gray-500"
            }`}
          >
            <input
              type="radio"
              name="quality_mode"
              value={m.value}
              checked={mode === m.value}
              onChange={() => setMode(m.value)}
              className="mt-1 w-4 h-4 text-blue-600"
            />
            <div>
              <div className="text-white font-medium">{t(m.labelKey)}</div>
              <p className="text-sm text-gray-400 mt-0.5">{t(m.descKey)}</p>
            </div>
          </label>
        ))}
      </div>

      {/* Gate action selector — only meaningful in full mode */}
      <div className={`mt-5 ${mode === "full" ? "" : "opacity-50 pointer-events-none"}`}>
        <h3 className="text-sm font-medium text-white mb-1">{t("quality.gateTitle")}</h3>
        <p className="text-sm text-gray-400 mb-3">
          {t("quality.gateHelp")}
        </p>
        <div className="space-y-2">
          {GATE_ACTIONS.map((g) => (
            <label
              key={g.value}
              className={`flex items-start gap-3 p-3 rounded-lg border-2 cursor-pointer transition-colors ${
                gateAction === g.value
                  ? "border-blue-600 bg-blue-900/20"
                  : "border-gray-600 bg-gray-700/40 hover:border-gray-500"
              }`}
            >
              <input
                type="radio"
                name="quality_gate_action"
                value={g.value}
                checked={gateAction === g.value}
                disabled={mode !== "full"}
                onChange={() => setGateAction(g.value)}
                className="mt-0.5 w-4 h-4 text-blue-600"
              />
              <div>
                <div className="text-white font-medium text-sm">{t(g.labelKey)}</div>
                <p className="text-xs text-gray-400 mt-0.5">{t(g.descKey)}</p>
              </div>
            </label>
          ))}
        </div>
      </div>

      <div className="flex justify-end pt-4">
        <button
          type="button"
          onClick={handleSave}
          disabled={saving}
          className="bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg transition-colors"
        >
          {saving ? t("quality.saving") : t("quality.save")}
        </button>
      </div>
    </div>
  );
}
