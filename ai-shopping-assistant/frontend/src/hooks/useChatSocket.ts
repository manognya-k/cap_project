import { useEffect, useRef, useState } from "react";
import { api, ChatResponse, websocketUrl } from "../lib/api";

type OutboundMessage = {
  message: string;
  language: string;
  context: {
    current_page: string;
    previous_query: string | null;
    cart_value: number;
    intent_history: string[];
    comparison_ids: string[];
  };
};

export function useChatSocket(sessionId: string, token: string | null) {
  const socketRef = useRef<WebSocket | null>(null);
  const [latestResponse, setLatestResponse] = useState<ChatResponse | null>(null);
  const [connected, setConnected] = useState(false);
  const [transport, setTransport] = useState<"socket" | "http">("http");

  useEffect(() => {
    if (!token) {
      return;
    }

    const socket = new WebSocket(websocketUrl(sessionId, token));
    socketRef.current = socket;

    socket.onopen = () => {
      setConnected(true);
      setTransport("socket");
    };
    socket.onclose = () => setConnected(false);
    socket.onerror = () => setConnected(false);
    socket.onmessage = (event) => {
      const payload = JSON.parse(event.data) as ChatResponse;
      setLatestResponse(payload);
    };

    return () => {
      socket.close();
    };
  }, [sessionId, token]);

  async function sendMessage(payload: OutboundMessage, customerId: string) {
    if (socketRef.current && socketRef.current.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify(payload));
      setTransport("socket");
      return;
    }

    if (!token) {
      return;
    }

    const response = await api.queryChat(token, {
      session_id: sessionId,
      customer_id: customerId,
      message: payload.message,
      language: payload.language,
      context: payload.context,
    });
    setLatestResponse(response);
    setTransport("http");
  }

  return { latestResponse, connected, transport, sendMessage };
}
