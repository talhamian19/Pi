"use client";
import { useEffect, useRef, useCallback } from "react";
import { useMarketStore } from "@/store/useMarketStore";
import type { WSMessage, Tick, Signal } from "@/types";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";
const RECONNECT_DELAY = 3000;
const PING_INTERVAL = 30000;

export function useWebSocket() {
  const ws = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<NodeJS.Timeout>();
  const pingTimer = useRef<NodeJS.Timeout>();
  const { setTick, addSignal, updateSignal, setWsConnected } = useMarketStore();

  const connect = useCallback(() => {
    if (ws.current?.readyState === WebSocket.OPEN) return;

    try {
      ws.current = new WebSocket(`${WS_URL}/ws`);

      ws.current.onopen = () => {
        setWsConnected(true);
        // Start ping to keep connection alive
        pingTimer.current = setInterval(() => {
          if (ws.current?.readyState === WebSocket.OPEN) {
            ws.current.send(JSON.stringify({ type: "ping" }));
          }
        }, PING_INTERVAL);
      };

      ws.current.onclose = () => {
        setWsConnected(false);
        clearInterval(pingTimer.current);
        reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY);
      };

      ws.current.onerror = () => {
        ws.current?.close();
      };

      ws.current.onmessage = (event) => {
        try {
          const msg: WSMessage = JSON.parse(event.data);
          handleMessage(msg);
        } catch (e) {
          console.error("WS parse error", e);
        }
      };
    } catch (e) {
      reconnectTimer.current = setTimeout(connect, RECONNECT_DELAY);
    }
  }, [setTick, addSignal, updateSignal, setWsConnected]);

  function handleMessage(msg: WSMessage) {
    switch (msg.type) {
      case "tick":
        setTick(msg.data as Tick);
        break;
      case "new_signal":
        addSignal(msg.data as Signal);
        break;
      case "signal_update":
        if (msg.signal_id) {
          updateSignal(msg.signal_id, msg.data as Partial<Signal>);
        }
        break;
    }
  }

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      clearInterval(pingTimer.current);
      ws.current?.close();
    };
  }, [connect]);
}
