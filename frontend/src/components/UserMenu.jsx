import { useEffect, useRef, useState } from "react";
import Icon from "./Icon";
import { ROLE_LABELS } from "../format";

/** Avatar in the top bar. Opens a menu: My profile, Change password, Log out. Closes on outside click or Escape. */
export default function UserMenu({ me, onProfile, onChangePassword, onLogout }) {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const outside = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const esc = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", outside);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", outside); document.removeEventListener("keydown", esc); };
  }, [open]);

  const pick = (fn) => () => { setOpen(false); fn(); };
  const initial = (me.fullName || "U").charAt(0).toUpperCase();

  return (
    <div className="user-menu" ref={ref}>
      <button className="user-trigger" onClick={() => setOpen((o) => !o)} aria-haspopup="menu" aria-expanded={open}>
        <span className="user-avatar">{initial}</span>
        <span className="user-meta">
          <span className="user-name">{me.fullName}</span>
          <span className="role-pill">{ROLE_LABELS[me.role]}</span>
        </span>
        <Icon name="chevron" size={16} className={open ? "chev open" : "chev"} />
      </button>
      {open && (
        <div className="user-dropdown" role="menu">
          <div className="user-dropdown-head">
            <span className="user-avatar lg">{initial}</span>
            <div>
              <div className="user-name">{me.fullName}</div>
              <div className="muted small">{me.schoolName}</div>
            </div>
          </div>
          <button role="menuitem" className="user-item" onClick={pick(onProfile)}><Icon name="user" size={16} /> My profile</button>
          <button role="menuitem" className="user-item" onClick={pick(onChangePassword)}><Icon name="key" size={16} /> Change password</button>
          <div className="user-sep" />
          <button role="menuitem" className="user-item danger" onClick={pick(onLogout)}><Icon name="logout" size={16} /> Log out</button>
        </div>
      )}
    </div>
  );
}
