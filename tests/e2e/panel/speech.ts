// The browser's speech recognition in the e2e. Headless Chromium has no real one, so before the page loads a spec puts
// this one in its place: a dictation listens a moment after it is asked, and the test says the words (`say`), ends
// the dictation (`endDictation`) or fails it (`failDictation`). Nothing leaves the browser: no recording and no request
// to transcribe it.
import type { Page } from '@playwright/test';

interface Sentence {
  isFinal: boolean;
  0: { transcript: string };
}

export interface SpeechRecognizer {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  onstart: (() => void) | null;
  onend: (() => void) | null;
  onerror: ((event: { error?: string }) => void) | null;
  onresult: ((event: { resultIndex: number; results: Sentence[] }) => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
  hear(words: string): void;
  fail(error: string): void;
  end(): void;
}

export interface SpeechLog {
  /** How many dictations were asked to listen. */
  starts: number;
  stops: number;
  aborts: number;
  /** The one listening now, if any. */
  current: SpeechRecognizer | null;
}

export interface SpeechBehaviour {
  /** How long the browser takes to ask for the microphone. */
  askMs?: number;
  /** The reason the browser refuses the microphone, if it does. */
  error?: string;
}

type Scope = { SpeechRecognition?: unknown; webkitSpeechRecognition?: unknown; __speech?: SpeechLog };

/** What the page's speech recognition has done; `page.evaluate(speechLog)` in a spec. */
export function speechLog(): SpeechLog {
  return (window as unknown as Scope).__speech ?? { starts: 0, stops: 0, aborts: 0, current: null };
}

/** Runs in the page. `askMs` is how long the browser takes to ask for the microphone; with `error`, the browser
 *  refuses it and every dictation fails with that reason (`not-allowed`: the microphone was not allowed). */
export function installSpeechRecognition({ askMs = 0, error }: SpeechBehaviour = {}): void {
  const log: SpeechLog = { starts: 0, stops: 0, aborts: 0, current: null };
  class Recognition implements SpeechRecognizer {
    declare lang: string;
    declare continuous: boolean;
    declare interimResults: boolean;
    declare onstart: (() => void) | null;
    declare onend: (() => void) | null;
    declare onerror: ((event: { error?: string }) => void) | null;
    declare onresult: ((event: { resultIndex: number; results: Sentence[] }) => void) | null;
    private asked = false;

    constructor() {
      this.lang = '';
      this.continuous = false;
      this.interimResults = false;
      this.onstart = null;
      this.onend = null;
      this.onerror = null;
      this.onresult = null;
    }

    start(): void {
      if (this.asked) throw new DOMException('This recognition is already started', 'InvalidStateError');
      this.asked = true;
      log.starts += 1;
      setTimeout(() => {
        if (error) {
          this.fail(error);
          this.end();
          return;
        }
        log.current = this;
        this.onstart?.();
      }, askMs);
    }

    stop(): void {
      log.stops += 1;
    }

    abort(): void {
      log.aborts += 1;
      this.fail('aborted');
      this.end();
    }

    hear(words: string): void {
      this.onresult?.({ resultIndex: 0, results: [{ isFinal: true, 0: { transcript: words } }] });
    }

    fail(error: string): void {
      this.onerror?.({ error });
    }

    end(): void {
      if (log.current === this) log.current = null;
      this.onend?.();
    }
  }
  const scope = window as unknown as Scope;
  scope.SpeechRecognition = Recognition;
  scope.webkitSpeechRecognition = Recognition;
  scope.__speech = log;
}

/** Puts the recognition in every page the browser opens from now on. Call it before the page loads. */
export async function installSpeech(page: Page, behaviour: SpeechBehaviour = {}): Promise<void> {
  await page.addInitScript(installSpeechRecognition, behaviour);
}

/** The browser understood `words` as a finished sentence. */
export function say(page: Page, words: string): Promise<void> {
  return page.evaluate((said: string) => {
    const log = (window as unknown as { __speech: SpeechLog }).__speech;
    if (!log?.current) throw new Error('No dictation is listening');
    log.current.hear(said);
  }, words);
}

/** The browser stopped listening, as it does after a tap on «Stop» or when nobody talks any more. */
export function endDictation(page: Page): Promise<void> {
  return page.evaluate(() => (window as unknown as { __speech: SpeechLog }).__speech?.current?.end());
}

/** The browser's recognition failed with `error`, as Chrome tells it (`network`, `not-allowed`, `no-speech`…). */
export function failDictation(page: Page, error: string): Promise<void> {
  return page.evaluate((why: string) => {
    const log = (window as unknown as { __speech: SpeechLog }).__speech;
    log.current?.fail(why);
    log.current?.end();
  }, error);
}
