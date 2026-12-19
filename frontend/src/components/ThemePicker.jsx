import { useEffect, useRef, useState } from "react";
import Icon from "./Icon";
import { LOOKS, MODES, SKINS, loadTheme, saveTheme } from "../theme";

/** The palette button in the top bar: pick a colour skin, and light, dark or system mode. */
export default function ThemePicker() {
  const [open, setOpen] = useState(false);
  const [theme, setTheme] = useState(loadTheme());
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return undefined;
    const close = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);
  const set = (patch) => { const t = { ...theme, ...patch }; setTheme(t); saveTheme(t); };
  return (
    <div className="theme-picker" ref={ref}>
      <button className="icon-pill theme-btn" title="Colours and dark mode" aria-label="Colours and dark mode" onClick={() => setOpen(!open)}>
        <Icon name="palette" size={18} />
      </button>
      {open && (
        <div className="theme-panel" role="dialog" aria-label="Choose a look">
          <div className="theme-title">Mode</div>
          <div className="theme-modes">
            {MODES.map(([m, label]) => (
              <button key={m} className={theme.mode === m ? "on" : ""} onClick={() => set({ mode: m })}>{label}</button>
            ))}
          </div>
          <div className="theme-title">Look</div>
          <div className="theme-looks">
            {LOOKS.map((l) => (
              <button key={l.id} className={theme.look === (l.id) ? "on" : ""} onClick={() => set({ look: l.id })} title={l.note}>
                <strong>{l.label}</strong><span className="small muted">{l.note}</span>
              </button>
            ))}
          </div>
          <div className="theme-title">Colour</div>
          <div className="theme-skins">
            {SKINS.map((s) => (
              <button key={s.id} className={`skin ${theme.skin === s.id ? "on" : ""}`} onClick={() => set({ skin: s.id })} title={s.label}>
                <span style={{ background: s.grad }} /> {s.label}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
