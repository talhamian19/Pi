import axios from "axios";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export const api = axios.create({
  baseURL: `${API_URL}/api/v1`,
  headers: { "Content-Type": "application/json" },
});

api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("access_token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (err) => {
    if (err.response?.status === 401) {
      if (typeof window !== "undefined") {
        localStorage.removeItem("access_token");
      }
    }
    return Promise.reject(err);
  }
);

// Signal endpoints
export const signalApi = {
  getLive: () => api.get("/signals/live"),
  generate: (timeframe = "H1") => api.get(`/signals/generate?timeframe=${timeframe}`),
  list: (params?: Record<string, unknown>) => api.get("/signals", { params }),
  get: (id: string) => api.get(`/signals/${id}`),
  update: (id: string, data: Record<string, unknown>) => api.patch(`/signals/${id}`, data),
};

// Analytics endpoints
export const analyticsApi = {
  summary: (days = 30) => api.get(`/analytics/summary?days=${days}`),
  marketConditions: () => api.get("/analytics/market-conditions"),
};

// Market data endpoints
export const marketApi = {
  candles: (timeframe = "H1", count = 500) =>
    api.get(`/market/candles?timeframe=${timeframe}&count=${count}`),
  tick: () => api.get("/market/tick"),
  provider: () => api.get("/market/provider"),
};

// Backtest endpoints
export const backtestApi = {
  run: (data: Record<string, unknown>) => api.post("/backtests/run", data),
  get: (id: string) => api.get(`/backtests/${id}`),
  list: () => api.get("/backtests"),
};

// ML endpoints
export const mlApi = {
  info: () => api.get("/ml/model-info"),
  train: () => api.post("/ml/train"),
};

// Auth endpoints
export const authApi = {
  login: (email: string, password: string) =>
    api.post("/auth/login", { email, password }),
  register: (email: string, password: string, full_name?: string) =>
    api.post("/auth/register", { email, password, full_name }),
  me: () => api.get("/auth/me"),
  updateMe: (data: Record<string, unknown>) => api.patch("/auth/me", data),
};
