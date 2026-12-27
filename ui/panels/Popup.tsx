import { type ReactNode, useEffect, useRef, useState } from "react";
import { Button, type IconName } from "../theme";

interface PopupProps {
  readonly icon: IconName;
  readonly hint: string;
  readonly className?: string;
  readonly from?: "left" | "right"; // з якого краю кнопки починається картка
  readonly children: (close: () => void) => ReactNode;
}

/** Кнопка, під якою відкривається картка. Закриває її Esc, та сама кнопка або клік деінде. */
export function Popup({ icon, hint, className = "", from = "right", children }: PopupProps) {
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);
  const close = () => setOpen(false);
  useEffect(() => {
    if (!open) return;
    const leave = new AbortController();
    const { signal } = leave;
    const outside = ({ target }: Event) => box.current?.contains(target as Node) || setOpen(false);
    const press = (key: KeyboardEvent) => {
      if (key.key !== "Escape") return;
      key.stopPropagation(); // ця Esc закриває картку, а не знімає вибір на сцені
      setOpen(false);
      box.current?.querySelector("button")?.focus();
    };
    window.addEventListener("pointerdown", outside, { signal, capture: true });
    window.addEventListener("keydown", press, { signal, capture: true });
    return () => leave.abort();
  }, [open]);
  return (
    <div className="popup" ref={box}>
      <Button look="quiet" icon={icon} hint={hint} aria-expanded={open} onClick={() => setOpen(!open)} />
      {open && <div className={`card opened from-${from} ${className}`}>{children(close)}</div>}
    </div>
  );
}
