import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import "@fontsource/outfit/400.css";
import "@fontsource/outfit/500.css";
import "@fontsource/outfit/600.css";
import "@fontsource/outfit/700.css";
import "./styles.css";
import { Layout } from "./components/Layout";
import { Empty } from "./components/ui";
import { AppProvider, useApp } from "./state";
import Changes from "./pages/Changes";
import Dashboard from "./pages/Dashboard";
import Pages from "./pages/Pages";
import Projects from "./pages/Projects";
import Reports from "./pages/Reports";
import Settings from "./pages/Settings";
import Welcome from "./pages/Welcome";
import Opportunities from "./pages/Opportunities";
import Competitors from "./pages/Competitors";
import Research from "./pages/Research";
import logo from "./assets/img/logo.png";
import imgEngine from "./assets/img/engine-stopped.webp";

function Splash() {
  return (
    <div className="center" style={{ flexDirection: "column", gap: 22, background: "radial-gradient(40% 40% at 50% 45%, rgba(255,107,39,.18), rgba(20,20,21,0) 70%)" }}>
      <img src={logo} alt="" width={96} height={96} />
      <div style={{ fontSize: 22, fontWeight: 700 }}>SEO Studio</div>
      <div className="spin" role="status" aria-label="Starting" />
    </div>
  );
}

function Root() {
  const { status, error, sites, site, restart } = useApp();
  if (status === "starting") return <Splash />;
  if (status === "down") {
    return (
      <div className="center">
        <Empty img={imgEngine} title="The engine could not start" action={<button className="btn primary" onClick={restart}>Try again</button>}>
          {error}
        </Empty>
      </div>
    );
  }
  const need = (el: React.ReactNode) => (site ? <Layout>{el}</Layout> : <Navigate to="/welcome" replace />);
  return (
    <Routes>
      <Route path="/welcome" element={<Welcome />} />
      <Route path="/projects" element={<Layout><Projects /></Layout>} />
      <Route path="/dashboard" element={need(<Dashboard />)} />
      <Route path="/changes" element={need(<Changes />)} />
      <Route path="/reports" element={need(<Reports />)} />
      <Route path="/pages" element={need(<Pages />)} />
      <Route path="/opportunities" element={need(<Opportunities />)} />
      <Route path="/competitors" element={need(<Competitors />)} />
      <Route path="/research" element={need(<Research />)} />
      <Route path="/settings" element={<Layout><Settings /></Layout>} />
      <Route path="*" element={<Navigate to={sites.length ? "/dashboard" : "/welcome"} replace />} />
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <HashRouter>
      <AppProvider>
        <Root />
      </AppProvider>
    </HashRouter>
  </StrictMode>,
);
