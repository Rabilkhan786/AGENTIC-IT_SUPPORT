import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Chat } from '@/pages/Chat';

/**
 * Core application routes for the AI Assistant interface.
 */
export function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<Chat />} />
      <Route path="/chat" element={<Chat />} />
      <Route path="/chat/:conversationId" element={<Chat />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

/**
 * Root application component wrapping browser routing.
 */
export function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}

export default App;

