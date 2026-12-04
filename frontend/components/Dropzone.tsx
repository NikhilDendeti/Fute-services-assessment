"use client";

import { useRef, useState } from "react";
import { Button, Spinner } from "./ui";

const ALLOWED = [".txt", ".pdf"];

function validate(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ALLOWED.some((ext) => name.endsWith(ext))) return "Only .txt and text-based .pdf files are accepted.";
  if (file.size === 0) return "That file is empty.";
  return null;
}

export function Dropzone({ onUpload, busy }: { onUpload: (file: File) => void; busy: boolean }) {
  const input = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [hover, setHover] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  function pick(f: File | undefined) {
    if (!f) return;
    const issue = validate(f);
    setProblem(issue);
    setFile(issue ? null : f);
  }

  return (
    <div>
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setHover(true);
        }}
        onDragLeave={() => setHover(false)}
        onDrop={(e) => {
          e.preventDefault();
          setHover(false);
          pick(e.dataTransfer.files?.[0]);
        }}
        className={`border border-dashed px-4 py-6 text-center transition ${hover ? "border-brand bg-sand/40" : "border-sand"}`}
      >
        <input
          ref={input}
          type="file"
          accept=".txt,.pdf,text/plain,application/pdf"
          className="sr-only"
          aria-label="Choose a brief to upload"
          onChange={(e) => pick(e.target.files?.[0])}
        />
        {file ? (
          <p className="text-sm">
            <span className="font-medium">{file.name}</span> <span className="text-smoke">· {(file.size / 1024).toFixed(1)} KB</span>
          </p>
        ) : (
          <p className="text-sm text-smoke">
            Drop the revised brief here, or{" "}
            <button type="button" className="font-medium text-brand underline" onClick={() => input.current?.click()}>
              choose a file
            </button>
            <span className="mt-1 block text-xs">.txt or text-based .pdf</span>
          </p>
        )}
      </div>
      {problem && (
        <p role="alert" className="mt-2 text-xs text-fute">
          {problem}
        </p>
      )}
      {file && (
        <div className="mt-3 flex gap-2">
          <Button
            disabled={busy}
            onClick={() => {
              onUpload(file);
              setFile(null);
              if (input.current) input.current.value = "";
            }}
          >
            {busy ? (
              <>
                <Spinner /> Reading brief
              </>
            ) : (
              "Upload as new version"
            )}
          </Button>
          <Button variant="ghost" disabled={busy} onClick={() => setFile(null)}>
            Cancel
          </Button>
        </div>
      )}
    </div>
  );
}
