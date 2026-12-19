/** Colour skins and dark mode. The choice is remembered in this browser only. */
export const SKINS = [
  { id: "classic", label: "Classic", color: "#059669", grad: "linear-gradient(135deg,#059669,#0d9488)" },
  { id: "ocean", label: "Ocean", color: "#0284c7", grad: "linear-gradient(135deg,#0284c7,#0ea5e9)" },
  { id: "forest", label: "Forest", color: "#15803d", grad: "linear-gradient(135deg,#15803d,#4d7c0f)" },
  { id: "sunset", label: "Sunset", color: "#c2410c", grad: "linear-gradient(135deg,#c2410c,#f59e0b)" },
  { id: "royal", label: "Royal", color: "#6d28d9", grad: "linear-gradient(135deg,#6d28d9,#2563eb)" },
];
/** Looks change how the screens are laid out and how they feel. */
export const LOOKS = [
  { id: "standard", label: "Standard", note: "The default layout" },
  { id: "soft", label: "Soft", note: "Rounder corners, gentle shadows" },
  { id: "minimal", label: "Minimal", note: "Flat, thin lines, no shadows" },
  { id: "compact", label: "Compact", note: "Smaller text, more on screen" },
  { id: "large", label: "Large", note: "Bigger text and buttons" },
];
export const MODES = [["light", "Light"], ["dark", "Dark"], ["system", "Follow my computer"]];
const KEY = "nimbus-theme";

export function loadTheme() {
  try {
    const t = JSON.parse(localStorage.getItem(KEY) || "{}");
    return { skin: SKINS.some((s) => s.id === t.skin) ? t.skin : "classic", mode: MODES.some(([m]) => m === t.mode) ? t.mode : "light",
             look: LOOKS.some((l) => l.id === t.look) ? t.look : "standard" };
  } catch { return { skin: "classic", mode: "light", look: "standard" }; }
}

export function applyTheme(theme) {
  const root = document.documentElement;
  const dark = theme.mode === "dark" || (theme.mode === "system" && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
  root.dataset.skin = theme.skin;
  root.dataset.look = theme.look || "standard";
  root.dataset.mode = dark ? "dark" : "light";
  root.style.colorScheme = dark ? "dark" : "light";
}

export function saveTheme(theme) {
  localStorage.setItem(KEY, JSON.stringify(theme));
  applyTheme(theme);
}

// apply straight away, so the page never flashes the wrong colours
applyTheme(loadTheme());
