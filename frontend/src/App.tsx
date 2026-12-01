import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { AuthProvider, useAuth } from "./auth";
import { Loading } from "./components/badges";
import { Layout } from "./components/layout";
import { HomePage } from "./pages/home";
import { LoginPage } from "./pages/login";
import { NewSessionPage } from "./pages/new-session";
import { NoteEditorPage } from "./pages/note-editor";
import { RosterPage } from "./pages/roster";
import { SessionPage } from "./pages/session";

function AppRoutes() {
  const { state, signOut } = useAuth();
  if (state.status === "loading") return <main className="p-6"><Loading /></main>;
  if (state.status === "signed-out") {
    return (
      <Routes>
        <Route path="*" element={<LoginPage />} />
      </Routes>
    );
  }
  if (state.status === "no-access") {
    return (
      <main className="mx-auto max-w-md p-6 text-sm">
        <p className="mb-4">{state.message}</p>
        <button onClick={() => void signOut()} className="btn-secondary">Sign out</button>
      </main>
    );
  }
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="roster" element={<RosterPage />} />
        <Route path="sessions/new" element={<NewSessionPage />} />
        <Route path="sessions/:id" element={<SessionPage />} />
        <Route path="sessions/:id/notes/new" element={<NoteEditorPage />} />
        <Route path="sessions/:id/notes/:noteId" element={<NoteEditorPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
