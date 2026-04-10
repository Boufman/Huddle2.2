import { createContext, useContext, useState, useEffect, ReactNode } from "react";
import { BrowserRouter, Routes, Route, Navigate, Link, useNavigate } from "react-router-dom";
import axios from "axios";
import { Toaster } from "sonner";
import { toast } from "sonner";
// @ts-ignore
import NewWorkOrderPage from "./pages/NewWorkOrderPage";

// ── API Base URL ──────────────────────────────────────────────────────────────
export const API = "/api";

// ── Auth Context ──────────────────────────────────────────────────────────────
interface User {
  id: string;
  name: string;
  email: string;
  organization?: string;
  is_pro: boolean;
  wo_count: number;
  time_saved_minutes: number;
  created_at: string;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (name: string, email: string, password: string, organization?: string) => Promise<void>;
  logout: () => void;
  isLoading: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(localStorage.getItem("huddle_token"));
  const [isLoading, setIsLoading] = useState(true);

  // Restore session on mount
  useEffect(() => {
    const savedToken = localStorage.getItem("huddle_token");
    if (savedToken) {
      axios.get(`${API}/auth/me`, { headers: { Authorization: `Bearer ${savedToken}` } })
        .then(({ data }) => { setUser(data); setToken(savedToken); })
        .catch(() => { localStorage.removeItem("huddle_token"); setToken(null); })
        .finally(() => setIsLoading(false));
    } else {
      setIsLoading(false);
    }
  }, []);

  const login = async (email: string, password: string) => {
    const { data } = await axios.post(`${API}/auth/login`, { email, password });
    localStorage.setItem("huddle_token", data.access_token);
    setToken(data.access_token);
    setUser(data.user);
  };

  const register = async (name: string, email: string, password: string, organization?: string) => {
    const { data } = await axios.post(`${API}/auth/register`, { name, email, password, organization });
    localStorage.setItem("huddle_token", data.access_token);
    setToken(data.access_token);
    setUser(data.user);
  };

  const logout = () => {
    localStorage.removeItem("huddle_token");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, login, register, logout, isLoading }}>
      {children}
    </AuthContext.Provider>
  );
}

