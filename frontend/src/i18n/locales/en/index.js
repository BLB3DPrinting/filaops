/**
 * English strings, one JSON file per namespace. English is the source
 * language: every other locale is translated from these files, and en-XA is
 * generated from them.
 *
 * Adding a namespace: create the JSON file, import it here, and add it to
 * NAMESPACES and `en`.
 */
import auth from "./auth.json";
import common from "./common.json";
import nav from "./nav.json";
import onboarding from "./onboarding.json";
import settings from "./settings.json";

export const NAMESPACES = ["common", "nav", "auth", "settings", "onboarding"];

export const en = { auth, common, nav, onboarding, settings };
