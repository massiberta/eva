import { useEffect, useMemo, useRef, useState } from "react";
import "./styles.css";

type AssistantState = "idle" | "listening" | "thinking" | "speaking";

interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
}

interface PendingActionCard {
  action_id: string;
  summary: string;
  preview?: {
    to?: string;
    subject?: string;
    body?: string;
    provider?: string;
  };
}

interface ProactiveAlert {
  id: string;
  category: "alarm" | "teams_meeting" | string;
  message: string;
  title?: string;
  starts_at?: string;
  join_url?: string | null;
  fired_at?: string;
  event_id?: string;
  job_id?: string;
}

interface InboundWsEvent {
  type:
    | "state"
    | "assistant_message"
    | "pending_action"
    | "action_resolved"
    | "proactive_alert";
  state?: AssistantState;
  text?: string;
  action_id?: string;
  summary?: string;
  preview?: PendingActionCard["preview"];
  approved?: boolean;
  category?: string;
  message?: string;
  title?: string;
  starts_at?: string;
  join_url?: string | null;
  fired_at?: string;
  event_id?: string;
  job_id?: string;
}

const WS_URL = import.meta.env.VITE_EVA_WS_URL ?? "ws://127.0.0.1:8000/ws/hud";

function isSafeJoinUrl(url: string | null | undefined): url is string {
  if (!url) {
    return false;
  }
  try {
    const parsed = new URL(url);
    return parsed.protocol === "https:";
  } catch {
    return false;
  }
}

