/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', 'system-ui', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'Fira Code', 'Consolas', 'monospace'],
      },
      colors: {
        midnight: '#050816',
        dashstack: '#F4F7FE',
        brand: {
          cyan:    '#06B6D4',
          indigo:  '#4F46E5',
          violet:  '#7C3AED',
          emerald: '#10B981',
          rose:    '#F43F5E',
          amber:   '#F59E0B',
        },
      },
      boxShadow: {
        'glass-dark':  '0 8px 32px rgba(0,0,0,0.45), inset 0 1px 0 rgba(255,255,255,0.12)',
        'glass-light': '0 4px 20px rgba(0,0,0,0.04), 0 1px 3px rgba(0,0,0,0.02)',
        'glow-cyan':   '0 0 25px rgba(6,182,212,0.25)',
        'glow-indigo': '0 0 25px rgba(79,70,229,0.25)',
        'glow-violet': '0 0 25px rgba(124,58,237,0.25)',
        'glow-emerald':'0 0 25px rgba(16,185,129,0.25)',
        'glow-rose':   '0 0 25px rgba(244,63,94,0.25)',
      },
    },
  },
  plugins: [],
}
