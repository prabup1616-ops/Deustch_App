import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import colors from './colors.json';
import './index.css';
import App from './App';

// Single source of truth: project colors.json tokens to CSS variables on :root
const rootStyle = document.documentElement.style;
for (const [group, entries] of Object.entries(colors)) {
  for (const [key, value] of Object.entries(entries)) {
    rootStyle.setProperty(`--c-${group}-${key}`, value);
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>
);