// ── Protected Route ───────────────────────────────────────────────────────────
function ProtectedRoute({ children }: { children: ReactNode }) {
  const { token, isLoading } = useAuth();
  if (isLoading) return <div className="flex items-center justify-center min-h-screen"><div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" /></div>;
  if (!token) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

// ── Login / Register Page ─────────────────────────────────────────────────────
function AuthPage() {
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", password: "", organization: "" });

  const handle = (e: React.FormEvent) => e.preventDefault();
  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => setForm(p => ({ ...p, [k]: e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      if (mode === "login") {
        await login(form.email, form.password);
      } else {
        await register(form.name, form.email, form.password, form.organization || undefined);
      }
      navigate("/dashboard");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-background p-4">
      <div className="w-full max-w-md space-y-6">
        {/* Logo */}
        <div className="text-center">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-primary text-white text-3xl font-bold mb-4">H</div>
          <h1 className="text-2xl font-bold">Huddle FSE</h1>
          <p className="text-muted-foreground text-sm mt-1">Field Service Engineering Debrief Tool</p>
        </div>

        {/* Tabs */}
        <div className="flex rounded-lg border border-border overflow-hidden">
          <button onClick={() => setMode("login")} className={`flex-1 py-2 text-sm font-medium transition-colors ${mode === "login" ? "bg-primary text-white" : "hover:bg-muted"}`}>Sign In</button>
          <button onClick={() => setMode("register")} className={`flex-1 py-2 text-sm font-medium transition-colors ${mode === "register" ? "bg-primary text-white" : "hover:bg-muted"}`}>Register</button>
        </div>

        {/* Form */}
        <form onSubmit={submit} className="space-y-4 bg-card border border-border rounded-xl p-6">
          {mode === "register" && (
            <>
              <div>
                <label className="text-sm font-medium block mb-1">Full Name</label>
                <input value={form.name} onChange={set("name")} required placeholder="Jane Smith" className="w-full h-11 px-3 rounded-md border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary" />
              </div>
              <div>
                <label className="text-sm font-medium block mb-1">Organization</label>
                <input value={form.organization} onChange={set("organization")} placeholder="Hospital / Company" className="w-full h-11 px-3 rounded-md border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary" />
              </div>
            </>
          )}
          <div>
            <label className="text-sm font-medium block mb-1">Email</label>
            <input type="email" value={form.email} onChange={set("email")} required placeholder="you@hospital.com" className="w-full h-11 px-3 rounded-md border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary" />
          </div>
          <div>
            <label className="text-sm font-medium block mb-1">Password</label>
            <input type="password" value={form.password} onChange={set("password")} required placeholder="••••••••" className="w-full h-11 px-3 rounded-md border border-input bg-background text-sm focus:outline-none focus:ring-2 focus:ring-primary" />
          </div>
          <button type="submit" disabled={loading} className="w-full h-11 rounded-md bg-primary text-white font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors">
            {loading ? "..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>
      </div>
    </div>
  );
}

// ── Dashboard Page ────────────────────────────────────────────────────────────
function DashboardPage() {
  const { user, logout, token } = useAuth();
  const navigate = useNavigate();
  const [workOrders, setWorkOrders] = useState<any[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) return;
    const headers = { Authorization: `Bearer ${token}` };
    Promise.all([
      axios.get(`${API}/workorders?limit=20`, { headers }),
      axios.get(`${API}/stats/dashboard`, { headers }),
    ]).then(([woRes, statsRes]) => {
      setWorkOrders(woRes.data);
      setStats(statsRes.data);
    }).catch(() => toast.error("Failed to load dashboard")).finally(() => setLoading(false));
  }, [token]);

  const riskColor = (r: string) =>
    r === "High" ? "text-red-400 bg-red-500/10" :
    r === "Medium" ? "text-amber-400 bg-amber-500/10" :
    "text-green-400 bg-green-500/10";

  if (loading) return <div className="flex items-center justify-center min-h-screen"><div className="animate-spin w-8 h-8 border-2 border-primary border-t-transparent rounded-full" /></div>;

  return (
    <div className="min-h-screen bg-background">
      {/* Nav */}
      <nav className="border-b border-border px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-primary text-white flex items-center justify-center font-bold text-sm">H</div>
          <span className="font-semibold">Huddle</span>
          {user?.is_pro && <span className="text-xs bg-amber-500/20 text-amber-400 px-2 py-0.5 rounded-full font-medium">PRO</span>}
        </div>
        <div className="flex items-center gap-3">
          <span className="text-sm text-muted-foreground hidden sm:block">{user?.name}</span>
          <button onClick={logout} className="text-sm text-muted-foreground hover:text-foreground transition-colors">Sign Out</button>
        </div>
      </nav>

      <div className="p-4 md:p-6 max-w-4xl mx-auto space-y-6">
        {/* Stats */}
        {stats && (
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              { label: "Total WOs", value: stats.total_work_orders, icon: "📋" },
              { label: "Completed", value: stats.completed_work_orders, icon: "✅" },
              { label: "Compliance", value: `${stats.compliance_rate}%`, icon: "🛡️" },
              { label: "Avg Time", value: stats.avg_duration_seconds ? `${Math.round(stats.avg_duration_seconds / 60)}m` : "—", icon: "⏱️" },
            ].map(({ label, value, icon }) => (
              <div key={label} className="bg-card border border-border rounded-xl p-4">
                <div className="text-2xl mb-1">{icon}</div>
                <div className="text-xl font-bold">{value}</div>
                <div className="text-xs text-muted-foreground">{label}</div>
              </div>
            ))}
          </div>
        )}

        {/* New WO Button */}
        <button onClick={() => navigate("/new")} className="w-full h-16 rounded-xl bg-primary text-white text-lg font-semibold hover:bg-primary/90 transition-colors flex items-center justify-center gap-2">
          <span className="text-xl">+</span> New Work Order
        </button>

        {/* WO List */}
        <div>
          <h2 className="font-semibold mb-3">Recent Work Orders</h2>
          {workOrders.length === 0 ? (
            <div className="text-center py-12 text-muted-foreground">
              <div className="text-4xl mb-3">📋</div>
              <p>No work orders yet.</p>
              <p className="text-sm mt-1">Create your first one above!</p>
            </div>
          ) : (
            <div className="space-y-2">
              {workOrders.map((wo) => (
                <div key={wo.id} className="bg-card border border-border rounded-xl p-4 flex items-center justify-between gap-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-medium text-sm">{wo.wo_id}</span>
                      <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${riskColor(wo.risk_level)}`}>{wo.risk_level}</span>
                      {wo.customer_signed && <span className="text-xs text-green-400">✍️ Signed</span>}
                    </div>
                    <p className="text-xs text-muted-foreground truncate mt-0.5">SN: {wo.serial_number} • {wo.model || "—"}</p>
                    <p className="text-xs text-muted-foreground">{new Date(wo.created_at).toLocaleDateString()}</p>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`text-xs px-2 py-1 rounded-lg font-medium ${wo.status === "completed" ? "bg-green-500/10 text-green-400" : "bg-amber-500/10 text-amber-400"}`}>
                      {wo.status}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ── App ───────────────────────────────────────────────────────────────────────
export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Toaster richColors position="top-right" />
        <Routes>
          <Route path="/login" element={<AuthPage />} />
          <Route path="/register" element={<AuthPage />} />
          <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
          <Route path="/new" element={<ProtectedRoute><NewWorkOrderPage /></ProtectedRoute>} />
          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
