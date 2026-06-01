import { useEffect, useRef, useState } from "react";

const apiBaseUrl =
  import.meta.env.REACT_APP_API_URL ||
  import.meta.env.VITE_API_URL ||
  "http://localhost:8000";

export function useMetricStream(storeId) {
  const [metrics, setMetrics] = useState(null);
  const [history, setHistory] = useState([]);
  const [status, setStatus] = useState("connecting");
  const eventSourceRef = useRef(null);
  const reconnectTimerRef = useRef(null);

  useEffect(() => {
    let closedByCleanup = false;

    function connect() {
      setStatus("connecting");
      const url = `${apiBaseUrl}/stores/${storeId}/stream`;
      const eventSource = new EventSource(url);
      eventSourceRef.current = eventSource;

      eventSource.onopen = () => {
        setStatus("live");
      };

      eventSource.onmessage = (event) => {
        const data = JSON.parse(event.data);
        setMetrics(data);
        setHistory((previous) => [
          ...previous.slice(-19),
          {
            ...data,
            time: new Date().toLocaleTimeString(),
          },
        ]);
      };

      eventSource.onerror = () => {
        eventSource.close();
        setStatus("reconnecting");
        if (!closedByCleanup) {
          reconnectTimerRef.current = setTimeout(connect, 3000);
        }
      };
    }

    connect();

    return () => {
      closedByCleanup = true;
      eventSourceRef.current?.close();
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
      }
    };
  }, [storeId]);

  return { metrics, history, status, apiBaseUrl };
}