export function App() {
  const wsRef = useRef<WebSocket | null>(null);
  const [connected, setConnected] = useState(false);
  const [state, setState] = useState<AssistantState>("idle");
  const [inputText, setInputText] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pendingActions, setPendingActions] = useState<PendingActionCard[]>([]);
  const [alerts, setAlerts] = useState<ProactiveAlert[]>([]);

  useEffect(() => {
    const ws = new WebSocket(WS_URL);
    wsRef.current = ws;

    ws.onopen = () => {
      setConnected(true);
    };

    ws.onclose = () => {
      setConnected(false);
    };

    ws.onmessage = (event) => {
      let data: InboundWsEvent;
      try {
        data = JSON.parse(event.data) as InboundWsEvent;
      } catch {
        return;
      }

      switch (data.type) {
        case "state":
          if (data.state) {
            setState(data.state);
          }
          break;

        case "assistant_message":
          if (data.text) {
            setMessages((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                text: data.text ?? "",
              },
            ]);
          }
          break;

        case "pending_action":
          if (data.action_id && data.summary) {
            const actionId = data.action_id;
            setPendingActions((prev) => {
              if (prev.some((item) => item.action_id === actionId)) {
                return prev;
              }
              return [
                ...prev,
                {
                  action_id: actionId,
                  summary: data.summary ?? "",
                  preview: data.preview,
                },
              ];
            });
          }
          break;

        case "action_resolved":
          if (data.action_id) {
            setPendingActions((prev) =>
              prev.filter((item) => item.action_id !== data.action_id),
            );
            setMessages((prev) => [
              ...prev,
              {
                id: crypto.randomUUID(),
                role: "system",
                text: data.approved
                  ? `Azione ${data.action_id} confermata ed eseguita.`
                  : `Azione ${data.action_id} annullata.`,
              },
            ]);
          }
          break;

        case "proactive_alert": {
          const alertId =
            data.event_id ?? data.job_id ?? crypto.randomUUID();
          const category = data.category ?? "alarm";
          const alert: ProactiveAlert = {
            id: alertId,
            category,
            message: data.message ?? "Notifica proattiva da Eva",
            title: data.title,
            starts_at: data.starts_at,
            join_url: data.join_url,
            fired_at: data.fired_at,
            event_id: data.event_id,
            job_id: data.job_id,
          };

          setAlerts((prev) => {
            const withoutDup = prev.filter((item) => item.id !== alertId);
            return [alert, ...withoutDup];
          });
          break;
        }
      }
    };

    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, []);

  const sendWs = (payload: Record<string, unknown>) => {
    const ws = wsRef.current;
    if (!ws || ws.readyState !== WebSocket.OPEN) {
      return;
    }
    ws.send(JSON.stringify(payload));
  };

  const handleSendText = () => {
    const trimmed = inputText.trim();
    if (!trimmed) {
      return;
    }
    setMessages((prev) => [
      ...prev,
      { id: crypto.randomUUID(), role: "user", text: trimmed },
    ]);
    sendWs({ type: "user_text", text: trimmed });
    setInputText("");
  };

  const handleConfirmAction = (actionId: string, approved: boolean) => {
    sendWs({ type: "confirm_action", action_id: actionId, approved });
  };

  const dismissAlert = (alertId: string) => {
    setAlerts((prev) => prev.filter((item) => item.id !== alertId));
  };

  const teamsAlerts = useMemo(
    () => alerts.filter((a) => a.category === "teams_meeting"),
    [alerts],
  );
  const alarmAlerts = useMemo(
    () => alerts.filter((a) => a.category !== "teams_meeting"),
    [alerts],
  );

  return (
    <main className="eva-hud">
      <header className="eva-header">
        <div className={`eva-orb state-${state}`} aria-label={`Stato: ${state}`} />
        <div>
          <strong>Eva</strong>
          <span className="eva-status">
            {connected ? `Connessa · ${state}` : "Disconnessa"}
          </span>
        </div>
        <div className="eva-ptt">
          <button
            type="button"
            onMouseDown={() => sendWs({ type: "ptt_start" })}
            onMouseUp={() => sendWs({ type: "ptt_stop" })}
            disabled={!connected}
          >
            PTT
          </button>
        </div>
      </header>

      {/* Banner call Teams imminenti */}
      {teamsAlerts.length > 0 && (
        <section className="eva-teams-banners" aria-label="Call Teams imminenti">
          {teamsAlerts.map((alert) => (
            <div key={alert.id} className="eva-banner teams">
              <div className="eva-banner-body">
                <strong>{alert.title ?? "Call Teams imminente"}</strong>
                <p>{alert.message}</p>
                {alert.starts_at && (
                  <small>Inizio: {new Date(alert.starts_at).toLocaleTimeString()}</small>
                )}
              </div>
              <div className="eva-banner-actions">
                {isSafeJoinUrl(alert.join_url) && (
                  <a
                    href={alert.join_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="eva-join-btn"
                  >
                    Entra in call
                  </a>
                )}
                <button type="button" onClick={() => dismissAlert(alert.id)}>
                  Chiudi
                </button>
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Sveglie e promemoria parlanti */}
      {alarmAlerts.length > 0 && (
        <section className="eva-alarm-cards" aria-label="Sveglie e promemoria">
          {alarmAlerts.map((alert) => (
            <div key={alert.id} className="eva-banner alarm">
              <div>
                <strong>Sveglia / Promemoria</strong>
                <p>{alert.message}</p>
              </div>
              <button type="button" onClick={() => dismissAlert(alert.id)}>
                OK
              </button>
            </div>
          ))}
        </section>
      )}

      {/* Conferme human-in-the-loop (es. invio email) */}
      {pendingActions.length > 0 && (
        <section className="eva-pending-list" aria-label="Azioni in attesa di conferma">
          {pendingActions.map((card) => (
            <div key={card.action_id} className="eva-card">
              <strong>Conferma richiesta</strong>
              <p>{card.summary}</p>
              {card.preview?.body && (
                <pre className="eva-preview">{card.preview.body}</pre>
              )}
              <div className="eva-card-actions">
                <button
                  type="button"
                  onClick={() => handleConfirmAction(card.action_id, true)}
                >
                  Conferma
                </button>
                <button
                  type="button"
                  onClick={() => handleConfirmAction(card.action_id, false)}
                >
                  Annulla
                </button>
              </div>
            </div>
          ))}
        </section>
      )}

      {/* Console testuale */}
      <section className="eva-log" aria-label="Conversazione">
        {messages.map((msg) => (
          <div key={msg.id} className={`eva-msg role-${msg.role}`}>
            <span>{msg.text}</span>
          </div>
        ))}
      </section>

      <footer className="eva-composer">
        <input
          type="text"
          value={inputText}
          placeholder="Scrivi a Eva..."
          onChange={(e) => setInputText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              handleSendText();
            }
          }}
        />
        <button type="button" onClick={handleSendText} disabled={!connected}>
          Invia
        </button>
      </footer>
    </main>
  );
}

export default App;