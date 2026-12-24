import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";

type WsListener = ((event: { data: string }) => void) | null;

class MockWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;

  static instances: MockWebSocket[] = [];

  readonly url: string;
  readyState: number = MockWebSocket.CONNECTING;
  onmessage: WsListener = null;
  onopen: (() => void) | null = null;
  onclose: (() => void) | null = null;
  onerror: (() => void) | null = null;
  sent: string[] = [];

  constructor(url: string) {
    this.url = url;
    MockWebSocket.instances.push(this);
  }

  open(): void {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }

  send(data: string): void {
    this.sent.push(data);
  }

  close(): void {
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.();
  }

  emitJson(payload: unknown): void {
    this.onmessage?.({ data: JSON.stringify(payload) });
  }
}

function latestSocket(): MockWebSocket {
  const socket = MockWebSocket.instances.at(-1);
  if (!socket) {
    throw new Error("Nessuna istanza MockWebSocket creata");
  }
  return socket;
}

describe("hud/src/App.tsx", () => {
  beforeEach(() => {
    MockWebSocket.instances = [];
    vi.stubGlobal("WebSocket", MockWebSocket);
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("renderizza banner Teams con join_url https valido e deduplica per event_id", () => {
    render(<App />);
    const ws = latestSocket();

    const alertPayload = {
      type: "proactive_alert",
      category: "teams_meeting",
      event_id: "evt-teams-1",
      title: "Daily Architettura",
      message: "Inizia tra 5 minuti",
      starts_at: "2026-12-24T16:00:00Z",
      join_url: "https://teams.microsoft.com/l/meetup-join/19%3ameeting_abc",
    };

    act(() => {
      ws.emitJson(alertPayload);
      ws.emitJson(alertPayload); // duplicato per event_id
    });

    const teamsSection = screen.getByLabelText("Call Teams imminenti");
    expect(within(teamsSection).getAllByText("Daily Architettura")).toHaveLength(1);
    expect(within(teamsSection).getByText("Inizia tra 5 minuti")).toBeInTheDocument();

    const joinLink = within(teamsSection).getByRole("link", { name: "Entra in call" });
    expect(joinLink).toHaveAttribute("href", alertPayload.join_url);
    expect(joinLink).toHaveAttribute("target", "_blank");
    expect(joinLink).toHaveAttribute("rel", "noopener noreferrer");

    fireEvent.click(within(teamsSection).getByRole("button", { name: "Chiudi" }));
    expect(screen.queryByLabelText("Call Teams imminenti")).not.toBeInTheDocument();
  });

  it("non espone link pericolosi (javascript: / http:) nel banner Teams", () => {
    const { container } = render(<App />);
    const ws = latestSocket();

    act(() => {
      ws.emitJson({
        type: "proactive_alert",
        category: "teams_meeting",
        event_id: "evt-teams-bad",
        title: "Link Non Sicuro",
        message: "Tentativo schema non https",
        join_url: "javascript:alert(1)",
      });
    });

    expect(screen.getByText("Link Non Sicuro")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Entra in call" })).not.toBeInTheDocument();
    expect(container.querySelector('a[href^="javascript:"]')).toBeNull();
    expect(container.querySelector('a[href^="http://"]')).toBeNull();
  });

  it("gestisce card sveglia proactive_alert e dismiss con OK", () => {
    render(<App />);
    const ws = latestSocket();

    act(() => {
      ws.emitJson({
        type: "proactive_alert",
        category: "alarm",
        job_id: "alarm-0700",
        message: "Sono le 07:00",
      });
    });

    const alarmSection = screen.getByLabelText("Sveglie e promemoria");
    expect(within(alarmSection).getByText("Sono le 07:00")).toBeInTheDocument();

    fireEvent.click(within(alarmSection).getByRole("button", { name: "OK" }));
    expect(screen.queryByLabelText("Sveglie e promemoria")).not.toBeInTheDocument();
  });

  it("mostra card pending_action con preview.body e invia confirm_action (Conferma / Annulla)", () => {
    render(<App />);
    const ws = latestSocket();

    act(() => {
      ws.open();
      ws.emitJson({
        type: "pending_action",
        action_id: "act-mail-42",
        summary: "Invia email a team@enablit.cloud",
        preview: {
          to: "team@enablit.cloud",
          subject: "Rilascio Eva v0.1",
          body: "Oggetto: Rilascio Eva v0.1",
        },
      });
    });

    expect(screen.getByText("Invia email a team@enablit.cloud")).toBeInTheDocument();
    expect(screen.getByText("Oggetto: Rilascio Eva v0.1")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Conferma" }));
    expect(ws.sent).toHaveLength(1);
    expect(JSON.parse(ws.sent[0])).toEqual({
      type: "confirm_action",
      action_id: "act-mail-42",
      approved: true,
    });

    act(() => {
      ws.emitJson({
        type: "pending_action",
        action_id: "act-mail-43",
        summary: "Invia report esterno",
        preview: { body: "Allegato: dump.sql" },
      });
    });

    const secondCard = screen
      .getByText("Invia report esterno")
      .closest(".eva-card") as HTMLElement;
    fireEvent.click(within(secondCard).getByRole("button", { name: "Annulla" }));
    expect(JSON.parse(ws.sent.at(-1) ?? "{}")).toEqual({
      type: "confirm_action",
      action_id: "act-mail-43",
      approved: false,
    });
  });
});