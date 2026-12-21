# AI Assistant — Frontend

React + Vite + TypeScript + Tailwind CSS frontend interface for **AI Assistant**.

## Prerequisites

- **Node.js**: Active LTS (tested with Node `v24.13.0` and npm `11.8.0`)

## Getting Started

```bash
npm ci
npm run dev
```

## Available Scripts

- `npm run dev` — Start the local Vite development server
- `npm run build` — Run TypeScript project build checks and bundle for production
- `npm run lint` — Run ESLint across the frontend codebase
- `npm run typecheck` — Run strict TypeScript type checking (`tsc -b --noEmit`)
- `npm run test` — Run unit and component tests with Vitest
- `npm run test:e2e` — Run Playwright browser tests (`e2e/`)

## Architecture & API Boundary

- `src/components/`: `Header.tsx`, `WelcomeScreen.tsx`, `SuggestionCard.tsx`, `ChatInput.tsx`, `ChatMessages.tsx`, `Sidebar.tsx`
- `src/pages/Chat.tsx`: Main responsive chat workspace
- `src/services/chatApi.ts`: Separate API integration boundary (currently disconnected; no fake AI responses are generated)
- `src/app/App.tsx`: Application routing
