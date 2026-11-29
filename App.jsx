import { useEffect, useState } from "react";
import { Activity, LayoutDashboard, Dumbbell, FileText, LogOut, Plus, Check, Trash2, Sparkles, Clock, Flame, Menu, X } from "lucide-react";

const API = "http://127.0.0.1:8000";
const request = async (path, token, options = {}) => {
  const res = await fetch(`${API}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(options.headers || {}) }
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || "Something went wrong");
  return data;
};

export default function App() {
  const [token, setToken] = useState(localStorage.getItem("fit_token") || "");
  const [user, setUser] = useState(null);
  const [page, setPage] = useState("dashboard");
  const [authMode, setAuthMode] = useState("login");
  const [auth, setAuth] = useState({ name: "", email: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [exercises, setExercises] = useState([]);
  const [dashboard, setDashboard] = useState(null);
  const [report, setReport] = useState("");
  const [reportSource, setReportSource] = useState("");
  const [mobileOpen, setMobileOpen] = useState(false);

  const loadApp = async (t = token) => {
    const me = await request("/api/auth/me", t);
    setUser(me.user);
    const [list, stats] = await Promise.all([request("/api/exercises", t), request("/api/dashboard", t)]);
    setExercises(list);
    setDashboard(stats);
  };

  useEffect(() => {
    if (token) loadApp(token).catch(() => logout());
  }, [token]);

  const logout = () => {
    localStorage.removeItem("fit_token");
    setToken(""); setUser(null); setDashboard(null); setExercises([]); setPage("dashboard");
  };

  const submitAuth = async (e) => {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const endpoint = authMode === "login" ? "/api/auth/login" : "/api/auth/signup";
      const payload = authMode === "login" ? { email: auth.email, password: auth.password } : auth;
      const result = await request(endpoint, "", { method: "POST", body: JSON.stringify(payload) });
      localStorage.setItem("fit_token", result.token);
      setToken(result.token);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };

  const refresh = async () => {
    const [list, stats] = await Promise.all([request("/api/exercises", token), request("/api/dashboard", token)]);
    setExercises(list); setDashboard(stats);
  };

  const toggleExercise = async (exercise) => {
    setError(""); setNotice("");
    try {
      if (exercise.selected) await request(`/api/exercises/${exercise.id}`, token, { method: "DELETE" });
      else await request("/api/exercises/select", token, { method: "POST", body: JSON.stringify({ exercise_id: exercise.id }) });
      await refresh();
      setNotice(exercise.selected ? "Exercise removed from your plan." : "Exercise added to your plan.");
    } catch (err) { setError(err.message); }
  };

  const completeWorkout = async () => {
    try {
      await request("/api/workouts/complete", token, { method: "POST", body: JSON.stringify({ minutes: 20 }) });
      await refresh(); setNotice("20-minute workout session recorded.");
    } catch (err) { setError(err.message); }
  };

  const generateReport = async () => {
    setBusy(true); setError(""); setReport("");
    try {
      const data = await request("/api/coaching-report", token, { method: "POST" });
      setReport(data.report); setReportSource(data.source);
    } catch (err) { setError(err.message); }
    finally { setBusy(false); }
  };

  if (!token || !user) {
    return <div className="auth-shell">
      <div className="auth-art">
        <div className="brand"><span className="brand-mark"><Activity size={21}/></span> FitFlow</div>
        <div className="art-copy"><span className="eyebrow">YOUR PERSONAL FITNESS SPACE</span><h1>Small steps.<br/><em>Stronger you.</em></h1><p>Build a routine that fits your life. Choose exercises, track your sessions and get clear coaching feedback.</p></div>
        <div className="art-bottom"><span>MOVE WITH PURPOSE</span><span>01 / 04</span></div>
      </div>
      <div className="auth-panel">
        <div className="auth-card">
          <div className="mobile-brand brand"><span className="brand-mark"><Activity size={21}/></span> FitFlow</div>
          <span className="eyebrow">WELCOME TO FITFLOW</span>
          <h2>{authMode === "login" ? "Welcome back" : "Create your account"}</h2>
          <p className="muted">{authMode === "login" ? "Log in to continue your fitness journey." : "Set up your account to create your workout plan."}</p>
          <form onSubmit={submitAuth} className="form">
            {authMode === "signup" && <label>Full name<input required minLength="2" value={auth.name} onChange={e=>setAuth({...auth,name:e.target.value})} placeholder="Your name"/></label>}
            <label>Email address<input required type="email" value={auth.email} onChange={e=>setAuth({...auth,email:e.target.value})} placeholder="you@example.com"/></label>
            <label>Password<input required minLength="6" type="password" value={auth.password} onChange={e=>setAuth({...auth,password:e.target.value})} placeholder="At least 6 characters"/></label>
            {error && <div className="alert error">{error}</div>}
            <button className="primary full" disabled={busy}>{busy ? "Please wait..." : authMode === "login" ? "Log in" : "Create account"}</button>
          </form>
          <p className="switch-auth">{authMode === "login" ? "New to FitFlow?" : "Already have an account?"} <button onClick={()=>{setAuthMode(authMode==="login"?"signup":"login");setError("");}}> {authMode === "login" ? "Create account" : "Log in"}</button></p>
        </div>
      </div>
    </div>;
  }

  const nav = [
    { id: "dashboard", label: "Dashboard", icon: LayoutDashboard },
    { id: "exercises", label: "Exercise library", icon: Dumbbell },
    { id: "report", label: "Coaching report", icon: FileText },
  ];
  const selected = exercises.filter(e=>e.selected);

  return <div className="app-shell">
    <aside className={`sidebar ${mobileOpen ? "open" : ""}`}>
      <div className="brand"><span className="brand-mark"><Activity size={21}/></span> FitFlow <button className="close-nav" onClick={()=>setMobileOpen(false)}><X/></button></div>
      <div className="side-label">WORKSPACE</div>
      <nav>{nav.map(item=><button key={item.id} className={`nav-item ${page===item.id?"active":""}`} onClick={()=>{setPage(item.id);setMobileOpen(false);setError("");}}><item.icon size={18}/>{item.label}</button>)}</nav>
      <div className="sidebar-bottom"><div className="user-mini"><div className="avatar">{user.name?.[0]?.toUpperCase()}</div><div><strong>{user.name}</strong><small>Member</small></div></div><button className="logout" onClick={logout}><LogOut size={17}/> Log out</button></div>
    </aside>
    {mobileOpen && <div className="scrim" onClick={()=>setMobileOpen(false)} />}
    <main className="main">
      <header className="topbar"><button className="menu-btn" onClick={()=>setMobileOpen(true)}><Menu/></button><div className="crumb">Workspace <span>/</span> {nav.find(n=>n.id===page)?.label}</div><div className="top-user"><span className="status-dot"/> Your fitness space</div></header>
      <div className="content">
        {error && <div className="alert error">{error}<button onClick={()=>setError("")}>×</button></div>}
        {notice && <div className="alert success">{notice}<button onClick={()=>setNotice("")}>×</button></div>}

        {page==="dashboard" && <div className="fade-in">
          <div className="page-heading"><div><span className="eyebrow">YOUR OVERVIEW</span><h1>Good to see you, {user.name.split(" ")[0]}.</h1><p className="muted">A little progress each day adds up to big results.</p></div><button className="primary" onClick={()=>setPage("exercises")}><Plus size={17}/> Build my plan</button></div>
          <div className="welcome-banner"><div><span className="banner-tag">KEEP SHOWING UP</span><h2>Consistency is your<br/>strongest workout.</h2><p>Choose a few movements, focus on form, and make today count.</p></div><div className="banner-icon"><Activity size={76}/></div></div>
          <div className="stats-grid">
            <Stat icon={Dumbbell} label="Planned exercises" value={dashboard?.selected_count ?? 0} note="In your current plan"/>
            <Stat icon={Flame} label="Workouts completed" value={dashboard?.workouts_completed ?? 0} note="Recorded sessions"/>
            <Stat icon={Clock} label="Active minutes" value={dashboard?.total_minutes ?? 0} note="Total recorded time"/>
          </div>
          <div className="section-head"><div><h2>Your exercise plan</h2><p className="muted">The movements you have selected.</p></div><button className="text-btn" onClick={()=>setPage("exercises")}>Browse exercises →</button></div>
          {selected.length ? <div className="exercise-grid">{selected.slice(0,3).map(e=><ExerciseCard key={e.id} exercise={e} compact onToggle={toggleExercise}/>)}</div> : <div className="empty"><div className="empty-icon"><Dumbbell/></div><h3>Your plan starts here</h3><p>Choose exercises from the library to build your personal plan.</p><button className="primary" onClick={()=>setPage("exercises")}>Explore exercises</button></div>}
          <div className="complete-row"><div><strong>Finished a workout?</strong><p className="muted">Record a 20-minute session to update your dashboard.</p></div><button className="secondary" onClick={completeWorkout}><Check size={17}/> Record workout</button></div>
        </div>}

        {page==="exercises" && <div className="fade-in">
          <div className="page-heading"><div><span className="eyebrow">MOVE YOUR WAY</span><h1>Exercise library</h1><p className="muted">Explore movements and add the ones you want in your plan.</p></div><div className="count-pill">{selected.length} selected</div></div>
          <div className="library-note"><Sparkles size={19}/><span>Start with a comfortable level. You can update your plan whenever you like.</span></div>
          <div className="exercise-grid">{exercises.map(e=><ExerciseCard key={e.id} exercise={e} onToggle={toggleExercise}/>)}</div>
        </div>}

        {page==="report" && <div className="fade-in">
          <div className="page-heading"><div><span className="eyebrow">PERSONALIZED INSIGHTS</span><h1>Coaching report</h1><p className="muted">A simple review of your exercise plan and recorded activity.</p></div></div>
          <div className="report-intro"><div className="report-icon"><Sparkles size={25}/></div><div><h2>Your next step, made clearer.</h2><p>Generate feedback based on your selected exercises and workout history.</p></div></div>
          <button className="primary generate-btn" disabled={busy || selected.length===0} onClick={generateReport}>{busy ? "Generating..." : <><Sparkles size={17}/> Generate coaching report</>}</button>
          {selected.length===0 && <p className="muted helper">Select at least one exercise before generating a report.</p>}
          {report && <div className="report-card"><div className="report-card-head"><div><span className="eyebrow">YOUR REPORT</span><h2>Fitness coaching insights</h2></div><span className="source-pill">{reportSource==="llm"?"AI generated":"Coaching logic"}</span></div><div className="report-body">{report.split("\n").map((line,i)=>line.startsWith("## ")?<h3 key={i}>{line.replace("## ","")}</h3>:line.startsWith("- ")?<p className="report-bullet" key={i}>• {line.slice(2)}</p>:line?<p key={i}>{line}</p>:<div className="line-space" key={i}/>)}</div></div>}
          <p className="disclaimer">Fitness guidance is general information and is not a substitute for advice from a qualified health professional.</p>
        </div>}
      </div>
    </main>
  </div>;
}

function Stat({icon:Icon,label,value,note}) {
  return <div className="stat-card"><div className="stat-top"><span>{label}</span><span className="stat-icon"><Icon size={18}/></span></div><strong>{value}</strong><small>{note}</small></div>;
}
function ExerciseCard({exercise:e,onToggle,compact=false}) {
  const colors = {Strength:"lavender",Core:"mint",Cardio:"peach"};
  return <article className={`exercise-card ${compact?"compact":""}`}><div className={`exercise-art ${colors[e.category]||"lavender"}`}><span>{e.category}</span><Dumbbell size={compact?27:34}/></div><div className="exercise-info"><div className="exercise-meta"><span>{e.difficulty}</span><span><Clock size={13}/> {e.duration} min</span></div><h3>{e.name}</h3><p>{e.description}</p><button className={e.selected?"selected-btn":"add-btn"} onClick={()=>onToggle(e)}>{e.selected?<><Check size={16}/> Added to plan</>:<><Plus size={16}/> Add to plan</>}</button></div></article>;
}
