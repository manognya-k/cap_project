import { useEffect, useRef, useState } from "react";
import { ChatResponse, websocketUrl } from "../lib/api";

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

  useEffect(() => {
    if (!token) {
      return;
    }

    const socket = new WebSocket(websocketUrl(sessionId, token));
    socketRef.current = socket;

    socket.onopen = () => setConnected(true);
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

  function sendMessage(payload: OutboundMessage) {
    if (!socketRef.current || socketRef.current.readyState !== WebSocket.OPEN) {
      return;
    }
    socketRef.current.send(JSON.stringify(payload));
  }

  return { latestResponse, connected, sendMessage };
}
