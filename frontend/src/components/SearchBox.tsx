import { LoaderCircle, Search } from "lucide-react";
import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import { searchPlaces, toErrorCode, type ErrorCode } from "../services/api";
import type { Place } from "../types";

const DEBOUNCE_MS = 300;
const MIN_CHARS = 2;

export function SearchBox({ onSelect }: { onSelect: (place: Place) => void }) {
  const { t, i18n } = useTranslation();
  const language = i18n.resolvedLanguage ?? "en";
  const listId = useId();
  const container = useRef<HTMLDivElement>(null);
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<Place[] | null>(null);
  const [error, setError] = useState<ErrorCode | null>(null);
  const [active, setActive] = useState(0);

  useEffect(() => {
    const term = query.trim();
    setResults(null);
    setError(null);
    setActive(0);
    if (term.length < MIN_CHARS) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      searchPlaces(term, language, controller.signal).then(setResults, (reason: unknown) => {
        if (!controller.signal.aborted) setError(toErrorCode(reason));
      });
    }, DEBOUNCE_MS);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query, language]);

  const select = (place: Place) => {
    onSelect(place);
    setQuery("");
    setOpen(false);
  };

  const onKeyDown = (event: KeyboardEvent) => {
    if (event.key === "Escape") setOpen(false);
    if (!results?.length) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      const step = event.key === "ArrowDown" ? 1 : -1;
      setActive((index) => (index + step + results.length) % results.length);
    }
    const choice = results[active];
    if (event.key === "Enter" && choice) select(choice);
  };

  const expanded = open && query.trim().length >= MIN_CHARS;
  const message = error
    ? t(`errors.${error}`)
    : results === null
      ? t("search.searching")
      : results.length === 0
        ? t("search.empty")
        : null;

  return (
    <div
      ref={container}
      className="relative w-full sm:w-72"
      onBlur={(event) => {
        if (!container.current?.contains(event.relatedTarget)) setOpen(false);
      }}
    >
      <Search aria-hidden size={16} className="absolute top-1/2 left-3 -translate-y-1/2 text-muted" />
      <input
        type="text"
        role="combobox"
        autoComplete="off"
        aria-label={t("search.label")}
        aria-expanded={expanded}
        aria-controls={listId}
        aria-activedescendant={expanded && results?.length ? `${listId}-${active}` : undefined}
        placeholder={t("search.placeholder")}
        value={query}
        onChange={(event) => {
          setQuery(event.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
        className="w-full rounded-lg bg-white py-2 pr-3 pl-9 text-ink placeholder:text-muted focus-visible:outline-white"
      />
      {expanded && (
        <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border border-line bg-white text-ink shadow-lg">
          {message && (
            <p role="status" className="flex items-center gap-2 px-3 py-2 text-sm text-muted">
              {results === null && !error && (
                <LoaderCircle aria-hidden size={14} className="animate-spin" />
              )}
              {message}
            </p>
          )}
          <ul id={listId} role="listbox" aria-label={t("search.label")}>
            {results?.map((place, index) => (
              <li
                key={`${place.latitude},${place.longitude}`}
                id={`${listId}-${index}`}
                role="option"
                aria-selected={index === active}
                onMouseEnter={() => setActive(index)}
                // Runs before the input's blur, which would close the list.
                onMouseDown={(event) => {
                  event.preventDefault();
                  select(place);
                }}
                className={`cursor-pointer px-3 py-2 ${index === active ? "bg-forest-50" : ""}`}
              >
                <span className="block font-medium">{place.name}</span>
                <span className="block text-sm text-muted">
                  {[place.admin1, place.country].filter(Boolean).join(", ")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
