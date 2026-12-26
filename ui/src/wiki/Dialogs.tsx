// Pasting something new, and saying what is wrong. Both keep their own text while open.
import { useState, type FormEvent, type ReactNode } from "react";
import { addSource, correctWiki, type Correction, type WikiState } from "../api/wiki";
import { useApp } from "../app/context";
import { Dialog } from "../components/Dialog";
import { Line, Trouble } from "./words";

interface Common {
  onClose: () => void;
  onDone: (state: WikiState) => void;
}

function Form(props: {
  title: string;
  send: string;
  submit: () => Promise<WikiState>;
  children: ReactNode;
} & Common) {
  const { title, send, submit, children, onClose, onDone } = props;
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const save = async (event: FormEvent) => {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      onDone(await submit());
      onClose();
    } catch (failure) {
      setError((failure as Error).message);
      setBusy(false);
    }
  };
  return (
    <Dialog title={title} onClose={onClose}>
      <form onSubmit={save}>
        {children}
        {error && <Trouble message={error} />}
        <div className="buttons">
          <button type="submit" className="btn is-main">
            {send}
          </button>
          <button type="button" className="btn" onClick={onClose}>
            Cancel
          </button>
        </div>
      </form>
    </Dialog>
  );
}

const FIELDS = [
  ["title", "Title", "text"],
  ["from", "From", "text"],
  ["date", "Date", "date"],
  ["link", "Link", "text"],
] as const;

export function AddDialog(props: Common) {
  const { token } = useApp().boot;
  const [source, setSource] = useState({ text: "", title: "", from: "", date: "", link: "" });
  return (
    <Form {...props} title="Add to the wiki" send="Add" submit={() => addSource(source, token)}>
      <label className="control">
        Text
        <textarea
          rows={8}
          required
          value={source.text}
          onChange={(e) => setSource({ ...source, text: e.target.value })}
        />
      </label>
      <div className="controls">
        {FIELDS.map(([key, label, type]) => (
          <label key={key} className="control">
            {label}
            <input
              type={type}
              value={source[key]}
              onChange={(e) => setSource({ ...source, [key]: e.target.value })}
            />
          </label>
        ))}
      </div>
      <p className="note">Without a date it replaces nothing that is in the wiki already.</p>
    </Form>
  );
}

export function CorrectDialog({ page, line, ...props }: Omit<Correction, "text"> & Common) {
  const { token } = useApp().boot;
  const [text, setText] = useState("");
  return (
    <Form
      {...props}
      title="Correct"
      send="Send"
      submit={() => correctWiki({ text, page, line }, token)}
    >
      {page && <p className="note">{page}</p>}
      {line && (
        <blockquote>
          <Line text={line} />
        </blockquote>
      )}
      <label className="control">
        What is right
        <textarea rows={5} required value={text} onChange={(e) => setText(e.target.value)} />
      </label>
    </Form>
  );
}
