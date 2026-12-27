import { useLayoutEffect, useRef } from "react";
import { usePageState, useStore } from "../../state";
import { text } from "../../texts";
import { Button } from "../../theme";
import "./project.css";

/** Питання перед тим, як забути сцену. Поки воно на екрані, решта сторінки чекає. */
export function Unsaved() {
  const store = useStore();
  const box = useRef<HTMLDialogElement>(null);
  const { asking } = usePageState();
  useLayoutEffect(() => {
    if (asking) box.current?.showModal();
  }, [asking]);
  if (!asking) return null;
  return (
    <dialog
      ref={box}
      className="card unsaved"
      aria-labelledby="unsaved"
      onCancel={(event) => {
        event.preventDefault(); // Esc: вікно прибираємо самі, разом із питанням
        store.answer(null);
      }}
    >
      <h2 id="unsaved">{text("unsaved_question")}</h2>
      <p className="muted">{text("unsaved_words")}</p>
      <div>
        <Button look="main" onClick={() => store.answer(true)}>
          {text("save_file")}
        </Button>
        <Button onClick={() => store.answer(false)}>{text("lose")}</Button>
        <Button look="quiet" onClick={() => store.answer(null)}>
          {text("cancel")}
        </Button>
      </div>
    </dialog>
  );
}
